"""Free quotas and how a book is billed.

A book's billing follows its Library Category:
  Prepaid   free up to the student's quota for the category, the copies over it billed at the book's price
  Billable  every copy billed at the book's price, no quota
  Rental    lending books, borrowed and returned through Library Circulation (an optional fee per loan)
A book without a category keeps its own Billable tick.

The quota is copies per student per quota period (Library Settings: Academic Year or Academic
Term) for the student's year group, read from the class name (10C1 is Year 10). A student
without a class, or a year group with no quota row, gets no free copies. Every submitted Library
Book Issuance counts towards "taken" (requests, direct issuances and Bulk Issue alike), less
the copies returned.
"""

import frappe
from frappe.utils import cint, getdate, today

from library.library import school

PREPAID, BILLABLE, RENTAL = "Prepaid", "Billable", "Rental"
ACADEMIC_YEAR, ACADEMIC_TERM = "Academic Year", "Academic Term"


def period_basis():
	return frappe.db.get_single_value("Library Settings", "quota_period") or ACADEMIC_YEAR


def get_period(posting_date=None, academic_year=None):
	"""The quota period a date falls in: basis, name, from_date, to_date (dates only for a term)."""
	posting_date = getdate(posting_date or today())
	if period_basis() == ACADEMIC_TERM:
		term = school.academic_term_for(posting_date)
		if term and term.term_start_date and term.term_end_date:
			return frappe._dict(basis=ACADEMIC_TERM, name=term.name,
				from_date=term.term_start_date, to_date=term.term_end_date)
	return frappe._dict(basis=ACADEMIC_YEAR, name=academic_year or school.current_academic_year(),
		from_date=None, to_date=None)


def period_label(period):
	return f"{period.basis}: {period.name or '-'}"


def category_billing(category):
	return frappe.get_cached_value("Library Category", category, "billing_type") if category else None


def book_billing(book):
	"""Prepaid, Billable or Rental from the book's category; a book without one (or whose category has
	no billing type yet): Billable or None (free), from the book's own setting. Never Prepaid by default."""
	billing = category_billing(book.get("category"))
	if billing:
		return billing
	return BILLABLE if book.get("is_billable") else None


def allowed(category, year_group):
	"""Free copies per student for the year group; 0 outside Prepaid categories or without a year group."""
	if not category or year_group is None or category_billing(category) != PREPAID:
		return 0
	return cint(frappe.db.get_value("Library Category Quota",
		{"parent": category, "parenttype": "Library Category", "year_group": year_group}, "copies_per_student"))


def taken(student, category, period, exclude=None):
	"""Copies of the category issued to the student in the period, less returns."""
	if not (student and category):
		return 0
	if period.basis == ACADEMIC_TERM:
		period_clause = "and i.posting_date between %(from_date)s and %(to_date)s"
	else:
		period_clause = "and i.academic_year = %(academic_year)s"
	result = frappe.db.sql(f"""
		select ifnull(sum(r.qty - ifnull(r.returned_qty, 0)), 0)
		from `tabLibrary Book Issuance Item` r
		join `tabLibrary Book Issuance` i on i.name = r.parent and r.parenttype = 'Library Book Issuance'
		left join `tabLibrary Book` b on b.name = r.book
		where i.docstatus = 1 and i.student = %(student)s and i.name != %(exclude)s
			and coalesce(nullif(r.category, ''), b.category) = %(category)s {period_clause}
	""", {"student": student, "category": category, "exclude": exclude or "",
		"academic_year": period.name, "from_date": period.from_date, "to_date": period.to_date})
	return max(cint(result[0][0]), 0)


def summary(student, category, year_group, qty, period, exclude=None):
	"""Allowed, taken, remaining, and how qty more copies split into free and billed."""
	billing = category_billing(category)
	got = taken(student, category, period, exclude)
	limit = allowed(category, year_group)
	remaining = max(limit - got, 0)
	qty = cint(qty)
	if billing == PREPAID:
		free = min(qty, remaining)
	else:
		free = 0
	billed = qty - free
	return frappe._dict(billing_type=billing, allowed=limit, taken=got, remaining=remaining,
		free_qty=free, billable_qty=billed, over_quota=1 if billing == PREPAID and billed else 0)


class Allocator:
	"""Hands out a student's free copies per category across the rows of one issuance."""

	def __init__(self, student, student_class, period, exclude=None):
		self.student = student
		self.year_group = school.year_group(student_class)
		self.period = period
		self.exclude = exclude
		self.remaining = {}

	def take(self, category, qty):
		"""How many of qty copies are free; the rest are billed."""
		if category not in self.remaining:
			self.remaining[category] = max(
				allowed(category, self.year_group) - taken(self.student, category, self.period, self.exclude), 0)
		free = min(cint(qty), self.remaining[category])
		self.remaining[category] -= free
		return free


def used_up(period):
	"""{(year group, category): students who have taken at least their free copies} in the period.

	A student's year group is the class on their latest issuance of the period.
	"""
	prepaid = set(frappe.get_all("Library Category", filters={"billing_type": PREPAID}, pluck="name"))
	limits = {}
	for row in frappe.get_all("Library Category Quota", filters={"parenttype": "Library Category"},
			fields=["parent", "year_group", "copies_per_student"]):
		if row.parent in prepaid and cint(row.copies_per_student) > 0:
			limits[(cint(row.year_group), row.parent)] = cint(row.copies_per_student)
	if not limits:
		return {}
	if period.basis == ACADEMIC_TERM:
		period_clause = "i.posting_date between %(from_date)s and %(to_date)s"
	else:
		period_clause = "i.academic_year = %(academic_year)s"
	rows = frappe.db.sql(f"""
		select i.student, i.student_batch, i.posting_date, i.creation,
			coalesce(nullif(r.category, ''), b.category) category, r.qty - ifnull(r.returned_qty, 0) qty
		from `tabLibrary Book Issuance Item` r
		join `tabLibrary Book Issuance` i on i.name = r.parent and r.parenttype = 'Library Book Issuance'
		left join `tabLibrary Book` b on b.name = r.book
		where i.docstatus = 1 and {period_clause}
		order by i.posting_date, i.creation
	""", {"academic_year": period.name, "from_date": period.from_date, "to_date": period.to_date}, as_dict=True)
	latest_class, taken_by = {}, {}
	for row in rows:
		latest_class[row.student] = row.student_batch
		key = (row.student, row.category)
		taken_by[key] = taken_by.get(key, 0) + cint(row.qty)
	counts = {}
	for (student, category), got in taken_by.items():
		year = school.year_group(latest_class.get(student))
		limit = limits.get((year, category))
		if limit and got >= limit:
			counts[(year, category)] = counts.get((year, category), 0) + 1
	return counts

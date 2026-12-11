# Copyright (c) 2026, GCIHS and contributors
# For license information, please see license.txt
"""A student's request for books they keep, raised on the public form.

Workflow (Library Book Request Workflow): Pending Academic Approval -> Pending Library -> Issued,
or Rejected from either pending state. The teacher named on the request, or an approver of the
student's stream (Library Settings), approves; the library issues. Issuing submits the request,
which creates and submits a Library Book Issuance: stock leaves the library warehouse and the
billed copies (Billable category, or over the free quota) go on a Sales Invoice to the
student's Customer.

The public form must not reveal names or quota figures. The web form returns the saved document
to the browser, so a public submission keeps only what the visitor typed (and the matching IDs);
the student's name, class, stream and quota are written to the database after the insert, and
cleared from the in-memory copy at the end of the save (the notification reloads it).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, get_fullname, today

from library.library import quota, school
from library.library import utils as member_utils

PENDING_ACADEMIC = "Pending Academic Approval"
PENDING_LIBRARY = "Pending Library"
ISSUED = "Issued"
REJECTED = "Rejected"

STAFF_ROLES = {"Librarian", "Library Manager", "System Manager"}
# What the visitor fills in; only library staff may change these afterwards.
INPUT_FIELDS = ("student_id", "teacher_email", "category", "book", "requested_qty")
# Filled for staff (compute_details); never sent back to the public form's visitor.
PRIVATE_FIELDS = ("student_name", "student_class", "year_group", "stream", "stream_approvers", "approver_name",
	"billing_type", "quota_period", "allowed", "taken", "remaining", "free_qty", "billable_qty", "over_quota",
	"rate", "billable_amount")


def is_library_staff(user=None):
	user = user or frappe.session.user
	return user == "Administrator" or bool(STAFF_ROLES & set(frappe.get_roles(user)))


def find_student(student_id):
	"""The enabled Student whose ID (or custom_student_id) is student_id."""
	student_id = (student_id or "").strip()
	if not student_id:
		return None
	student = frappe.db.get_value("Student", {"name": student_id, "enabled": 1})
	if not student and frappe.get_meta("Student").has_field("custom_student_id"):
		student = frappe.db.get_value("Student", {"custom_student_id": student_id, "enabled": 1})
	return student


def find_instructor_user(email):
	"""The enabled User of an active Instructor (through its Employee) whose ID or email is email."""
	email = (email or "").strip().lower()
	if not email:
		return None
	rows = frappe.db.sql("""
		select u.name from `tabInstructor` i
		join `tabEmployee` e on e.name = i.employee
		join `tabUser` u on u.name = e.user_id
		where u.enabled = 1 and ifnull(i.status, 'Active') != 'Left'
			and (lower(u.name) = %(email)s or lower(u.email) = %(email)s)
		limit 1
	""", {"email": email})
	return rows[0][0] if rows else None


class LibraryBookRequest(Document):
	# Issuing creates the issuance; cancelling the request cancels it.
	ignore_linked_doctypes = ("Library Book Issuance",)

	def onload(self):
		# Show current quota figures on a pending request; they are saved again on the next action.
		if self.docstatus == 0 and self.workflow_state in (PENDING_ACADEMIC, PENDING_LIBRARY):
			self.update(self.compute_details())

	def validate(self):
		self.flags.public = self.is_new() and (frappe.session.user == "Guest" or bool(frappe.flags.in_web_form))
		before = self.get_doc_before_save()
		if before:
			self.check_change_allowed(before)
		self.set_student()
		self.set_approver()
		self.set_book()
		self.set_quantities(before)
		if not self.flags.public:
			self.update(self.compute_details())

	def check_change_allowed(self, before):
		if before.workflow_state == REJECTED:
			frappe.throw(_("A rejected request cannot be changed."))
		if is_library_staff():
			return
		if any(str(self.get(f) or "") != str(before.get(f) or "") for f in INPUT_FIELDS):
			frappe.throw(_("Only the copies approved and the remarks can be changed."))
		if cint(self.approved_qty) != cint(before.approved_qty) and before.workflow_state != PENDING_ACADEMIC:
			frappe.throw(_("The copies approved can only be changed before academic approval."))

	def set_student(self):
		student = find_student(self.student_id)
		if not student:
			frappe.throw(_("This is not a valid Student ID."), title=_("Check the Student ID"))
		self.student_id = self.student_id.strip()
		self.student = student

	def set_approver(self):
		user = find_instructor_user(self.teacher_email)
		if not user:
			frappe.throw(_("This is not a valid teacher email."), title=_("Check the teacher email"))
		self.teacher_email = self.teacher_email.strip().lower()
		self.approver = user

	def set_book(self):
		book = frappe.db.get_value("Library Book", self.book, ["book_title", "book_type", "category"], as_dict=True) \
			if self.book else None
		if not book:
			frappe.throw(_("Select a book."))
		if self.category and book.category != self.category:
			frappe.throw(_("This book is not in the category selected."))
		billing = quota.category_billing(book.category)
		if billing not in (quota.PREPAID, quota.BILLABLE) or book.book_type != "Issue":
			frappe.throw(_("This book cannot be requested here. Please ask at the library."))
		self.category = book.category
		self.book_title = book.book_title

	def set_quantities(self, before):
		self.requested_qty = cint(self.requested_qty)
		if self.requested_qty < 1:
			frappe.throw(_("Request at least one copy."))
		if self.is_new() or not self.approved_qty:
			self.approved_qty = self.requested_qty
		self.approved_qty = cint(self.approved_qty)
		if self.approved_qty < 1:
			frappe.throw(_("Approve at least one copy, or reject the request."))
		if self.approved_qty > self.requested_qty:
			frappe.throw(_("The copies approved cannot be more than the {0} requested.").format(self.requested_qty))

	def compute_details(self):
		"""Student, approvers and quota figures (never shown on the public form)."""
		student_class = school.student_batch(self.student, school.current_academic_year())
		year = school.year_group(student_class)
		stream = school.stream_for(student_class)
		period = quota.get_period()
		figures = quota.summary(self.student, self.category, year, self.approved_qty, period)
		rate = flt(frappe.db.get_value("Library Book", self.book, "rate"))
		return {
			"student_name": frappe.db.get_value("Student", self.student, "student_name"),
			"student_class": student_class,
			"year_group": year,
			"stream": stream.stream if stream else None,
			"stream_approvers": "\n".join(school.parse_users(stream.approvers)) if stream else None,
			"approver_name": get_fullname(self.approver) if self.approver else None,
			"billing_type": figures.billing_type,
			"quota_period": quota.period_label(period),
			"allowed": figures.allowed,
			"taken": figures.taken,
			"remaining": figures.remaining,
			"free_qty": figures.free_qty,
			"billable_qty": figures.billable_qty,
			"over_quota": figures.over_quota,
			"rate": rate,
			"billable_amount": figures.billable_qty * rate,
		}

	def after_insert(self):
		if self.flags.public:
			# Database only: the in-memory document goes back to the visitor's browser.
			frappe.db.set_value(self.doctype, self.name, self.compute_details(), update_modified=False)
			# The notification and assignment that follow may post messages (the assignment's
			# "Shared with <teacher>"): keep them out of the visitor's response until the save ends.
			self.flags.messages_were_muted = bool(frappe.flags.mute_messages)
			frappe.flags.mute_messages = True

	def on_change(self):
		if "messages_were_muted" in self.flags:
			frappe.flags.mute_messages = self.flags.pop("messages_were_muted")
		if self.flags.public:
			# After the insert the notification reloads this document from the database
			# (Frappe's evaluate_alert), and the web form then returns it to the visitor: clear
			# the private fields in memory, last thing in the save. The database keeps them.
			for fieldname in PRIVATE_FIELDS:
				self.set(fieldname, None)

	def before_submit(self):
		if self.workflow_state != ISSUED:
			frappe.throw(_("Issue the request with the workflow action Issue."))
		if not is_library_staff():
			frappe.throw(_("Only the library can issue books."), frappe.PermissionError)
		if not frappe.db.get_value("Library Book", self.book, "rate") and self.billable_qty:
			frappe.throw(_("{0} copies would be billed but {1} has no price. Set the book's price, or lower the copies approved to {2}.").format(
				self.billable_qty, self.book_title, self.free_qty))

	def on_submit(self):
		member = member_utils.existing_member("Student", self.student) or \
			member_utils.create_member("Student", frappe.get_doc("Student", self.student))
		issuance = frappe.get_doc({
			"doctype": "Library Book Issuance",
			"member": member,
			"posting_date": today(),
			"academic_year": school.current_academic_year(),
			"book_request": self.name,
			"remarks": _("Book request {0}").format(self.name),
			"items": [{"book": self.book, "qty": self.approved_qty}],
		})
		issuance.insert()
		issuance.submit()
		free = sum(cint(r.qty) for r in issuance.items if not r.is_billable)
		billed = sum(cint(r.qty) for r in issuance.items if r.is_billable)
		self.db_set({
			"issuance": issuance.name,
			"sales_invoice": issuance.sales_invoice,
			"free_qty": free,
			"billable_qty": billed,
			"billable_amount": flt(issuance.total_billable),
			"over_quota": 1 if self.billing_type == quota.PREPAID and billed else 0,
		})

	def before_cancel(self):
		if frappe.session.user != "Administrator" and "Library Manager" not in frappe.get_roles():
			frappe.throw(_("Only a Library Manager can cancel an issued request."), frappe.PermissionError)
		# Frappe keeps the workflow state on cancel; move the request to the workflow's cancelled
		# (docstatus 2) state, if it has one, so it is not listed as Issued.
		workflow = self.meta.get_workflow()
		state = workflow and frappe.db.get_value("Workflow Document State",
			{"parent": workflow, "parenttype": "Workflow", "doc_status": "2"}, "state")
		if state:
			self.workflow_state = state

	def on_cancel(self):
		if self.issuance and frappe.db.get_value("Library Book Issuance", self.issuance, "docstatus") == 1:
			frappe.get_doc("Library Book Issuance", self.issuance).cancel()


def refresh_stream_approvers():
	"""After Library Settings change: refresh the stream and its approvers on pending requests."""
	pending = frappe.get_all("Library Book Request",
		filters={"docstatus": 0, "workflow_state": ["in", [PENDING_ACADEMIC, PENDING_LIBRARY]]},
		fields=["name", "student_class"])
	for row in pending:
		stream = school.stream_for(row.student_class)
		frappe.db.set_value("Library Book Request", row.name, {
			"stream": stream.stream if stream else None,
			"stream_approvers": "\n".join(school.parse_users(stream.approvers)) if stream else None,
		}, update_modified=False)

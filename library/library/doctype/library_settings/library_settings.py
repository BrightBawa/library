# Copyright (c) 2025, GCIHS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


class LibrarySettings(Document):
	def validate(self):
		if self.auto_create_members_from_students and not self.student_membership_type:
			frappe.throw(_("Select the membership type for students."))
		if self.auto_create_members_from_employees and not self.employee_membership_type:
			frappe.throw(_("Select the membership type for employees."))
		self.validate_company_records()
		self.validate_stream_approvers()

	def validate_stream_approvers(self):
		from library.library import school

		without_role = set()
		for row in self.stream_approvers:
			row.stream = (row.stream or "").strip()
			if cint(row.year_from) <= 0 or cint(row.year_to) < cint(row.year_from):
				frappe.throw(_("Stream row {0}: enter Year From and Year To, e.g. 10 and 13.").format(row.idx))
			letters = school.parse_letters(row.class_letters)
			if any(len(letter) != 1 or not letter.isalpha() for letter in letters):
				frappe.throw(_("Stream row {0}: class letters are single letters separated by commas, e.g. C, S.").format(row.idx))
			row.class_letters = ", ".join(sorted(letters))
			users = []
			for token in school.parse_users(row.approvers):
				user = frappe.db.get_value("User", {"name": token, "enabled": 1})
				if not user:
					frappe.throw(_("Stream row {0}: {1} is not an enabled user.").format(row.idx, token))
				if user not in users:
					users.append(user)
				if "Library Approver" not in frappe.get_roles(user):
					without_role.add(user)
			if not users:
				frappe.throw(_("Stream row {0}: add at least one approver.").format(row.idx))
			row.approvers = "\n".join(users)
		if without_role:
			frappe.msgprint(_("These approvers do not have the Library Approver role, so they cannot approve yet: {0}").format(
				", ".join(sorted(without_role))), indicator="orange", alert=True)

	def on_update(self):
		from library.library.doctype.library_book_request.library_book_request import refresh_stream_approvers

		refresh_stream_approvers()

	def validate_company_records(self):
		"""Warehouses, accounts and cost center must be leaves of the selected company."""
		checks = [
			("library_warehouse", "Warehouse", None),
			("stores_warehouse", "Warehouse", None),
			("default_cost_center", "Cost Center", None),
			("default_income_account", "Account", "Income"),
			("issue_expense_account", "Account", "Expense"),
			("rental_income_account", "Account", "Income"),
			("fine_income_account", "Account", "Income"),
		]
		for fieldname, doctype, root_type in checks:
			value = self.get(fieldname)
			if not value:
				continue
			label = _(self.meta.get_label(fieldname))
			fields = ["company", "is_group"] + (["root_type"] if root_type else [])
			record = frappe.db.get_value(doctype, value, fields, as_dict=True)
			if not record:
				continue  # link validation reports a missing record
			if not self.company:
				frappe.throw(_("Select the Company before setting {0}.").format(label))
			if record.company != self.company:
				frappe.throw(_("{0} {1} belongs to {2}, not {3}.").format(label, value, record.company, self.company))
			if record.is_group:
				frappe.throw(_("{0} {1} is a group; select one below it.").format(label, value))
			if root_type and record.root_type != root_type:
				frappe.throw(_("{0} must be an {1} account.").format(label, root_type))
		if self.library_warehouse and self.library_warehouse == self.stores_warehouse:
			frappe.throw(_("The library and stores warehouses must be different."))
		for fieldname in ("rental_item", "fine_item"):
			item = self.get(fieldname)
			if item and frappe.db.get_value("Item", item, "is_stock_item"):
				frappe.throw(_("{0} must be a non-stock item.").format(_(self.meta.get_label(fieldname))))


@frappe.whitelist()
def sync_students_and_employees(sources=None):
	"""Queue the creation of Library Members for Students and/or Employees without one."""
	frappe.has_permission("Library Settings", "write", throw=True)
	sources = frappe.parse_json(sources) if sources else ["Student", "Employee"]
	if not set(sources) <= {"Student", "Employee"}:
		frappe.throw(_("Members can only be synced from Students and Employees."))
	frappe.enqueue(
		"library.library.utils.sync_members",
		queue="long",
		timeout=3600,
		job_id=f"library-member-sync-{'-'.join(sorted(sources))}",
		deduplicate=True,
		enqueue_after_commit=True,
		sources=sources,
		user=frappe.session.user,
	)
	return {"queued": sources}

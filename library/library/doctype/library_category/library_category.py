# Copyright (c) 2025, GCIHS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


class LibraryCategory(Document):
	def validate(self):
		self.billing_type = self.billing_type or "Prepaid"
		seen = set()
		for row in self.quotas:
			if cint(row.year_group) <= 0:
				frappe.throw(_("Row {0}: enter the year group as a number, e.g. 10 for class 10C1.").format(row.idx))
			if cint(row.copies_per_student) < 0:
				frappe.throw(_("Row {0}: free copies cannot be negative.").format(row.idx))
			if cint(row.year_group) in seen:
				frappe.throw(_("Year group {0} is listed twice.").format(row.year_group))
			seen.add(cint(row.year_group))

	def on_update(self):
		# Book billing follows the category: re-save its books when the billing type changes.
		before = self.get_doc_before_save()
		if before and before.billing_type != self.billing_type:
			for book in frappe.get_all("Library Book", filters={"category": self.name}, pluck="name"):
				frappe.get_doc("Library Book", book).save()

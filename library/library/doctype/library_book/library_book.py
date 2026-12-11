# Copyright (c) 2025, GCIHS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from library.library import stock
from library.library.stats import book_stats


class LibraryBook(Document):
	@property
	def warehouse_qty(self):
		return stock.warehouse_qty(self.item) if self.book_type == "Issue" and self.item else 0

	@warehouse_qty.setter
	def warehouse_qty(self, value):
		pass  # computed from the Bin; a value sent by the form is ignored

	def validate(self):
		self.apply_category()
		if self.book_type == "Issue":
			if not self.item:
				self.item = stock.make_book_item(self)
			elif not frappe.db.get_value("Item", self.item, "is_stock_item"):
				frappe.throw(_("Item {0} is not a stock item, so it cannot be issued from the library warehouse.").format(self.item))
			# A Prepaid category bills the copies over the free quota, so it needs a price too.
			if (self.is_billable or self.category) and not flt(self.rate):
				self.rate = stock.item_rate(self.item)
		else:
			self.is_billable = 0
		self.update(book_stats(self.name, self.book_type, self.item))

	def apply_category(self):
		"""Billing follows the category: Rental lends; Billable bills every copy; Prepaid uses the quota."""
		if not self.category:
			return
		billing = frappe.db.get_value("Library Category", self.category, "billing_type")
		if not billing:
			# A category saved before billing types existed: the book keeps its own settings.
			return
		book_type = "Lending" if billing == "Rental" else "Issue"
		if book_type != self.book_type and not self.is_new():
			self.check_type_change(book_type)
		self.book_type = book_type
		self.is_billable = 1 if billing == "Billable" else 0

	def check_type_change(self, book_type):
		if book_type == "Issue" and frappe.db.exists("Library Book Copy", {"book": self.name}):
			frappe.throw(_("{0} has lending copies, so it cannot move to a category that issues books. "
				"Use a Rental category, or remove its copies first.").format(self.book_title))
		if book_type == "Lending":
			issued = frappe.db.exists("Library Book Issuance Item", {"book": self.name, "docstatus": 1})
			if issued or (self.item and stock.warehouse_qty(self.item)):
				frappe.throw(_("{0} has been issued or has stock in the library warehouse, so it cannot move to a "
					"Rental category.").format(self.book_title))

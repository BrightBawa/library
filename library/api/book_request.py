"""Options for the public book request form (no login): category names and book titles only."""

import frappe
from frappe.rate_limiter import rate_limit

from library.library import quota


@frappe.whitelist(allow_guest=True, methods=["GET", "POST"])
@rate_limit(limit=60, seconds=60)
def form_options():
	"""Categories that can be requested (Prepaid and Billable) and their issue-type books."""
	categories = frappe.get_all("Library Category",
		filters={"billing_type": ["in", [quota.PREPAID, quota.BILLABLE]]}, pluck="name", order_by="name")
	books = {category: [] for category in categories}
	if categories:
		for book in frappe.get_all("Library Book", filters={"category": ["in", categories], "book_type": "Issue"},
				fields=["name", "book_title", "category"], order_by="book_title"):
			books[book.category].append({"value": book.name, "label": book.book_title})
	return {"categories": categories, "books": books}

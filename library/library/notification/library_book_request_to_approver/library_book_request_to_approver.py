import frappe

FIELDS = ("student_name", "student_class", "approver_name", "billing_type", "allowed", "remaining",
	"billable_qty", "over_quota")


def get_context(context):
	"""Read the student and quota figures from the database: a request from the public form has them
	only there (they never go back to the visitor's browser)."""
	doc = context.get("doc")
	request = frappe.db.get_value("Library Book Request", doc.name, FIELDS, as_dict=True) or frappe._dict()
	return {"request": request, "request_url": frappe.utils.get_url_to_form(doc.doctype, doc.name)}

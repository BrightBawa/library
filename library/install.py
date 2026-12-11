"""Install and migrate hooks. The workspace, number cards, charts, dashboard, reports, the book
request web form and its notification are standard module records under library/library/,
imported by install and migrate."""

import frappe

from library.library.notifications import ensure_email_templates

# Shared with other workflows, so created here only if missing (never changed); the two
# library-only states ship as fixtures.
WORKFLOW_STATES = {"Issued": "Success", "Rejected": "Danger"}
WORKFLOW_ACTIONS = ("Approve", "Reject", "Issue")


def ensure_workflow_records():
	for state, style in WORKFLOW_STATES.items():
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": state, "style": style}).insert(
				ignore_permissions=True)
	for action in WORKFLOW_ACTIONS:
		if not frappe.db.exists("Workflow Action Master", action):
			frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert(
				ignore_permissions=True)


def after_install():
	ensure_email_templates()
	ensure_workflow_records()


def after_migrate():
	# Create-only: a template or state the site has edited is never overwritten.
	ensure_email_templates()
	ensure_workflow_records()

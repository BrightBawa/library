"""One-time setup of book requests: the Library Approver role for teachers, and the approval
workflow with its states, actions and assignment rule.

Run by the v2_1 patches (once per site) and by after_install. Everything is create-only: a workflow,
rule or state edited in the desk is never overwritten, and migrate does not run this again.

Teachers added later get the role by running this again (it skips anyone who has it):
    bench --site SITE execute library.library.book_request_setup.give_teachers_library_approver
"""

import frappe

ROLE = "Library Approver"
ROLE_PROFILE = "Library Approver"
DOCTYPE = "Library Book Request"
WORKFLOW = "Library Book Request Workflow"
ASSIGNMENT_RULE = "Library Book Request Approver"
PENDING_APPROVAL = "Pending Academic Approval"
PENDING_LIBRARY = "Pending Library"

# Created if missing, never changed: "Issued", "Rejected", "Cancelled" and the actions may serve other workflows.
WORKFLOW_STATES = {PENDING_APPROVAL: "Warning", PENDING_LIBRARY: "Info", "Issued": "Success", "Rejected": "Danger",
	"Cancelled": "Inverse"}
WORKFLOW_ACTIONS = ("Approve", "Reject", "Issue")
# The teacher named on the request, or an approver of the student's stream (Library Settings).
APPROVER_CONDITION = 'frappe.session.user == doc.approver or frappe.session.user in (doc.stream_approvers or "").split()'


# Role ------------------------------------------------------------------------------------------


def ensure_role():
	if not frappe.db.exists("Role", ROLE):
		frappe.get_doc({"doctype": "Role", "role_name": ROLE, "desk_access": 1}).insert(ignore_permissions=True)


def add_role_row(parenttype, parent, parentfield="roles"):
	"""Add the Library Approver Has Role row to a User or Role Profile; False if it was there."""
	if frappe.db.exists("Has Role", {"parenttype": parenttype, "parent": parent, "role": ROLE}):
		return False
	idx = (frappe.db.sql("select max(idx) from `tabHas Role` where parenttype = %s and parent = %s",
		(parenttype, parent))[0][0] or 0) + 1
	frappe.get_doc({"doctype": "Has Role", "parenttype": parenttype, "parent": parent, "parentfield": parentfield,
		"role": ROLE, "idx": idx}).db_insert()
	return True


def ensure_role_profile():
	"""The "Library Approver" Role Profile, holding only the role. Inserted directly: saving a Role
	Profile queues a job that re-saves all its users."""
	if not frappe.db.exists("Role Profile", ROLE_PROFILE):
		frappe.get_doc({"doctype": "Role Profile", "role_profile": ROLE_PROFILE}).db_insert()
	add_role_row("Role Profile", ROLE_PROFILE)
	frappe.clear_document_cache("Role Profile", ROLE_PROFILE)


def teacher_users():
	"""The users a student can name on a request: enabled users of Instructors who have not left,
	through the Instructor's Employee (the same match as the request form)."""
	return frappe.db.sql("""
		select distinct u.name, u.user_type from `tabInstructor` i
		join `tabEmployee` e on e.name = i.employee
		join `tabUser` u on u.name = e.user_id
		where u.enabled = 1 and ifnull(i.status, 'Active') != 'Left'
		order by u.name
	""", as_dict=True)


def give_teachers_library_approver():
	"""Give every teacher the Library Approver role.

	Frappe keeps only the roles of a user's Role Profiles whenever a user who has profiles is saved,
	so those teachers get the "Library Approver" profile as well as the role. Teachers without
	profiles get the role directly (adding a profile to them would drop their other roles on the
	next save). Website users are skipped: a desk role would turn them into system users.
	Rows are inserted directly, so no user is re-saved and no job is queued."""
	ensure_role()
	ensure_role_profile()
	via_profile, direct, already, skipped = [], [], [], []
	for teacher in teacher_users():
		user = teacher.name
		if teacher.user_type != "System User":
			skipped.append(user)
			continue
		has_profiles = frappe.db.exists("User Role Profile", {"parenttype": "User", "parent": user})
		added = False
		if has_profiles and not frappe.db.exists("User Role Profile",
				{"parenttype": "User", "parent": user, "role_profile": ROLE_PROFILE}):
			idx = (frappe.db.sql("select max(idx) from `tabUser Role Profile` where parenttype = 'User' and parent = %s",
				user)[0][0] or 0) + 1
			frappe.get_doc({"doctype": "User Role Profile", "parenttype": "User", "parent": user,
				"parentfield": "role_profiles", "role_profile": ROLE_PROFILE, "idx": idx}).db_insert()
			added = True
		added = add_role_row("User", user) or added
		if added:
			(via_profile if has_profiles else direct).append(user)
			frappe.clear_cache(user=user)
		else:
			already.append(user)

	print(f"Library Approver: {len(via_profile)} teachers through the '{ROLE_PROFILE}' role profile, "
		f"{len(direct)} directly (no role profiles), {len(already)} already had it")
	if direct:
		print("  given directly: " + ", ".join(direct))
	if skipped:
		print(f"  skipped {len(skipped)} website users: " + ", ".join(skipped))
	return {"via_profile": via_profile, "direct": direct, "already": already, "skipped": skipped}


# Workflow --------------------------------------------------------------------------------------


def ensure_states_and_actions():
	for state, style in WORKFLOW_STATES.items():
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": state, "style": style}).insert(
				ignore_permissions=True)
	for action in WORKFLOW_ACTIONS:
		if not frappe.db.exists("Workflow Action Master", action):
			frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert(
				ignore_permissions=True)


def workflow_doc():
	def state(name, doc_status, allow_edit):
		return {"state": name, "doc_status": doc_status, "allow_edit": allow_edit}

	def transition(from_state, action, to_state, allowed, condition=None):
		return {"state": from_state, "action": action, "next_state": to_state, "allowed": allowed,
			"allow_self_approval": 1, "condition": condition}

	return {
		"doctype": "Workflow",
		"workflow_name": WORKFLOW,
		"document_type": DOCTYPE,
		"workflow_state_field": "workflow_state",
		"is_active": 1,
		"override_status": 0,
		# The assignment rule tells the named teacher; no workflow emails.
		"send_email_alert": 0,
		"enable_action_confirmation": 1,
		# A public request enters the first state.
		"states": [
			state(PENDING_APPROVAL, "0", ROLE),
			state(PENDING_LIBRARY, "0", "Librarian"),
			state("Issued", "1", "Librarian"),
			state("Rejected", "0", "Library Manager"),
			# No transition leads here: the Library Manager cancels an issued request (which cancels its
			# issuance and bill) and Frappe moves it to this state, so the list never shows it as Issued.
			state("Cancelled", "2", "Library Manager"),
		],
		"transitions": [
			transition(PENDING_APPROVAL, "Approve", PENDING_LIBRARY, ROLE, APPROVER_CONDITION),
			transition(PENDING_APPROVAL, "Reject", "Rejected", ROLE, APPROVER_CONDITION),
			transition(PENDING_LIBRARY, "Issue", "Issued", "Librarian"),
			transition(PENDING_LIBRARY, "Reject", "Rejected", "Librarian"),
		],
	}


def assignment_rule_doc():
	return {
		"doctype": "Assignment Rule",
		"name": ASSIGNMENT_RULE,
		"document_type": DOCTYPE,
		"description": "Library book request {{ name }} waits for your approval.",
		"priority": 0,
		"rule": "Based on Field",
		"field": "approver",
		"assign_condition": f'workflow_state == "{PENDING_APPROVAL}"',
		"close_condition": f'workflow_state != "{PENDING_APPROVAL}"',
		"assignment_days": [{"day": day} for day in
			("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")],
	}


def install_workflow():
	"""Create the workflow and the assignment rule if missing. A site that already has a workflow
	for book requests, under any name, keeps it: a second active workflow would replace it."""
	ensure_states_and_actions()
	if frappe.db.exists("Workflow", {"document_type": DOCTYPE}):
		print(f"Workflow for {DOCTYPE} already exists; left as it is")
	else:
		frappe.get_doc(workflow_doc()).insert(ignore_permissions=True)
		print(f"Workflow {WORKFLOW} created")
	if frappe.db.exists("Assignment Rule", ASSIGNMENT_RULE):
		print(f"Assignment Rule {ASSIGNMENT_RULE} already exists; left as it is")
	else:
		frappe.get_doc(assignment_rule_doc()).insert(ignore_permissions=True)
		print(f"Assignment Rule {ASSIGNMENT_RULE} created")

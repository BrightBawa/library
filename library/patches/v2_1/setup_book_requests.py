"""Book requests: the Library Approver role, the default quota period and the three stream rows.

The division Principals and Vice Principals get the Library Approver role through their one-role
Role Profiles ("CLS Principal", ...): Frappe drops any role not in a user's profiles whenever the
user is saved, so the role goes into the profile and onto its users. Rows are inserted directly,
not by saving the profiles, so no background job or document lock is involved.
"""

import frappe

ROLE = "Library Approver"
# Stream, years, class letters (empty: any letter). The approvers are the stream's Principal and
# Vice Principals.
STREAMS = (
	("CLS", 7, 9, ""),
	("Cambridge", 10, 13, "C, S"),
	("WASSCE", 10, 13, "G, H"),
)


def execute():
	ensure_role()
	for stream, *_ in STREAMS:
		for profile in (f"{stream} Principal", f"{stream} Vice Principal"):
			add_role_to_profile(profile)
	setup_settings()


def ensure_role():
	# Fixtures load after patches; the fixture then rewrites this record with the same values.
	if not frappe.db.exists("Role", ROLE):
		frappe.get_doc({"doctype": "Role", "role_name": ROLE, "desk_access": 1}).insert(ignore_permissions=True)


def _add_role_row(parenttype, parent, parentfield):
	if frappe.db.exists("Has Role", {"parenttype": parenttype, "parent": parent, "role": ROLE}):
		return False
	idx = (frappe.db.sql("select max(idx) from `tabHas Role` where parenttype = %s and parent = %s",
		(parenttype, parent))[0][0] or 0) + 1
	frappe.get_doc({"doctype": "Has Role", "parenttype": parenttype, "parent": parent, "parentfield": parentfield,
		"role": ROLE, "idx": idx}).db_insert()
	return True


def add_role_to_profile(profile):
	if not frappe.db.exists("Role Profile", profile):
		print(f"Role Profile {profile} not found; skipped")
		return
	_add_role_row("Role Profile", profile, "roles")
	frappe.clear_document_cache("Role Profile", profile)
	for user in frappe.get_all("User Role Profile", filters={"role_profile": profile}, pluck="parent"):
		if _add_role_row("User", user, "roles"):
			print(f"{ROLE} given to {user} ({profile})")
		frappe.clear_cache(user=user)


def stream_users(stream):
	roles = [f"{stream} Principal", f"{stream} Vice Principal"]
	return frappe.db.sql_list("""
		select distinct hr.parent from `tabHas Role` hr join `tabUser` u on u.name = hr.parent
		where hr.parenttype = 'User' and hr.role in %(roles)s and u.enabled = 1
		order by hr.role, hr.parent
	""", {"roles": roles})


def setup_settings():
	if not frappe.db.get_single_value("Library Settings", "quota_period"):
		frappe.db.set_single_value("Library Settings", "quota_period", "Academic Year")
	if frappe.db.count("Library Stream Approver", {"parenttype": "Library Settings"}):
		print("Stream approvers already set; left as they are")
		return
	for idx, (stream, year_from, year_to, letters) in enumerate(STREAMS, start=1):
		users = stream_users(stream)
		if not users:
			print(f"No {stream} Principal or Vice Principal users; stream row not added")
			continue
		frappe.get_doc({
			"doctype": "Library Stream Approver", "parent": "Library Settings", "parenttype": "Library Settings",
			"parentfield": "stream_approvers", "idx": idx, "stream": stream, "year_from": year_from,
			"year_to": year_to, "class_letters": letters, "approvers": "\n".join(users),
		}).db_insert()
		print(f"Stream {stream} (Years {year_from}-{year_to} {letters or 'any letter'}): {', '.join(users)}")
	frappe.clear_document_cache("Library Settings", "Library Settings")

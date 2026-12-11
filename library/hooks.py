app_name = "library"
app_title = "Library"
app_publisher = "Salient Tech"
app_description = "Library Management Application"
app_email = "brightbawa11@gmail.com"
app_license = "mit"

# Required apps
required_apps = ["frappe", "erpnext", "education"]

# Installation
after_install = "library.install.after_install"
after_migrate = ["library.install.after_migrate"]

# Document Events
doc_events = {
    "Student": {
        "after_insert": "library.library.utils.auto_create_library_member_from_student",
        "on_update": [
            "library.library.utils.sync_library_member_status",
            "library.library.clearance.on_student_update",
        ],
    },
    "Employee": {
        "after_insert": "library.library.utils.auto_create_library_member_from_employee",
        "on_update": "library.library.utils.sync_library_member_status",
    },
    # Stock documents: only the library makes or cancels the ones linked to library records
    # (guard), and Issue-type books show the library warehouse balance (refresh).
    **{
        doctype: {
            "before_insert": "library.library.billing.guard_library_document",
            "before_cancel": "library.library.billing.guard_library_document",
            "on_submit": "library.library.stock.refresh_books_after_stock_change",
            "on_cancel": "library.library.stock.refresh_books_after_stock_change",
        }
        for doctype in ("Sales Invoice", "Stock Entry", "Stock Reconciliation")
    },
}

# A user whose only library role is Library Member sees only their own records.
permission_query_conditions = {
    "Library Member": "library.library.permissions.library_member_query",
    "Library Circulation": "library.library.permissions.circulation_query",
    "Library Reservation": "library.library.permissions.reservation_query",
    "Library Fine": "library.library.permissions.fine_query",
    "Library Book Issuance": "library.library.permissions.issuance_query",
    "Library Clearance": "library.library.permissions.clearance_query",
}
has_permission = {
    doctype: "library.library.permissions.has_member_permission"
    for doctype in permission_query_conditions
}
# A Library Approver sees the requests naming them and those of the streams they approve.
permission_query_conditions["Library Book Request"] = "library.library.permissions.book_request_query"
has_permission["Library Book Request"] = "library.library.permissions.has_book_request_permission"

# Scheduled Tasks
scheduler_events = {
    "daily": [
        "library.api.circulation.auto_calculate_fines",
        "library.library.notifications.send_overdue_reminders",
        "library.library.notifications.send_due_date_reminders",
        "library.api.circulation.expire_unclaimed_reservations",
        "library.library.stock.refresh_all_issue_books",
        "library.library.doctype.library_class_set_loan.library_class_set_loan.refresh_statuses",
    ],
}

# Fixtures: the library's roles, its Role Profile, the Custom Fields linking Sales
# Invoice, Stock Entry and Stock Reconciliation to library records, and the book request
# workflow (its two new states) and assignment rule. Dashboards, charts, number cards, the
# workspace, the request web form and its notification are standard module records under
# library/library/*, synchronized by migrate; importing them as fixtures would edit
# protected standard records (see cd890a7). Fixtures are re-imported on every migrate, so
# change the workflow and assignment rule here, not in the desk.
LIBRARY_CUSTOM_FIELDS = [
    f"{dt}-{field}"
    for dt, fields in (
        ("Sales Invoice", ("library_section", "library_issuance", "library_document_type", "library_document")),
        ("Stock Entry", ("library_section", "library_issuance", "library_document_type", "library_document")),
        ("Stock Reconciliation", ("library_section", "library_document_type", "library_document")),
    )
    for field in fields
]
fixtures = [
    {"dt": "Role", "filters": [["name", "in", ["Librarian", "Library Manager", "Library Member", "Library Approver"]]]},
    {"dt": "Role Profile", "filters": [["name", "in", ["Library Manager"]]]},
    {"dt": "Custom Field", "filters": [["name", "in", LIBRARY_CUSTOM_FIELDS]]},
    # A standard DocType cannot name its default print format itself.
    {"dt": "Property Setter", "filters": [["name", "in", ["Library Book Issuance-main-default_print_format"]]]},
    # "Issued" and "Rejected", and the actions, are shared with other workflows: install.py creates them if missing.
    {"dt": "Workflow State", "filters": [["name", "in", ["Pending Academic Approval", "Pending Library"]]]},
    {"dt": "Workflow", "filters": [["name", "in", ["Library Book Request Workflow"]]]},
    {"dt": "Assignment Rule", "filters": [["name", "in", ["Library Book Request Approver"]]]},
]

# Apps
# ------------------


# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "library",
# 		"logo": "/assets/library/logo.png",
# 		"title": "Library",
# 		"route": "/library",
# 		"has_permission": "library.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/library/css/library.css"
# app_include_js = "/assets/library/js/library.js"

# include js, css files in header of web template
# web_include_css = "/assets/library/css/library.css"
# web_include_js = "/assets/library/js/library.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "library/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "library/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "library.utils.jinja_methods",
# 	"filters": "library.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "library.install.before_install"
# after_install = "library.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "library.uninstall.before_uninstall"
# after_uninstall = "library.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "library.utils.before_app_install"
# after_app_install = "library.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "library.utils.before_app_uninstall"
# after_app_uninstall = "library.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "library.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"library.tasks.all"
# 	],
# 	"daily": [
# 		"library.tasks.daily"
# 	],
# 	"hourly": [
# 		"library.tasks.hourly"
# 	],
# 	"weekly": [
# 		"library.tasks.weekly"
# 	],
# 	"monthly": [
# 		"library.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "library.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "library.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "library.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["library.utils.before_request"]
# after_request = ["library.utils.after_request"]

# Job Events
# ----------
# before_job = ["library.utils.before_job"]
# after_job = ["library.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"library.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

"""Install and migrate hooks. The workspace, number cards, charts, dashboard, reports, the book
request web form and its notification are standard module records under library/library/,
imported by install and migrate. The book request workflow and assignment rule are created once,
by a patch on existing sites and here on new ones, and are then the site's to edit."""

from library.library.book_request_setup import ensure_role, install_workflow
from library.library.notifications import ensure_email_templates


def after_install():
	ensure_email_templates()
	# Fixtures load after this hook; the workflow needs the role now.
	ensure_role()
	install_workflow()


def after_migrate():
	# Create-only: a template the site has edited is never overwritten.
	ensure_email_templates()

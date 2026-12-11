"""Book requests: the approval workflow, its states and actions, and the assignment rule, created once
(if missing). Not fixtures, so changes made in the desk survive migrate."""

from library.library.book_request_setup import install_workflow


def execute():
	install_workflow()

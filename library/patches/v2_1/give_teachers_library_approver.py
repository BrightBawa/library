"""Book requests: the Library Approver role for every teacher (through the "Library Approver" Role
Profile for teachers whose roles come from profiles, directly for the others)."""

from library.library.book_request_setup import give_teachers_library_approver


def execute():
	give_teachers_library_approver()

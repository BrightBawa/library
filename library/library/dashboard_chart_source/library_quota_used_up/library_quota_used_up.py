# Copyright (c) 2026, GCIHS and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from library.library import quota


@frappe.whitelist()
def get(chart_name=None, chart=None, no_cache=None, filters=None, from_date=None, to_date=None,
		timespan=None, time_interval=None, heatmap_year=None):
	"""Students who have used up their free copies this quota period: bars per year group, one series per category."""
	frappe.has_permission("Library Book Issuance", "read", throw=True)
	counts = quota.used_up(quota.get_period())
	years = sorted({year for year, _category in counts})
	categories = sorted({category for _year, category in counts})
	return {
		"labels": [_("Year {0}").format(year) for year in years],
		"datasets": [
			{"name": category, "values": [counts.get((year, category), 0) for year in years]}
			for category in categories
		],
	}

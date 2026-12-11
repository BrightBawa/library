frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["Library Quota Used Up"] = {
	method: "library.library.dashboard_chart_source.library_quota_used_up.library_quota_used_up.get",
	filters: [],
};

// Copyright (c) 2026, GCIHS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Library Book Request", {
	refresh(frm) {
		if (frm.doc.docstatus !== 0 || frm.is_new()) return;
		const amount = format_currency(frm.doc.billable_amount);
		if (frm.doc.over_quota) {
			frm.set_intro(
				__("{0} of the {1} copies approved are over the student's free quota and will be billed ({2}) when the library issues them.",
					[frm.doc.billable_qty, frm.doc.approved_qty, amount]),
				"orange"
			);
		} else if (frm.doc.billing_type === "Billable") {
			frm.set_intro(__("Every copy of this category is billed to the student's account ({0}).", [amount]), "blue");
		}
	},
});

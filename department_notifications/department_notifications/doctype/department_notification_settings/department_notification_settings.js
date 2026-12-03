frappe.ui.form.on("Department Notification Settings", {
	create_default_rules(frm) {
		frappe.call({
			method: "department_notifications.defaults.create_default_rules",
			freeze: true,
			callback(r) {
				frappe.msgprint(__("{0} rule(s) created.", [(r.message || []).length]));
			},
		});
	},
});

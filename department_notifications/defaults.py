"""Starter rules for a manufacturing company, matched on department name."""

import frappe

# department name -> [(DocType, events)]
DEFAULTS = {
	"Production": [("Sales Order", ("on_submit", "on_amend", "on_cancel", "on_update"))],
	"Management": [("Sales Order", ("on_submit", "on_cancel"))],
	"Accounts": [("Sales Order", ("on_submit", "on_cancel"))],
	"Dispatch": [("Sales Order", ("on_submit", "on_cancel")), ("Delivery Note", ("on_submit",))],
	"Purchase": [("Material Request", ("on_submit", "on_cancel"))],
	"Quality Management": [("Purchase Receipt", ("on_submit",))],
	"Sales": [("Delivery Note", ("on_submit",))],
}


@frappe.whitelist()
def create_default_rules():
	frappe.only_for("System Manager")
	created = []
	for department_name, rules in DEFAULTS.items():
		departments = frappe.get_all(
			"Department", filters={"department_name": department_name, "is_group": 0}, pluck="name"
		)
		for department in departments:
			for document_type, events in rules:
				filters = {"department": department, "document_type": document_type}
				if frappe.db.exists("Department Notification Rule", filters):
					continue
				rule = frappe.new_doc("Department Notification Rule")
				rule.update(filters)
				rule.enabled = 1
				rule.send_to_department = 1
				for flag in ("on_submit", "on_amend", "on_update", "on_cancel"):
					rule.set("send_" + flag, 1 if flag in events else 0)
				rule.insert()
				created.append(rule.name)
	return created

import frappe
from frappe.model.document import Document


class DepartmentNotificationRule(Document):
	def validate(self):
		if not self.send_to_department and not self.extra_recipients:
			frappe.throw("Select All Employees of the Department or add at least one user.")

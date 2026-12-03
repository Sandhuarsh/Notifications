app_name = "department_notifications"
app_title = "Department Notifications"
app_publisher = "Innosphere Consulting"
app_description = "Department-wise email notifications for manufacturing documents"
app_email = ""
app_license = "mit"
required_apps = ["erpnext"]

# Every document passes through here; the handler returns at once when no
# enabled rule exists for its DocType.
doc_events = {
	"*": {
		"on_submit": "department_notifications.notify.on_submit",
		"on_cancel": "department_notifications.notify.on_cancel",
		"on_update_after_submit": "department_notifications.notify.on_update_after_submit",
	}
}

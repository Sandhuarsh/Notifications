"""Send each department the lines of a document that concern it.

A "Department Notification Rule" says: for this DocType and these events, mail
the employees of this department (plus any extra users) the items that fall in
these Item Groups. A person matched by several rules gets one mail.
A notification problem is logged and never blocks the document.
"""

import frappe
from frappe.utils import escape_html, formatdate, get_fullname, get_url_to_form, today
from frappe.utils.nestedset import get_descendants_of

RULE = "Department Notification Rule"
SETTINGS = "Department Notification Settings"

EVENTS = {
	"Submitted": ("send_on_submit", "#16a34a"),
	"Amended": ("send_on_amend", "#d97706"),
	"Updated": ("send_on_update", "#2563eb"),
	"Cancelled": ("send_on_cancel", "#dc2626"),
}


def on_submit(doc, method=None):
	notify(doc, "Amended" if doc.get("amended_from") else "Submitted")


def on_cancel(doc, method=None):
	notify(doc, "Cancelled")


def on_update_after_submit(doc, method=None):
	notify(doc, "Updated")


def notify(doc, event):
	flags = frappe.flags
	if flags.in_install or flags.in_migrate or flags.in_patch or flags.in_import:
		return
	try:
		_notify(doc, event)
	except Exception:
		frappe.log_error(title=f"Department notification failed: {doc.doctype} {doc.name}"[:140])


def _notify(doc, event):
	if not frappe.db.table_exists(RULE):
		return
	flag, color = EVENTS[event]
	rules = frappe.get_all(
		RULE,
		filters={"enabled": 1, "document_type": doc.doctype, flag: 1},
		pluck="name",
	)
	if not rules:
		return

	settings = frappe.get_cached_doc(SETTINGS)
	if not settings.enabled:
		return

	lines = _lines(doc)
	recipients = {}  # email -> {idx: line}
	for name in rules:
		rule = frappe.get_cached_doc(RULE, name)
		company = frappe.db.get_value("Department", rule.department, "company")
		if company and doc.get("company") and company != doc.company:
			continue
		matched = _matching_lines(rule, lines)
		if not matched:
			continue
		emails = _emails(rule)
		if not emails:
			frappe.log_error(title=f"No recipients for notification rule {rule.name}"[:140])
		for email in emails:
			recipients.setdefault(email, {}).update({line["idx"]: line for line in matched})

	for email, matched in recipients.items():
		send_to = email
		if settings.test_mode:
			if not settings.test_email:
				frappe.log_error(title="Department Notifications: test mode is on but Test Email is empty")
				return
			send_to = settings.test_email
		try:
			frappe.sendmail(
				recipients=[send_to],
				subject=f"{doc.doctype} {doc.name} {event}",
				message=_message(doc, event, color, [matched[i] for i in sorted(matched)]),
				reference_doctype=doc.doctype,
				reference_name=doc.name,
			)
		except Exception:
			frappe.log_error(title=f"Department notification not sent: {doc.name}"[:140])


def _lines(doc):
	if doc.doctype == "Work Order":
		rows = [frappe._dict(idx=1, item_code=doc.production_item, item_name=doc.item_name, qty=doc.qty, uom=doc.stock_uom)]
	else:
		rows = doc.get("items") or []
	return [
		{
			"idx": row.idx,
			"item_code": row.item_code,
			"item_name": row.get("item_name") or row.item_code,
			"item_group": row.get("item_group") or frappe.get_cached_value("Item", row.item_code, "item_group"),
			"qty": row.get("qty"),
			"uom": row.get("uom") or row.get("stock_uom") or "",
		}
		for row in rows
		if row.get("item_code")
	]


def _matching_lines(rule, lines):
	if not rule.item_groups:
		return lines
	groups = set()
	for row in rule.item_groups:
		groups.add(row.item_group)
		groups.update(get_descendants_of("Item Group", row.item_group))
	return [line for line in lines if line["item_group"] in groups]


def _emails(rule):
	users = [row.user for row in rule.extra_recipients]
	if rule.send_to_department:
		users += frappe.get_all(
			"Employee",
			filters={"department": rule.department, "status": "Active", "user_id": ["is", "set"]},
			pluck="user_id",
		)
	if not users:
		return []
	return frappe.get_all(
		"User", filters={"name": ["in", users], "enabled": 1, "email": ["is", "set"]}, pluck="email"
	)


def _qty(line):
	if line["qty"] is None:
		return None
	return "{0:g} {1}".format(line["qty"], line["uom"]).strip()


def _text(value):
	return escape_html(str(value if value not in (None, "") else "-"))


def _message(doc, event, color, lines):
	details = [
		(f"{doc.doctype} No.", doc.name),
		("Company", doc.get("company")),
		(f"{event} On", formatdate(today())),
		(f"{event} By", get_fullname(frappe.session.user)),
	]
	for label, field in (("Customer", "customer_name"), ("Supplier", "supplier_name")):
		if doc.get(field):
			details.append((label, doc.get(field)))
	for label, field in (
		("Delivery Date", "delivery_date"),
		("Required By", "schedule_date"),
		("Planned Start", "planned_start_date"),
	):
		if doc.get(field):
			details.append((label, formatdate(doc.get(field))))

	detail_rows = "".join(
		f'<tr><td style="padding:5px 12px 5px 0;color:#6b7280;width:150px">{_text(k)}</td>'
		f'<td style="padding:5px 0;font-weight:600">{_text(v)}</td></tr>'
		for k, v in details
	)
	cell = 'style="padding:7px;border-bottom:1px solid #e5e7eb"'
	item_rows = "".join(
		f"<tr><td {cell}>{line['idx']}</td><td {cell}>{_text(line['item_code'])}</td>"
		f"<td {cell}>{_text(line['item_name'])}</td>"
		f"<td {cell}>{_text(_qty(line))}</td></tr>"
		for line in lines
	)
	return f"""
	<div style="font-family:Arial,Helvetica,sans-serif;font-size:13px;max-width:600px;margin:0 auto;border:1px solid #e5e7eb">
		<div style="background:{color};color:#fff;padding:16px 22px;font-size:16px;font-weight:bold">
			{_text(doc.doctype.upper())} {event.upper()}
		</div>
		<div style="padding:18px 22px">
			<table style="width:100%;border-collapse:collapse">{detail_rows}</table>
			<table style="width:100%;border-collapse:collapse;margin-top:16px;text-align:left">
				<tr style="background:#f3f4f6"><th {cell}>#</th><th {cell}>Item Code</th><th {cell}>Item Name</th><th {cell}>Qty</th></tr>
				{item_rows}
			</table>
			<p style="margin-top:20px"><a href="{get_url_to_form(doc.doctype, doc.name)}">Open {_text(doc.doctype)}</a></p>
		</div>
	</div>
	"""

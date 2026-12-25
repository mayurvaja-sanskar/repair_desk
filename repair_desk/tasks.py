import frappe
from frappe.utils import escape_html, now_datetime


def send_sla_alerts():
    alert_email = frappe.db.get_single_value("Repair Desk Settings", "alert_email")
    if not alert_email:
        return

    late_requests = frappe.get_all(
        "Repair Request",
        filters={"docstatus": 0, "sla_date": ["<", now_datetime()], "sla_alert_sent": 0},
        fields=["name", "customer_name", "sla_date"],
    )

    for request in late_requests:
        frappe.sendmail(
            recipients=[alert_email],
            subject=f"SLA late: {request.name}",
            message=f"{escape_html(request.customer_name)} ki repair {request.sla_date} tak honi thi.",
        )
        frappe.db.set_value(
            "Repair Request", request.name, "sla_alert_sent", 1, update_modified=False
        )
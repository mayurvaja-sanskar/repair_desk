# Copyright (c) 2026, Repair Desk and contributors
# For license information, please see license.txt

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_to_date, flt, now_datetime


class RepairRequest(Document):
    def validate(self):
        self.validate_phone()
        self.set_defaults_from_settings()
        self.calculate_amounts()

    def before_submit(self):
        if not self.technician:
            frappe.throw(_("Submit se pehle Technician assign karo."))

    def validate_phone(self):
        if not re.fullmatch(r"[6-9]\d{9}", (self.phone or "").strip()):
            frappe.throw(_("10 digit ka sahi mobile number daalo."))

    def set_defaults_from_settings(self):
        settings = frappe.get_cached_doc("Repair Desk Settings")

        if self.is_new():
            self.visit_charge = settings.visit_charge

        if not self.sla_date:
            self.sla_date = add_to_date(now_datetime(), hours=settings.sla_hours)

    def calculate_amounts(self):
        parts_total = 0

        for row in self.parts:
            if flt(row.qty) <= 0:
                frappe.throw(_("Row {0}: Qty 0 se zyada honi chahiye.").format(row.idx))

            if flt(row.rate) < 0:
                frappe.throw(_("Row {0}: Rate negative nahi ho sakta.").format(row.idx))

            row.amount = flt(row.qty) * flt(row.rate)
            parts_total += row.amount

        self.total_amount = parts_total + flt(self.visit_charge)


@frappe.whitelist()
def suggest_technician(device_category):
    frappe.has_permission("Repair Request", "write", throw=True)

    technicians = frappe.get_all(
        "Technician",
        filters={"is_active": 1, "skill": device_category},
        pluck="name",
        order_by="name asc",
    )
    if not technicians:
        return None

    def pending_jobs(technician):
        return frappe.db.count(
            "Repair Request",
            {"technician": technician, "status": ["!=", "Completed"], "docstatus": ["<", 2]},
        )

    return min(technicians, key=pending_jobs)
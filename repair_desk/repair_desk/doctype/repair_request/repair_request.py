# Copyright (c) 2026, Repair Desk and contributors
# For license information, please see license.txt

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_months, add_to_date, flt, getdate, now_datetime, today


class RepairRequest(Document):
    def validate(self):
        self.validate_phone()
        self.set_defaults_from_settings()
        self.calculate_amounts()

    def before_submit(self):
        if not self.technician:
            frappe.throw(_("Submit se pehle Technician assign karo."))
        self.status = "Completed"

    def validate_phone(self):
        if not re.fullmatch(r"[6-9]\d{9}", (self.phone or "").strip()):
            frappe.throw(_("10 digit ka sahi mobile number daalo."))

    def set_defaults_from_settings(self):
        settings = frappe.get_cached_doc("Repair Desk Settings")

        if not self.request_date:
            self.request_date = today()

        if not self.sla_date:
            self.sla_date = add_to_date(now_datetime(), hours=settings.sla_hours)

        self.under_warranty = 0
        if self.purchase_date:
            warranty_end = getdate(add_months(self.purchase_date, settings.warranty_months))
            self.under_warranty = int(warranty_end >= getdate(self.request_date))

        self.visit_charge = 0 if self.under_warranty else settings.visit_charge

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


@frappe.whitelist(methods=["POST"])
def make_sales_invoice(repair_request):
    doc = frappe.get_doc("Repair Request", repair_request)
    doc.check_permission("write")
    frappe.has_permission("Sales Invoice", "create", throw=True)

    if doc.docstatus != 1:
        frappe.throw(_("Pehle Repair Request submit karo."))
    if not doc.customer:
        frappe.throw(_("Pehle Customer chuno aur Update dabao."))
    if doc.sales_invoice:
        return doc.sales_invoice
    if not doc.parts and not doc.visit_charge:
        frappe.throw(_("Warranty repair hai aur koi part nahi, bill banane ko kuch nahi."))

    invoice = frappe.new_doc("Sales Invoice")
    invoice.customer = doc.customer

    for row in doc.parts:
        invoice.append("items", {"item_code": row.item, "qty": row.qty, "rate": row.rate})

    if doc.visit_charge:
        invoice.append("items", {"item_code": "Visit Charge", "qty": 1, "rate": doc.visit_charge})

    invoice.set_missing_values()
    invoice.insert()
    doc.db_set("sales_invoice", invoice.name)
    return invoice.name
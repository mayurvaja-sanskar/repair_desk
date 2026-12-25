const API = "repair_desk.repair_desk.doctype.repair_request.repair_request";

frappe.ui.form.on("Repair Request", {
    setup(frm) {
        frm.set_query("technician", () => ({
            filters: { is_active: 1, skill: frm.doc.device_category },
        }));
    },

    refresh(frm) {
        if (frm.doc.docstatus === 1 && !frm.doc.sales_invoice) {
            frm.add_custom_button(__("Create Sales Invoice"), () => create_invoice(frm));
        }

        if (frm.doc.docstatus === 0) {
            frm.add_custom_button(__("Add Part"), () => open_part_dialog(frm));
            frm.add_custom_button(__("Assign Technician"), () => assign_technician(frm));
        }
    },

    device_category(frm) {
        frm.set_value("technician", "");
    },

    technician(frm) {
        if (frm.doc.technician && frm.doc.status === "Open") {
            frm.set_value("status", "Assigned");
        }
    },
});

frappe.ui.form.on("Repair Part", {
    qty: update_row,
    rate: update_row,
    parts_remove: update_total,
});

function update_row(frm, cdt, cdn) {
    const row = locals[cdt][cdn];
    frappe.model.set_value(cdt, cdn, "amount", flt(row.qty) * flt(row.rate));
    update_total(frm);
}

function update_total(frm) {
    const parts = (frm.doc.parts || []).reduce((sum, row) => sum + flt(row.amount), 0);
    frm.set_value("total_amount", parts + flt(frm.doc.visit_charge));
}

async function assign_technician(frm) {
    if (!frm.doc.device_category) {
        frappe.msgprint(__("Pehle Device Category chuno."));
        return;
    }
    const { message } = await frappe.call({
        method: `${API}.suggest_technician`,
        args: { device_category: frm.doc.device_category },
    });
    if (message) {
        frm.set_value("technician", message);
    } else {
        frappe.msgprint(__("Is category ka koi active technician nahi hai."));
    }
}

async function create_invoice(frm) {
    const { message } = await frappe.call({
        method: `${API}.make_sales_invoice`,
        args: { repair_request: frm.doc.name },
    });
    if (message) frappe.set_route("Form", "Sales Invoice", message);
}

function open_part_dialog(frm) {
    const dialog = new frappe.ui.Dialog({
        title: __("Add Part"),
        fields: [
            { fieldname: "item", label: __("Item"), fieldtype: "Link", options: "Item", reqd: 1 },
            { fieldname: "qty", label: __("Qty"), fieldtype: "Float", default: 1, reqd: 1 },
            { fieldname: "rate", label: __("Rate"), fieldtype: "Currency", reqd: 1 },
        ],
        primary_action_label: __("Add"),
        primary_action(values) {
            if (values.qty <= 0 || values.rate < 0) {
                frappe.msgprint(__("Qty 0 se zyada aur Rate 0 ya zyada hona chahiye."));
                return;
            }
            frm.add_child("parts", { ...values, amount: values.qty * values.rate });
            frm.refresh_field("parts");
            update_total(frm);
            dialog.hide();
        },
    });
    dialog.show();
}
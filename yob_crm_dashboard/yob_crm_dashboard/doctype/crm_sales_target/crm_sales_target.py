from decimal import Decimal, InvalidOperation

import frappe
from frappe.model.document import Document
from frappe.utils import get_last_day, getdate


class CRMSalesTarget(Document):
    def validate(self):
        if not self.period_start or not self.period_end:
            frappe.throw("Both period dates are required.")
        start = getdate(self.period_start)
        if start.day != 1 or getdate(self.period_end) != get_last_day(start):
            frappe.throw("The period must cover one complete calendar month.")
        if self.currency != "INR":
            frappe.throw("Sales targets require INR.")
        revenue = _number(self.revenue_target, "Revenue Target")
        if revenue <= 0 or round(revenue, self.precision("revenue_target")) <= 0:
            frappe.throw(
                "Revenue Target must be positive at the configured currency precision."
            )
        if self.deal_count_target not in (None, ""):
            count = _number(self.deal_count_target, "Deal Count Target")
            if count < 0 or count != count.to_integral_value():
                frappe.throw("Deal Count Target must be a nonnegative integer.")


def _number(value, label):
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        frappe.throw(f"{label} must be numeric.")
    if not number.is_finite():
        frappe.throw(f"{label} must be finite.")
    return number


def on_doctype_update():
    frappe.db.add_unique("CRM Sales Target", ["salesperson", "period_start"])

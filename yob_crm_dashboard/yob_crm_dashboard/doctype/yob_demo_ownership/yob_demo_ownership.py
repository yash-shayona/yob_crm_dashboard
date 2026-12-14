import frappe
from frappe.model.document import Document

from yob_crm_dashboard.demo_data.ownership import INTERNAL


class YOBDemoOwnership(Document):
    def validate(self):
        if self.flags.yob_demo_internal is not INTERNAL or not self.flags.in_insert:
            frappe.throw(
                "Demo ownership evidence is read-only.", frappe.PermissionError
            )

    def before_rename(self, old, new, merge=False):
        frappe.throw("Demo ownership evidence is read-only.", frappe.PermissionError)

    def on_trash(self):
        if (
            not frappe.flags.in_uninstall
            and self.flags.yob_demo_internal is not INTERNAL
        ):
            frappe.throw(
                "Demo ownership evidence is read-only.", frappe.PermissionError
            )

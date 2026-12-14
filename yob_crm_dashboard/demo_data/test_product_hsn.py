from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import frappe

from . import loader


class ProductHSNTest(TestCase):
    def setUp(self):
        self.products = [{"code": "YOB-DEMO-MFG-M01", "name": "Demo machine"}]

    def test_site_without_india_compliance_needs_no_mapping(self):
        products = [{**self.products[0], "gst_hsn_code": "123456"}]
        with patch.object(frappe, "get_installed_apps", return_value=["erpnext"]):
            self.assertEqual(loader._product_hsn_codes(products), {})

    def test_required_hsn_preflight_names_item_and_uses_native_validator(self):
        from india_compliance.gst_india import utils
        from india_compliance.gst_india.doctype.gst_hsn_code import gst_hsn_code

        def throw(message, exc=frappe.ValidationError):
            raise exc(message)

        db = SimpleNamespace(exists=lambda dt, name: dt == "GST HSN Code")
        with (
            patch.object(
                frappe, "get_installed_apps", return_value=["india_compliance"]
            ),
            patch.object(frappe, "get_meta", return_value=Mock()),
            patch.object(frappe.local, "db", db, create=True),
            patch.object(frappe, "throw", side_effect=throw),
            patch.object(
                loader, "load_products", return_value={"products": self.products}
            ),
            patch.object(utils, "get_hsn_settings", return_value=(1, (6, 8))),
            patch.object(gst_hsn_code, "validate_hsn_code") as native,
        ):
            with self.assertRaisesRegex(frappe.MandatoryError, "M01.*Demo machine"):
                loader._product_hsn_codes(self.products)
            # A synthetic code checks pass-through to native validation.
            mapping = {"YOB-DEMO-MFG-M01": "123456"}
            self.assertEqual(loader._product_hsn_codes(self.products, mapping), mapping)
            native.assert_called_once_with("123456")
            products = [{**self.products[0], "gst_hsn_code": "234567"}]
            self.assertEqual(
                loader._product_hsn_codes(products),
                {"YOB-DEMO-MFG-M01": "234567"},
            )
            native.assert_called_with("234567")
            self.assertEqual(loader._product_hsn_codes(products, mapping), mapping)
            native.assert_called_with("123456")

"""Read-only profile contract checks with an isolated IT fixture directory."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import frappe

from . import cleanup, deals, ownership, profiles, quotation_tracking, tasks


class ProfileFixtureTest(TestCase):
	def setUp(self):
		self.temp = TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.root = Path(self.temp.name)
		manufacturing = profiles.root("manufacturing")
		for name in profiles.REQUIRED:
			data = json.loads((manufacturing / f"{name}.json").read_text())
			if name == "quotation_tracking":
				for case in data["cases"]:
					case["lead_id"] = "ITS-L-" + case.pop("lead").rsplit("-", 1)[1][-3:]
					case.pop("deal")
			rendered = json.dumps(data).replace("YOB-DEMO-MFG-", "YOB-DEMO-ITS-")
			rendered = rendered.replace("MFG-", "ITS-").replace("yob.mfg.", "yob.its.")
			rendered = rendered.replace('"manufacturing"', '"it_services"')
			rendered = rendered.replace("Demo/Making", "Demo / Technical Discussion")
			rendered = rendered.replace("Proposal/Quotation", "Proposal / Quotation")
			(self.root / f"{name}.json").write_text(rendered)
		self.path = patch.object(frappe, "get_app_path", return_value=str(self.root))
		self.path.start()
		self.addCleanup(self.path.stop)

		def reject(message):
			raise frappe.ValidationError(message)

		self.throw = patch.object(frappe, "throw", side_effect=reject)
		self.throw.start()
		self.addCleanup(self.throw.stop)

	def test_it_graph_and_sequential_contexts(self):
		with profiles.selected("it_services"):
			profiles.validate()
			self.assertTrue(tasks._load()[0]["id"].startswith("ITS-"))
			self.assertEqual(deals._load()[0]["status"], "Negotiation")
			self.assertEqual(quotation_tracking._case_lead_id({"lead_id": "ITS-L-010"}), "ITS-L-010")
		self.assertEqual(profiles.get().key, "manufacturing")
		self.assertEqual(
			quotation_tracking._case_lead_id({"lead": "CRM-LEAD-2026-00010", "deal": "CRM-DEAL-2026-00010"}),
			"MFG-L-010",
		)

	def test_row_counts_are_profile_data(self):
		for name, key in (("deals", "deals"), ("tasks", "tasks")):
			path = self.root / f"{name}.json"
			data = json.loads(path.read_text())
			data[key] = data[key][:2]
			path.write_text(json.dumps(data))
		with profiles.selected("it_services"):
			self.assertEqual(len(deals._load()), 2)
			self.assertEqual(len(tasks._load()), 2)

	def test_missing_file_fails_closed(self):
		(self.root / "deals.json").unlink()
		with self.assertRaisesRegex(frappe.ValidationError, "pending ITS02"):
			profiles.validate("it_services")

	def test_bad_reference_fails_before_site_checks(self):
		path = self.root / "deals.json"
		data = json.loads(path.read_text())
		data["deals"][0]["lead_id"] = "ITS-L-UNKNOWN"
		path.write_text(json.dumps(data))
		with self.assertRaisesRegex(frappe.ValidationError, "invalid fixture reference"):
			profiles.validate("it_services")

	def test_rejects_paths_and_unknown_profiles(self):
		for key in ("../manufacturing", "unknown", self.root):
			with self.assertRaises(frappe.ValidationError):
				profiles.get(key)

	def test_conflicting_retained_user_blocks_profile(self):
		def exists(doctype, filters):
			return doctype == "User" and filters == {"name": ["like", "yob.mfg.%"]}

		with (
			patch.object(
				frappe.local,
				"db",
				SimpleNamespace(exists=exists, table_exists=lambda doctype: False),
				create=True,
			),
			self.assertRaisesRegex(frappe.ValidationError, "contains manufacturing"),
		):
			profiles.require_single_site_profile("it_services")

	def test_mixed_tracked_cohorts_block_cleanup_confirmation(self):
		rows = [
			SimpleNamespace(document_type="User", document_name="yob.mfg.a@example.com"),
			SimpleNamespace(document_type="User", document_name="yob.its.a@example.com"),
		]

		def get_all(doctype, **kwargs):
			return rows if doctype == ownership.DOCTYPE else []

		with (
			patch.object(frappe, "get_all", side_effect=get_all),
			patch.object(
				frappe.local,
				"db",
				SimpleNamespace(table_exists=lambda doctype: False),
				create=True,
			),
		):
			plan, _, _ = cleanup._plan()
		self.assertNotIn("confirmation", plan)
		self.assertIn("Mixed demo profile cohorts", plan["conflicts"][0])

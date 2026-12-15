"""Read-only importer regressions for the shipped industry profiles."""

import hashlib
from contextlib import ExitStack, redirect_stdout
from datetime import date, timedelta
from io import StringIO
from unittest import TestCase
from unittest.mock import Mock, patch

import frappe

from . import bootstrap, profiles, quotations
from . import quotation_tracking as tracking


class QuotationProfileTest(TestCase):
	def setUp(self):
		self.stack = ExitStack()
		self.addCleanup(self.stack.close)

		def reject(message):
			raise frappe.ValidationError(message)

		self.stack.enter_context(patch.object(frappe, "throw", side_effect=reject))
		self.today = date(2026, 12, 15)
		self.deal = frappe._dict(
			name="DEAL",
			lead="LEAD",
			organization="Fictional organization",
			currency="INR",
			net_total=100,
			products=[{}],
			creation=self.today - timedelta(days=20),
			deal_owner="owner@example.com",
			check_permission=Mock(),
		)
		self.lead = frappe._dict(
			name="LEAD",
			email="lead@example.com",
			organization=self.deal.organization,
			converted=1,
			check_permission=Mock(),
		)
		self.spec = dict(
			lead_email=self.lead.email,
			organization=self.deal.organization,
			expected_net_total=100,
			kind="pending",
		)
		self.stack.enter_context(
			patch.object(
				frappe,
				"get_doc",
				side_effect=lambda dt, name: (self.deal if dt == "CRM Deal" else self.lead),
			)
		)
		self.stack.enter_context(
			patch.object(
				frappe,
				"get_all",
				side_effect=lambda dt, **kw: {
					"CRM Lead": ["LEAD"],
					"CRM Deal": ["DEAL"],
				}.get(dt, []),
			)
		)
		db = Mock()
		db.exists.side_effect = lambda dt, *args: dt == "Contact"
		db.get_value.side_effect = lambda dt, *args, **kw: (
			frappe._dict(item_name="Service", stock_uom="Nos", disabled=0, is_sales_item=1)
			if dt == "Item"
			else 1
		)
		self.stack.enter_context(patch.object(frappe.local, "db", db, create=True))
		self.stack.enter_context(patch.object(quotations, "get_primary_contact", return_value="CONTACT"))
		self.stack.enter_context(patch.object(quotations, "get_local_customer", return_value=None))
		self.stack.enter_context(
			patch.object(
				quotations,
				"prefill_quotation_items",
				return_value=[
					dict(
						item_code="SERVICE",
						qty=1,
						price_list_rate=100,
						discount_percentage=0,
					)
				],
			)
		)
		self.stack.enter_context(patch.object(tracking, "get_primary_contact", return_value="CONTACT"))
		self.stack.enter_context(
			patch.object(
				tracking,
				"_items",
				return_value=[dict(item_code="SERVICE", qty=1, rate=100)],
			)
		)
		self.stack.enter_context(patch.object(tracking, "_linked_customer", return_value=None))
		self.stack.enter_context(patch.object(tracking, "_quotes_for", return_value=[]))

	def history(self, stage, when=None):
		self.deal.status_change_log = [frappe._dict({"from": stage, "from_date": when})]

	def prepare(self):
		return quotations._prepare(self.spec, "COMPANY", "PRICE", self.today)[3]

	def prepare_case(self):
		spec = dict(
			deal="DEAL",
			lead="LEAD",
			case="pending_blank",
			quotation_day=-7,
			valid_until_day=14,
		)
		return tracking._prepare_case(spec, "COMPANY", "PRICE", set(), {self.lead.email: self.deal})

	def test_ordinary_eligibility_and_proposal_dates_for_both_profiles(self):
		for profile, proposal, early in (
			("manufacturing", "Proposal/Quotation", "Demo/Making"),
			("it_services", "Proposal / Quotation", "Demo / Technical Discussion"),
		):
			with self.subTest(profile=profile), profiles.selected(profile):
				self.assertEqual(profiles.proposal_stage(), proposal)
				self.assertEqual(
					profiles.quotation_stages(),
					(proposal, "Negotiation", "Ready to Close"),
				)
				self.history(proposal, self.today - timedelta(days=3))
				for stage in profiles.quotation_stages():
					self.deal.status = stage
					self.assertEqual(
						self.prepare()["transaction_date"],
						self.today - timedelta(days=3),
					)
				for stage in (early, "Qualification", "Won", "Lost", "On Hold"):
					self.deal.status = stage
					with self.assertRaisesRegex(frappe.ValidationError, "no longer at quotation stage"):
						self.prepare()
				self.deal.status = proposal
				for history, when in (
					(
						"Proposal / Quotation" if profile == "manufacturing" else "Proposal/Quotation",
						self.today,
					),
					(proposal, None),
				):
					self.history(history, when)
					with self.assertRaisesRegex(frappe.ValidationError, "Missing proposal stage date"):
						self.prepare()
				self.history(proposal, self.today + timedelta(days=1))
				with self.assertRaisesRegex(frappe.ValidationError, "Future proposal date"):
					self.prepare()
				self.history(proposal, self.today)
				self.spec["kind"] = "expired"
				with self.assertRaisesRegex(frappe.ValidationError, "historical expired quote"):
					self.prepare()
				self.history(proposal, self.today - timedelta(days=3))
				self.assertLess(self.prepare()["valid_till"], self.today)
				self.spec["kind"] = "pending"

	def test_tracking_history_and_validity_for_both_profiles(self):
		for profile in profiles.PROFILES:
			with self.subTest(profile=profile), profiles.selected(profile):
				self.deal.status = profiles.proposal_stage()
				self.history(profiles.proposal_stage(), self.today - timedelta(days=3))
				plan = self.prepare_case()
				self.assertEqual(plan.first_allowed_date, self.today - timedelta(days=3))
				tracking._validate_dates(plan, self.today)
				self.history(profiles.proposal_stage(), self.today - timedelta(days=30))
				self.assertEqual(self.prepare_case().first_allowed_date, self.deal.creation)
				for stage, when in (
					("unrelated", self.today),
					(profiles.proposal_stage(), None),
				):
					self.history(stage, when)
					with self.assertRaisesRegex(frappe.ValidationError, "no dated"):
						self.prepare_case()
				self.history(profiles.proposal_stage(), self.today + timedelta(days=1))
				with self.assertRaisesRegex(frappe.ValidationError, "fixture dates"):
					tracking._validate_dates(self.prepare_case(), self.today)


class SuppliedFixtureTest(TestCase):
	def test_actual_profile_contract_without_database(self):
		with patch.object(frappe.local, "db", Mock(spec=[]), create=True):
			data = profiles.validate("it_services")
		for name, key, count in (
			("users", None, 9),
			("organizations", "organizations", 100),
			("products", "products", 25),
			("leads", "leads", 250),
			("deals", "deals", 150),
			("tasks", "tasks", 450),
			("activities", "calls", 200),
			("activities", "notes", 150),
			("quotations", "quotations", 60),
			("quotation_tracking", "cases", 38),
			("sales_targets", "targets", 24),
		):
			self.assertEqual(len(data[name] if key is None else data[name][key]), count, name)
		self.assertEqual(
			sum(len(row["contacts"]) for row in data["organizations"]["organizations"]),
			150,
		)
		self.assertEqual(sum(len(row["products"]) for row in data["deals"]["deals"]), 415)

	def test_tracking_plan_counts_and_dates_from_actual_fixtures(self):
		anchor = date(2026, 12, 15)
		for profile, expected in (
			(
				"manufacturing",
				"8 cases, 9 quotations (8 submitted and 1 cancelled), 2 submitted orders",
			),
			(
				"it_services",
				"38 cases, 40 quotations (38 submitted and 2 cancelled), 30 submitted orders",
			),
		):
			with self.subTest(profile=profile), profiles.selected(profile):
				reason, cases = tracking._fixture()
				plans = []
				for case in cases:
					items = [dict(item_code="SERVICE", qty=1, rate=100)]
					plan = tracking.CasePlan(
						dict(case, lead="LEAD"),
						"DEAL",
						"COMPANY",
						"PRICE",
						"CONTACT",
						anchor - timedelta(days=120),
						items,
						items if case["case"] in tracking.ORDER_CASES else [],
						None,
						[],
					)
					tracking._validate_dates(plan, anchor)
					plans.append(plan)
				output = StringIO()
				with redirect_stdout(output):
					tracking._print_plan(plans, anchor, reason, True)
				self.assertIn(expected, output.getvalue())

	def test_install_message_when_present_or_missing(self):
		for present in (True, False):
			output = StringIO()
			with (
				patch.object(profiles, "root") as root,
				patch.object(frappe.local, "site", "example.localhost", create=True),
				redirect_stdout(output),
			):
				root.return_value.__truediv__.return_value.is_file.return_value = present
				with patch.object(frappe.local, "conf", frappe._dict(insights_path=None), create=True):
					bootstrap.after_sync()
			self.assertEqual("fixture set pending ITS02" in output.getvalue(), not present)

	def test_supplied_fixture_sha256(self):
		expected = {
			"activities.json": "a45687e027e63c0e91a3e55581569cc177c1b1784f7fd8f92a0d516e86aa67c1",
			"deals.json": "932a4a7475d80dc57491f4d76a2d393440f81ae3ca658f77dfdbce2970cd9f8a",
			"leads.json": "06826770b5d4846cbbea943be437e38a59264102ec9626906053202c6d70f481",
			"masters.json": "37283d79051e8f534df5e8745772986004107589abcd1fb3f6c3dae2a7689349",
			"organizations.json": "1a8feb12fdeaf058688fca7e9496410db3838faa6da31013296407e6fb101246",
			"products.json": "52baaff97484a293798535d659223df85866dc62a29752883667968fe6ba3b2d",
			"quotation_tracking.json": "d59d8dacb55349cd084b82e050eaff90a4eb496b6672c7bab2ebe0422ad51e81",
			"quotations.json": "56bd357bb7f6e9a9ca7d6471021f6f3e4d689f8259c4df9ff715121d12d69687",
			"sales_targets.json": "7f27c4c89e84ed59b8b00cc5ccc2e0554af285a5c96956bcfe8a212108cce34b",
			"tasks.json": "1880314d8ece71cba9581eab45ce48cfa1010367cd36aedf528e1c6de5cca804",
			"users.json": "82ac2e4d2c4bab9b54c00d4024e15840578d48b833f2f738922b67c5d621e8d3",
		}
		root = profiles.root("it_services")
		self.assertEqual({p.name for p in root.glob("*.json")}, set(expected))
		for name, digest in expected.items():
			self.assertEqual(hashlib.sha256((root / name).read_bytes()).hexdigest(), digest, name)

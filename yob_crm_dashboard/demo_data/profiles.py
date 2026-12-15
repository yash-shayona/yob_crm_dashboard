"""Registered demo datasets and a scoped selection for legacy importer helpers."""

import json
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path

import frappe


@dataclass(frozen=True)
class Profile:
	key: str
	company: str
	abbreviation: str
	item_prefix: str
	user_prefix: str
	fixture_prefix: str
	target_prefix: str
	stages: tuple[tuple[str, str, int], ...]


PROFILES = {
	"manufacturing": Profile(
		"manufacturing",
		"YOB Demo Manufacturing",
		"YDM",
		"YOB-DEMO-MFG-",
		"yob.mfg.",
		"MFG-",
		"MFG-TARGET-",
		(
			("Qualification", "Open", 10),
			("Demo/Making", "Ongoing", 25),
			("Proposal/Quotation", "Ongoing", 50),
			("Negotiation", "Ongoing", 70),
			("Ready to Close", "Ongoing", 90),
			("On Hold", "On Hold", 25),
			("Won", "Won", 100),
			("Lost", "Lost", 0),
		),
	),
	"it_services": Profile(
		"it_services",
		"YOB Demo IT Services",
		"YDI",
		"YOB-DEMO-ITS-",
		"yob.its.",
		"ITS-",
		"ITS-TARGET-",
		(
			("Qualification", "Open", 10),
			("Requirement Analysis", "Ongoing", 25),
			("Demo / Technical Discussion", "Ongoing", 40),
			("Proposal / Quotation", "Ongoing", 60),
			("Negotiation", "Ongoing", 75),
			("Ready to Close", "Ongoing", 90),
			("On Hold", "On Hold", 25),
			("Won", "Won", 100),
			("Lost", "Lost", 0),
		),
	),
}

REQUIRED = (
	"masters",
	"users",
	"organizations",
	"products",
	"leads",
	"deals",
	"tasks",
	"activities",
	"quotations",
	"quotation_tracking",
	"sales_targets",
)
_selected = ContextVar("yob_demo_profile", default="manufacturing")


def get(profile=None):
	key = _selected.get() if profile is None else profile
	if not isinstance(key, str) or key not in PROFILES:
		frappe.throw("Unsupported demo profile. Choose manufacturing or it_services.")
	return PROFILES[key]


@contextmanager
def selected(profile):
	config = get(profile)
	token = _selected.set(config.key)
	try:
		yield config
	finally:
		_selected.reset(token)


def root(profile=None):
	return Path(frappe.get_app_path("yob_crm_dashboard", "demo_data", get(profile).key))


def status_types(profile=None):
	return {name: kind for name, kind, _ in get(profile).stages}


def proposal_stage(profile=None):
	"""Return the exact proposal label for the selected registered profile."""
	return {
		"manufacturing": "Proposal/Quotation",
		"it_services": "Proposal / Quotation",
	}[get(profile).key]


def quotation_stages(profile=None):
	"""Open/ongoing stages at or after the selected profile's proposal."""
	progress = tuple(name for name, kind, _ in get(profile).stages if kind in ("Open", "Ongoing"))
	return progress[progress.index(proposal_stage(profile)) :]


def stage_paths(profile=None):
	"""Progress through open stages; terminal stages retain their history."""
	stages = get(profile).stages
	progress = [name for name, kind, _ in stages if kind in ("Open", "Ongoing")]
	paths = {name: progress[:index] for index, name in enumerate(progress)}
	paths.update(
		{
			"On Hold": progress[:3],
			"Won": progress,
			"Lost": progress[:-1],
		}
	)
	return paths


def load(name, profile=None):
	if name not in REQUIRED:
		frappe.throw("Unknown demo fixture.")
	config = get(profile)
	path = root(config.key) / f"{name}.json"
	if not path.is_file():
		frappe.throw(f"{config.key} full fixture set is pending ITS02: missing {name}.json.")
	try:
		with path.open(encoding="utf-8") as stream:
			data = json.load(stream)
	except (OSError, ValueError) as error:
		frappe.throw(f"Invalid {config.key} {name}.json: {error}")
	if name == "users":
		if not isinstance(data, list):
			frappe.throw(f"Invalid {config.key} users fixture.")
	elif not isinstance(data, dict) or ("profile" in data and data["profile"] != config.key):
		frappe.throw(f"Invalid {config.key} {name} fixture profile.")
	return data


def validate(profile=None):
	"""Reject incomplete or cross-profile fixtures before native setup writes."""
	config = get(profile)
	data = {name: load(name, config.key) for name in REQUIRED}
	for name, fixture in data.items():
		if name != "users":
			if name != "masters" and fixture.get("profile") != config.key:
				frappe.throw(f"Invalid {name} profile.")
			if "schema_version" in fixture and fixture["schema_version"] != 1:
				frappe.throw(f"Invalid {name} schema version.")
			if "currency" in fixture and fixture["currency"] != "INR":
				frappe.throw(f"Invalid {name} currency.")
	users = data["users"]
	user_emails = {row["email"] for row in users}
	if len(user_emails) != len(users) or any(
		not email.startswith(config.user_prefix) or not email.endswith("@example.com")
		for email in user_emails
	):
		frappe.throw("Invalid or duplicate demo user identities.")
	for user in users:
		if user.get("reports_to") and user["reports_to"] not in user_emails:
			frappe.throw("Demo hierarchy references an unknown manager.")
	products = data["products"]["products"]
	items = {row["code"] for row in products}
	if len(items) != len(products) or any(not code.startswith(config.item_prefix) for code in items):
		frappe.throw("Invalid or duplicate demo product identities.")
	orgs = data["organizations"]["organizations"]
	org_names = {row["organization_name"] for row in orgs}
	if len(org_names) != len(orgs):
		frappe.throw("Duplicate demo organizations.")
	leads = data["leads"]["leads"]
	leads_by_id = {row["id"]: row for row in leads}
	leads_by_email = {row["email"]: row for row in leads}
	if len(leads_by_id) != len(leads) or len(leads_by_email) != len(leads):
		frappe.throw("Duplicate demo leads.")
	for row in leads:
		if (
			not row["id"].startswith(config.fixture_prefix)
			or row["organization"] not in org_names
			or row["lead_owner"] not in user_emails
		):
			frappe.throw("Demo lead has an invalid fixture reference.")
	master = data["masters"]
	for row in orgs:
		if row["industry"] not in master["industries"] or row["territory"] not in master["territories"]:
			frappe.throw("Demo organization references an unknown master.")
	for row in leads:
		if (
			row["industry"] not in master["industries"]
			or row["territory"] not in master["territories"]
			or row["source"] not in master["sources"]
		):
			frappe.throw("Demo lead references an unknown master.")
	for row in data["deals"]["deals"]:
		lead = leads_by_id.get(row["lead_id"])
		if (
			not lead
			or lead["email"] != row["lead_email"]
			or row["deal_owner"] not in user_emails
			or any(product["item_code"] not in items for product in row["products"])
		):
			frappe.throw("Demo deal has an invalid fixture reference.")
		if row["status"] not in status_types(config.key):
			frappe.throw("Demo deal references an unknown stage.")
	deal_ids = {row["lead_id"] for row in data["deals"]["deals"]}
	if len(deal_ids) != len(data["deals"]["deals"]):
		frappe.throw("Duplicate demo deal conversion candidates.")
	for case in data["quotation_tracking"]["cases"]:
		if config.key == "manufacturing":
			lead_name, deal_name = case["lead"], case["deal"]
			if (
				not lead_name.startswith("CRM-LEAD-")
				or not deal_name.startswith("CRM-DEAL-")
				or lead_name.rsplit("-", 1)[1] != deal_name.rsplit("-", 1)[1]
			):
				frappe.throw("Invalid legacy quotation case reference.")
			lead_id = "MFG-L-" + lead_name.rsplit("-", 1)[1][-3:]
		else:
			lead_id = case.get("lead_id")
		if lead_id not in deal_ids:
			frappe.throw("Quotation case references an unknown fixture Deal.")
	for name in ("tasks", "quotations"):
		for row in data[name][name]:
			if row["lead_email"] not in leads_by_email:
				frappe.throw(f"Demo {name} references an unknown lead.")
	task_ids = [row["id"] for row in data["tasks"]["tasks"]]
	if len(task_ids) != len(set(task_ids)) or any(
		not identity.startswith(config.fixture_prefix) for identity in task_ids
	):
		frappe.throw("Invalid or duplicate demo task identities.")
	for name in ("calls", "notes"):
		ids = [row["id"] for row in data["activities"][name]]
		if len(ids) != len(set(ids)) or any(
			not identity.startswith(config.fixture_prefix) for identity in ids
		):
			frappe.throw(f"Invalid or duplicate demo {name} identities.")
		for row in data["activities"][name]:
			if row["lead_email"] not in leads_by_email or row["user"] not in user_emails:
				frappe.throw(f"Demo {name} has an invalid fixture reference.")
	target_keys = set()
	owners = set()
	for row in data["sales_targets"]["targets"]:
		if row["salesperson"] not in user_emails:
			frappe.throw("Demo target references an unknown salesperson.")
		if type(row["month_offset"]) is not int or row["month_offset"] not in range(-3, 1):
			frappe.throw("Invalid sales target month offset.")
		key = row["salesperson"], row["month_offset"]
		if key in target_keys:
			frappe.throw("Duplicate demo salesperson month.")
		target_keys.add(key)
		owners.add(row["salesperson"])
	if len(target_keys) != 4 * len(owners):
		frappe.throw("Each demo salesperson needs four target months.")
	from .quotation_tracking import _fixture

	with selected(config.key):
		_fixture()
	return data


def require_single_site_profile(profile=None):
	"""Use retained users and tracked or fixture identities as cohort evidence."""
	selected = get(profile)
	for other in PROFILES.values():
		if other.key == selected.key:
			continue
		for doctype, field, prefix in (
			("User", "name", other.user_prefix),
			("Item", "name", other.item_prefix),
			("CRM Sales Target", "name", other.target_prefix),
		):
			if doctype == "CRM Sales Target" and not frappe.db.table_exists(doctype):
				continue
			if frappe.db.exists(doctype, {field: ["like", prefix + "%"]}):
				frappe.throw(f"This site contains {other.key} demo identities; cannot seed {selected.key}.")
		# Ownership rows are evidence even after the corresponding document was removed.
		if frappe.db.table_exists("YOB Demo Ownership"):
			for doctype, prefix in (
				("User", other.user_prefix),
				("Item", other.item_prefix),
				("CRM Sales Target", other.target_prefix),
			):
				if frappe.db.exists(
					"YOB Demo Ownership",
					{
						"document_type": doctype,
						"document_name": ["like", prefix + "%"],
					},
				):
					frappe.throw(f"Tracked {other.key} demo identities conflict with {selected.key}.")

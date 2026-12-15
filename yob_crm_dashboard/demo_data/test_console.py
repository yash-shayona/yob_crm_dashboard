"""Console formatting without site connections or business writes."""

import json
from contextlib import nullcontext, redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import click
import frappe

from . import cleanup, console


class PrettyResultTest(TestCase):
	def test_bench_preview_prints_nested_json_once_and_keeps_apply_command(self):
		plan = {
			"records": [{"doctype": "CRM Lead", "name": "LEAD"}],
			"counts": {"CRM Lead": 1},
			"retained": {"User": 9},
			"conflicts": [],
			"confirmation": "token",
		}
		output = StringIO()
		with (
			click.Context(click.Command("execute")),
			patch.object(frappe, "only_for"),
			patch.object(frappe.local, "site", "demo.localhost", create=True),
			patch.object(frappe.local, "db", SimpleNamespace(read_only=nullcontext), create=True),
			patch.object(cleanup, "_plan", return_value=(plan, [], {})),
			redirect_stdout(output),
		):
			result = cleanup.preview()
		self.assertIsNone(result)  # Bench must not serialize a second compact result.
		lines = output.getvalue().splitlines()
		self.assertIn('cleanup.apply --kwargs \'{"confirmation": "token"}\'', lines[1])
		payload = "\n".join(lines[2:])
		self.assertIn('    "CRM Lead": 1', payload)
		self.assertEqual(json.loads(payload)["confirmation"], "token")

	def test_python_callers_keep_original_result_without_printing(self):
		result = {"counts": {"CRM Lead": 250}}
		output = StringIO()
		with redirect_stdout(output):
			self.assertIs(console.pretty_result(lambda: result)(), result)
		self.assertEqual(output.getvalue(), "")

	def test_list_results_and_other_click_commands(self):
		result = [{"created": 2}]
		function = console.pretty_result(lambda: result)
		output = StringIO()
		with click.Context(click.Command("execute")), redirect_stdout(output):
			self.assertIsNone(function())
		self.assertEqual(json.loads(output.getvalue()), result)
		with click.Context(click.Command("other")):
			self.assertIs(function(), result)

	def test_failures_are_propagated_without_result_output(self):
		@console.pretty_result
		def fail():
			raise ValueError("cleanup blocked")

		output = StringIO()
		with click.Context(click.Command("execute")), redirect_stdout(output):
			with self.assertRaisesRegex(ValueError, "cleanup blocked"):
				fail()
		self.assertEqual(output.getvalue(), "")

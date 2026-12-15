"""Keep full seed runs concise while preserving standalone importer details."""

from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps

import click
import frappe

_summarized = ContextVar("yob_demo_summarized_output", default=False)


@contextmanager
def summarized():
	token = _summarized.set(True)
	try:
		yield
	finally:
		_summarized.reset(token)


def print_detail(*args, **kwargs):
	"""Print routine importer progress unless the runner supplies summaries."""
	if not _summarized.get():
		print(*args, **kwargs)


def pretty_result(function):
	"""Print structured Bench results once; preserve return values for Python callers."""

	@wraps(function)
	def wrapped(*args, **kwargs):
		result = function(*args, **kwargs)
		context = click.get_current_context(silent=True)
		if context and context.command.name == "execute" and isinstance(result, (dict, list)):
			print(frappe.as_json(result, indent=2))
			return None
		return result

	return wrapped

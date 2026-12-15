"""Keep full seed runs concise while preserving standalone importer details."""

from contextlib import contextmanager
from contextvars import ContextVar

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

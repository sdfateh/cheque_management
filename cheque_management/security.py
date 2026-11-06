"""Server-only capability scopes for derived cheque records.

Capabilities live in ContextVars keyed to the actual document instance, never in
client-deserializable Document.flags. They do not bypass controller permissions.
"""

from contextlib import contextmanager
from contextvars import ContextVar

_trusted_cheques = ContextVar("trusted_cheque_documents", default=frozenset())
_capture_cheques = ContextVar("capture_cheque_documents", default=frozenset())


@contextmanager
def _cheque_scope(doc, capture=False):
	variable = _capture_cheques if capture else _trusted_cheques
	token = variable.set(variable.get() | {id(doc)})
	try:
		yield
	finally:
		variable.reset(token)


def _trusted_transition(doc):
	return id(doc) in _trusted_cheques.get()


def _trusted_capture(doc):
	return id(doc) in _capture_cheques.get()


def _save_cheque(doc, **kwargs):
	with _cheque_scope(doc):
		return doc.save(**kwargs)


def _insert_capture(doc):
	with _cheque_scope(doc, capture=True):
		return doc.insert()


_lifecycle_payments = ContextVar("lifecycle_payment_documents", default=frozenset())


@contextmanager
def _lifecycle_payment_scope(doc):
	token = _lifecycle_payments.set(_lifecycle_payments.get() | {id(doc)})
	try:
		yield
	finally:
		_lifecycle_payments.reset(token)


def _trusted_payment(doc):
	return id(doc) in _lifecycle_payments.get()

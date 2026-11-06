"""Regression coverage for document APIs outside the cheque SPA."""

import json
from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock, patch

import frappe
from frappe.tests import UnitTestCase

from cheque_management import cheque_events as events
from cheque_management import cheque_operations as ops
from cheque_management.cheque_management.doctype.mfg_cheque.mfg_cheque import MFGCheque
from cheque_management.security import _cheque_scope, _lifecycle_payment_scope


class TestChequeSecurity(UnitTestCase):
	def tracker(self, before=None, **updates):
		saved = frappe._dict(status="Received", amount=100, has_downstream_entries=0, allocations=[])
		saved.update(before or {})
		before = saved
		after = frappe._dict(before)
		after.update(updates)
		doc = SimpleNamespace(
			is_new=lambda: False,
			get_doc_before_save=lambda: before,
			get=after.get,
			meta=Mock(),
			has_downstream_entries=after.has_downstream_entries,
		)
		doc.has_value_changed = lambda fieldname: MFGCheque.has_value_changed(doc, fieldname)
		return doc

	def validate(self, doc):
		with patch.object(ops, "dimension_fieldnames", return_value=[]):
			MFGCheque.validate_locked_fields(doc)

	def test_direct_lifecycle_and_audit_changes_are_rejected(self):
		for field, value in {
			"status": "Cleared",
			"has_downstream_entries": 1,
			"deposit_journal_entry": "JE-X",
			"clear_payment_entry": "PE-X",
			"cancellation_reason": "forged",
			"fee_amount": 10,
			"replaced_by": "OTHER",
		}.items():
			with self.subTest(field=field), self.assertRaises(frappe.ValidationError):
				self.validate(self.tracker(**{field: value}))

	def test_capture_financial_facts_are_immutable_before_downstream(self):
		for field, value in {
			"amount": 999,
			"base_amount": 999,
			"direction": "Outbound",
			"source_payment_entry": "OTHER",
			"cheque_date": "2030-01-01",
			"party": "OTHER",
		}.items():
			with self.subTest(field=field), self.assertRaises(frappe.ValidationError):
				self.validate(self.tracker(**{field: value}))

	def test_resetting_downstream_does_not_unlock_saved_bank_account(self):
		with self.assertRaises(frappe.ValidationError):
			self.validate(
				self.tracker(
					before={"has_downstream_entries": 1, "bank_account": "Bank A"},
					has_downstream_entries=0,
					bank_account="Bank B",
				)
			)

	def test_json_roundtrip_preserves_protected_date_values(self):
		before = {"cheque_date": date(2026, 11, 6), "bounce_date": date(2026, 11, 7)}
		payload = json.loads(frappe.as_json(before))
		self.validate(self.tracker(before=before, **payload))

	def test_json_roundtrip_cannot_change_or_clear_protected_dates(self):
		for value in ("2026-11-07", None, ""):
			with self.subTest(value=value), self.assertRaises(frappe.ValidationError):
				# Frappe normalizes an empty date to today; clearing it must still fail.
				before = {"cheque_date": date(2026, 11, 6) if value else date.today()}
				self.validate(self.tracker(before=before, cheque_date=value))

	def test_allocations_cannot_be_rewritten(self):
		with self.assertRaises(frappe.ValidationError):
			self.validate(
				self.tracker(
					allocations=[
						frappe._dict(
							reference_doctype="Sales Invoice", reference_name="OTHER", allocated_amount=100
						)
					]
				)
			)

	def test_server_scope_allows_state_change_but_not_capture_fact_change(self):
		doc = self.tracker(status="Deposited", deposit_journal_entry="JE-1", has_downstream_entries=1)
		with _cheque_scope(doc):
			self.validate(doc)
		with self.assertRaises(frappe.ValidationError):
			self.validate(doc)
		financial = self.tracker(amount=999)
		with _cheque_scope(financial), self.assertRaises(frappe.ValidationError):
			self.validate(financial)

	def test_client_flags_do_not_authorize_creation_or_updates(self):
		doc = self.tracker(status="Cleared")
		doc.flags = frappe._dict(from_payment_entry=True, trusted_transition=True)
		with self.assertRaises(frappe.ValidationError):
			self.validate(doc)
		doc.is_new = lambda: True
		with self.assertRaises(frappe.ValidationError):
			MFGCheque.validate_created_from_payment_entry(doc)

	def payment(self, name="PE-1", company="A", link="CHQ-1", new=False):
		data = frappe._dict(custom_mfg_cheque=link)
		return SimpleNamespace(
			name=name, company=company, payment_type="Receive", get=data.get, is_new=lambda: new
		)

	def test_forged_or_cross_company_tracker_is_rejected(self):
		for derived in (
			None,
			frappe._dict(name="CHQ-OTHER", company="A"),
			frappe._dict(name="CHQ-1", company="B"),
		):
			with (
				self.subTest(derived=derived),
				patch.object(frappe.db, "get_value", return_value=derived),
				self.assertRaises(frappe.PermissionError),
			):
				events.validate_tracker_link(self.payment())

	def test_new_payment_cannot_supply_existing_tracker(self):
		with patch.object(frappe.db, "get_value") as query, self.assertRaises(frappe.PermissionError):
			events.validate_tracker_link(self.payment(new=True))
		query.assert_not_called()

	def test_existing_tracker_link_cannot_be_removed(self):
		with (
			patch.object(frappe.db, "get_value", return_value=frappe._dict(name="CHQ-1", company="A")),
			self.assertRaises(frappe.PermissionError),
		):
			events.validate_tracker_link(self.payment(link=None))

	def test_reciprocal_capture_and_clear_links_are_accepted(self):
		for results in (
			[frappe._dict(name="CHQ-1", company="A")],
			[None, frappe._dict(name="CHQ-1", company="A")],
		):
			with self.subTest(results=results), patch.object(frappe.db, "get_value", side_effect=results):
				self.assertEqual(events.validate_tracker_link(self.payment()), "CHQ-1")

	def test_trusted_internal_transfer_requires_matching_company(self):
		doc = self.payment(new=True)
		doc.payment_type = "Internal Transfer"
		with _lifecycle_payment_scope(doc), patch.object(frappe.db, "get_value", return_value="A"):
			self.assertEqual(events.validate_tracker_link(doc), "CHQ-1")
		with (
			_lifecycle_payment_scope(doc),
			patch.object(frappe.db, "get_value", return_value="B"),
			self.assertRaises(frappe.PermissionError),
		):
			events.validate_tracker_link(doc)

	def test_cancel_rejects_foreign_tracker_before_loading_or_saving(self):
		with (
			patch.object(frappe.db, "get_value", return_value=None),
			patch.object(frappe, "get_doc") as load,
			self.assertRaises(frappe.PermissionError),
		):
			events.on_cancel(self.payment())
		load.assert_not_called()

	def test_claim_checks_permission_before_exposing_status(self):
		doc = Mock()
		doc.check_permission.side_effect = frappe.PermissionError
		with (
			patch.object(
				frappe.db,
				"get_value",
				return_value=frappe._dict(name="CHQ-1", status="Cleared", direction="Inbound"),
			),
			patch.object(frappe, "get_doc", return_value=doc),
			self.assertRaises(frappe.PermissionError),
		):
			ops._claim("CHQ-1", "mature")
		doc.check_permission.assert_called_once_with("write")

	def test_quick_entry_denies_inaccessible_company_before_settings_read(self):
		with (
			patch.object(frappe, "has_permission", return_value=True),
			patch.object(frappe, "get_list", return_value=["A"]),
			patch.object(ops, "get_company_settings") as settings,
			self.assertRaises(frappe.PermissionError),
		):
			ops.get_quick_entry("B")
		settings.assert_not_called()

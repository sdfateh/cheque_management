"""The dashboard exposes stable bucket identities alongside translated labels."""

from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase
from frappe.utils import add_days

from cheque_management import cheque_operations as ops


class TestChequeDashboard(UnitTestCase):
	def test_bucket_keys_and_totals_are_independent_of_language(self):
		today = "2026-11-06"
		rows = [
			frappe._dict(
				status="Received",
				cheque_date=add_days(today, days) if days is not None else None,
				base_amount=100,
				amount=100,
			)
			for days in (-1, 0, 8, 31, 91, None)
		]
		expected_keys = [
			"overdue", "due_in_7_days", "due_in_30_days", "due_in_90_days", "later", "undated"
		]
		for language, overdue_label in (("en", "Overdue"), ("ar", "متأخر")):
			with (
				self.subTest(language=language),
				patch.object(frappe.local, "lang", language),
				patch.object(ops, "_list_filters", return_value=({}, None)),
				patch.object(ops, "nowdate", return_value=today),
				patch.object(ops, "_company_currency", return_value="USD"),
				patch.object(frappe, "get_list", return_value=rows),
				patch.object(frappe, "get_precision", return_value=2),
			):
				data = ops.get_cheque_dashboard({"company": "Test Company"})
				self.assertEqual([bucket["key"] for bucket in data["buckets"]], expected_keys)
				self.assertEqual(
					data["buckets"][0],
					{"key": "overdue", "label": overdue_label, "count": 1, "amount": 100},
				)
				self.assertEqual(data["kpis"]["overdue"], {"count": 1, "amount": 100})
				self.assertEqual(data["kpis"]["outstanding"], {"count": 6, "amount": 600})

"""Cheque labels retain accounting meaning and translate per request language."""

import ast
import json
from pathlib import Path
from string import Formatter
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase
from sanawbar.spa import get_translations

from cheque_management import cfo_dashboard
from cheque_management.i18n import _


class TestChequeTranslations(UnitTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.root = Path(__file__).resolve().parents[1]
		cls.own_catalogue = json.loads((cls.root / "translations/ar.json").read_text())
		cls.catalogue = get_translations("ar", ("sanawbar", "cheque_management"))

	def test_catalogue_preserves_placeholders_and_arabic_text(self):
		formatter = Formatter()
		for english, arabic in self.own_catalogue.items():
			with self.subTest(english=english):
				self.assertRegex(arabic, r"[\u0600-\u06ff]")
				self.assertEqual(
					sorted(field for _, field, _, _ in formatter.parse(english) if field is not None),
					sorted(field for _, field, _, _ in formatter.parse(arabic) if field is not None),
				)

	def test_doctype_labels_help_and_display_options_are_covered(self):
		for filename in (self.root / "cheque_management/doctype").rglob("*.json"):
			document = json.loads(filename.read_text())
			for field in document.get("fields", []):
				texts = [field.get("label"), field.get("description")]
				if field.get("fieldtype") == "Select" and field.get("fieldname") != "naming_series":
					texts.extend(field.get("options", "").splitlines())
				for text in texts:
					if text and not text.isnumeric():
						with self.subTest(file=filename.name, text=text):
							self.assertIn(text.strip(), self.catalogue)

	def test_python_literal_messages_and_report_columns_are_covered(self):
		for filename in self.root.rglob("*.py"):
			if "tests" in filename.parts:
				continue
			for node in ast.walk(ast.parse(filename.read_text())):
				if (
					isinstance(node, ast.Call)
					and isinstance(node.func, ast.Name)
					and node.func.id in {"_", "_col", "_currency_column", "_summary"}
					and node.args
					and isinstance(node.args[0], ast.Constant)
					and isinstance(node.args[0].value, str)
				):
					text = node.args[0].value.strip()
					if text:
						with self.subTest(file=filename.name, text=text):
							self.assertIn(text, self.catalogue)

	def test_dynamic_dashboard_labels_and_action_labels_are_covered(self):
		labels = [definition[0] for definition in cfo_dashboard.CARD_DEFINITIONS.values()]
		labels += [
			"Due in 7 days",
			"Due in 30 days",
			"Due in 90 days",
			"Later",
			"Undated",
			"Reconciled",
			"Warning",
			"Exception",
			"Clear cheque",
			"Cheque settlement",
			"Mature",
			"Deposit",
			"Bounce",
			"Return to Customer",
			"Replace",
		]
		for label in labels:
			self.assertIn(label, self.catalogue)

	def test_card_labels_follow_each_request_without_module_reload(self):
		with (
			patch.object(cfo_dashboard, "_check_management_permission"),
			patch.object(cfo_dashboard, "_check_cheque_permission"),
			patch.object(cfo_dashboard, "_cached_metric", return_value=100),
		):
			with patch.object(frappe.local, "lang", "ar"):
				arabic = cfo_dashboard.get_number_card({"metric": "inbound_received"})
			with patch.object(frappe.local, "lang", "en"):
				english = cfo_dashboard.get_number_card({"metric": "inbound_received"})
		self.assertEqual(arabic["label"], self.catalogue["Total Received Cheques"])
		self.assertEqual(english["label"], "Total Received Cheques")
		self.assertEqual(arabic["route_options"], english["route_options"])

	def test_clear_action_does_not_override_generic_clear(self):
		with patch.object(frappe.local, "lang", "ar"):
			self.assertEqual(_("Clear"), "مسح")
			self.assertEqual(_("Clear cheque"), "تسوية الشيك")

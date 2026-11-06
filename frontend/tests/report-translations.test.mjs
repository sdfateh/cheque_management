import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import vm from "node:vm";

const catalogue = JSON.parse(fs.readFileSync(new URL("../../cheque_management/translations/ar.json", import.meta.url), "utf8"));
const source = fs.readFileSync(new URL("../../cheque_management/public/js/cheque_reports.js", import.meta.url), "utf8");
function reporting() {
	const context = {
		frappe: { provide() {}, query_reports: {}, defaults: { get_user_default: () => "Test Company" }, datetime: { add_months: () => "2026-01-01", get_today: () => "2026-11-06" } },
		cheque_management: { reporting: {} },
		__: (value) => catalogue[value] || value,
		window: {},
	};
	vm.createContext(context);
	vm.runInContext(source, context);
	return context;
}

test("native report enums translate while stored status and filter identities stay English", () => {
	const context = reporting();
	const report = context.cheque_management.reporting;
	report.filters("Cheque Register", ["company", "status"]);
	const options = context.frappe.query_reports["Cheque Register"];
	const row = { status: "Cleared", party: "Cleared" };
	const format = (value) => value;
	assert.equal(options.formatter("Cleared", {}, { fieldname: "status" }, row, format), "تمت التسوية");
	assert.equal(options.formatter("Cleared", {}, { fieldname: "party" }, row, format), "Cleared");
	assert.equal(row.status, "Cleared");
	assert.ok(options.filters[1].options.includes("Cleared"));
});

test("reconciliation warning coloring survives translated display values", () => {
	const report = reporting().cheque_management.reporting;
	const result = report.exception_formatter("Exception", {}, { fieldname: "status" }, { status: "Exception" }, (value) => value);
	assert.match(result, /text-danger/);
	assert.match(result, /فرق يستلزم المراجعة/);
	assert.equal(report.translated_formatter("Outbound", {}, { fieldname: "direction" }, {}, (value) => value), "صادر");
});

import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import vm from "node:vm";
import { build } from "esbuild";

const frontend = fileURLToPath(new URL("../", import.meta.url));
const catalogue = JSON.parse(fs.readFileSync(new URL("../../cheque_management/translations/ar.json", import.meta.url), "utf8"));
// Compile and render the real component and shared controls, including their
// translation helper, rather than duplicating the bucket presentation logic.
const bundle = await build({
	stdin: {
		contents: `import React from "react";
			import { renderToStaticMarkup } from "react-dom/server.browser";
			import ChequeStats from "./src/components/cheques/ChequeStats.jsx";
			export function render(data) {
				return renderToStaticMarkup(<ChequeStats data={data} onTile={() => {}} />);
			}`,
		resolveDir: frontend,
		loader: "jsx",
	},
	alias: Object.fromEntries([
		["@sanawbar/core", path.resolve(frontend, "../../sanawbar/frontend/src")],
		...["react", "react-dom", "lucide-react"].map((name) => [name, path.join(frontend, "node_modules", name)]),
	]),
	bundle: true,
	write: false,
	format: "iife",
	globalName: "ChequeStatsTest",
	jsx: "automatic",
	define: { "process.env.NODE_ENV": '"production"' },
});

for (const language of ["en", "ar"]) {
	test(`overdue maturity bucket retains its warning in ${language}`, () => {
		const messages = language === "ar" ? catalogue : {};
		const context = vm.createContext({
			window: { sanawbar_config: { lang: language, translations: messages } },
			TextEncoder,
		});
		vm.runInContext(bundle.outputFiles[0].text, context);
		const overdueLabel = messages.Overdue || "Overdue";
		const dueLabel = messages["Due in 7 days"] || "Due in 7 days";
		const html = context.ChequeStatsTest.render({
			kpis: {},
			currency: "USD",
			precision: 2,
			buckets: [
				{ key: "overdue", label: overdueLabel, count: 1, amount: 100 },
				{ key: "due_in_7_days", label: dueLabel, count: 1, amount: 200 },
			],
		});
		assert.match(html, new RegExp(`class="[^"]*text-danger[^"]*" title="${overdueLabel}"><svg`));
		assert.match(html, /bg-chart-alert[^>]*style="width:50%"/);
		assert.match(html, new RegExp(`class="[^"]*text-content-muted[^"]*" title="${dueLabel}">${dueLabel}</span>`));
		assert.match(html, /bg-chart-bar[^>]*style="width:100%"/);
	});
}

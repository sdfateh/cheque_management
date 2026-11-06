import react from "@vitejs/plugin-react";
import path from "path";
import { publishFrappeEntry } from "../../sanawbar/frontend/frappeBuild.js";
import { defineConfig } from "vite";

const frappeAssetsDir = path.resolve(__dirname, "../cheque_management/public/cheques");
const frappeHtmlEntry = path.resolve(__dirname, "../cheque_management/www/cheques.html");

export default defineConfig({
	plugins: [
		react(),
		publishFrappeEntry({ name: "cheques", assetsDir: frappeAssetsDir, htmlEntry: frappeHtmlEntry }),
	],
	resolve: {
		alias: {
			"@": path.resolve(__dirname, "./src"),
			"@sanawbar/core": path.resolve(__dirname, "../../sanawbar/frontend/src"),
			"@sentry/browser": path.resolve(__dirname, "node_modules/@sentry/browser"),
			"lucide-react": path.resolve(__dirname, "node_modules/lucide-react"),
			"react": path.resolve(__dirname, "node_modules/react"),
			"react-dom": path.resolve(__dirname, "node_modules/react-dom"),
			"react-router-dom": path.resolve(__dirname, "node_modules/react-router-dom"),
		},
	},
	build: {
		outDir: frappeAssetsDir,
		emptyOutDir: true,
		target: "es2015",
	},
	server: {
		fs: { allow: [path.resolve(__dirname, "../../sanawbar")] },
		proxy: {
			"^/(api|assets|files|private)": {
				target: "http://localhost:8000",
				changeOrigin: true,
			},
		},
	},
});

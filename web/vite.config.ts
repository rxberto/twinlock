import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Two builds of the same interface:
// - local (default): served by `twinlock ui` from the Python package, talks to /api/v1;
// - demo (`--mode demo`): static files for GitHub Pages, reads the example bank from ./demo/.
export default defineConfig(({ mode }) => {
  const demo = mode === "demo";
  return {
    plugins: [react()],
    base: demo ? "./" : "/",
    publicDir: demo ? "demo-public" : false,
    define: { __DEMO__: JSON.stringify(demo) },
    build: {
      outDir: demo ? "dist-demo" : "../src/twinlock/ui",
      emptyOutDir: true,
      sourcemap: false,
      modulePreload: { polyfill: false }, // no inline script: the CSP forbids them
      assetsInlineLimit: 0,
    },
    server: {
      host: "127.0.0.1",
      proxy: { "/api": "http://127.0.0.1:8765" },
    },
  };
});

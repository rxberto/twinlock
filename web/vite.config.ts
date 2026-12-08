import { readFileSync } from "node:fs";
import react from "@vitejs/plugin-react";
import { defineConfig, type HtmlTagDescriptor, type Plugin } from "vite";

// The public demo's address, and what a link to it shows when shared (Open Graph and
// X cards): a title, a description and a picture. These tags need absolute URLs.
const SITE = "https://rxberto.github.io/twinlock/";
const IMAGE = "social-preview.png";
const TITLE = "Twinlock: find out what post-quantum cryptography will break";
const DESCRIPTION =
  "A digital twin of your network that tells you which connections will break when you switch to post-quantum cryptography, before you switch. Try the example bank: nothing to install.";
const ALT = "Twinlock: a closed padlock joined to a dashed one. Find out what post-quantum cryptography will break, before it does.";

/** Only in the demo: link-preview tags, and the picture they point at. */
function sharePreview(): Plugin {
  const meta = (attr: "name" | "property", key: string, content: string): HtmlTagDescriptor => ({
    tag: "meta",
    attrs: { [attr]: key, content },
    injectTo: "head",
  });
  return {
    name: "twinlock-share-preview",
    transformIndexHtml: () => [
      meta("name", "description", DESCRIPTION),
      { tag: "link", attrs: { rel: "canonical", href: SITE }, injectTo: "head" },
      meta("name", "theme-color", "#ffd60a"),
      meta("property", "og:type", "website"),
      meta("property", "og:site_name", "Twinlock"),
      meta("property", "og:url", SITE),
      meta("property", "og:title", TITLE),
      meta("property", "og:description", DESCRIPTION),
      meta("property", "og:image", SITE + IMAGE),
      meta("property", "og:image:type", "image/png"),
      meta("property", "og:image:width", "1280"),
      meta("property", "og:image:height", "640"),
      meta("property", "og:image:alt", ALT),
      meta("property", "og:locale", "en_GB"),
      meta("property", "og:locale:alternate", "es_ES"),
      meta("name", "twitter:card", "summary_large_image"),
      meta("name", "twitter:title", TITLE),
      meta("name", "twitter:description", DESCRIPTION),
      meta("name", "twitter:image", SITE + IMAGE),
      meta("name", "twitter:image:alt", ALT),
    ],
    generateBundle() {
      this.emitFile({
        type: "asset",
        fileName: IMAGE,
        source: readFileSync(new URL("../docs/assets/social-preview.png", import.meta.url)),
      });
    },
  };
}

// Two builds of the same interface:
// - local (default): served by `twinlock ui` from the Python package, talks to /api/v1;
// - demo (`--mode demo`): static files for GitHub Pages, reads the example bank from ./demo/.
export default defineConfig(({ mode }) => {
  const demo = mode === "demo";
  return {
    plugins: demo ? [react(), sharePreview()] : [react()],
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

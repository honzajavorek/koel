// Builds a single self-contained HTML file: bundled JS, CSS and the scraped data inlined.
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import * as esbuild from "esbuild";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const dataPath = process.env.KOEL_DATA ?? join(root, "build", "shoes.json");
const outPath = process.env.KOEL_OUT ?? join(root, "dist", "index.html");
const target = ["safari17", "ios17"];

const [template, data, script, style] = await Promise.all([
  readFile(join(root, "frontend", "index.html"), "utf8"),
  readFile(dataPath, "utf8"),
  esbuild.build({ entryPoints: [join(root, "frontend", "app.js")], bundle: true, minify: true, format: "iife", target, write: false }),
  esbuild.build({ entryPoints: [join(root, "frontend", "style.css")], bundle: true, minify: true, target, write: false }),
]);

JSON.parse(data); // fail early on broken data
const inline = (text) => text.trim().replaceAll("</", "<\\/");
const html = template
  .replace("/* STYLE */", () => style.outputFiles[0].text.trim())
  .replace("/* DATA */", () => inline(data).replaceAll("<", "\\u003c"))
  .replace("/* SCRIPT */", () => inline(script.outputFiles[0].text));

await mkdir(dirname(outPath), { recursive: true });
await writeFile(outPath, html);
console.log(`${outPath}: ${(Buffer.byteLength(html) / 1024).toFixed(0)} kB`);

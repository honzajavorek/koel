// Minimal static server for local development: serves dist/ on http://localhost:8000
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const dist = join(dirname(fileURLToPath(import.meta.url)), "..", "dist");
const port = Number(process.env.PORT ?? 8000);

createServer(async (req, res) => {
  try {
    const body = await readFile(join(dist, "index.html"));
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }).end(body);
  } catch {
    res.writeHead(500).end("Run npm run build first");
  }
}).listen(port, () => console.log(`http://localhost:${port}/`));

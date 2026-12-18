import { readdir, rename } from "node:fs/promises";
import { join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";

const output = fileURLToPath(new URL("../out/", import.meta.url));

// Next.js flattens RSC segment paths using forward slashes. Its Windows exporter
// leaves backslash-separated segments in subdirectories, but the browser still
// requests a dotted filename (e.g. /login/__next.login.__PAGE__.txt).
const entries = await readdir(output, { recursive: true, withFileTypes: true });
for (const file of entries) {
  if (!file.isFile() || !file.name.endsWith(".txt")) continue;

  const source = join(file.parentPath ?? file.path, file.name);
  const parts = relative(output, source).split(sep);
  const segmentStart = parts.findIndex((part) => part.startsWith("__next."));
  if (segmentStart === -1 || segmentStart === parts.length - 1) continue;

  const route = join(output, ...parts.slice(0, segmentStart));
  await rename(source, join(route, parts.slice(segmentStart).join(".")));
}

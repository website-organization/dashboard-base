import { readFileSync } from "node:fs";
import { extname, relative } from "node:path";
import { sourceFiles } from "./source-files";

let failed = false;
for (const path of sourceFiles()) {
  if (![".html", ".css", ".ts", ".tsx", ".json", ".svg", ".txt"].includes(extname(path))) continue;
  const lines = readFileSync(path, "utf8").split(/\r?\n/);
  if (lines.at(-1) === "") lines.pop();
  const longest = Math.max(0, ...lines.map((line) => [...line].length));
  if (lines.length > 150 || longest > 150) {
    failed = true;
    console.error(`${relative(process.cwd(), path)}: ${lines.length} Zeilen, längste Zeile ${longest} Zeichen; Grenze jeweils 150.`);
  }
}
process.exitCode = failed ? 1 : 0;

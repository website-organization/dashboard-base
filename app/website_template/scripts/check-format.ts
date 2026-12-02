import { readFile } from "node:fs/promises";
import { extname } from "node:path";
import { check, resolveConfig } from "prettier";
import { sourceFiles } from "./source-files";

let failed = false;
for (const path of sourceFiles()) {
  if (![".html", ".css", ".ts", ".tsx", ".json"].includes(extname(path))) continue;
  const options = await resolveConfig(path, { config: ".prettierrc.json", editorconfig: false });
  if (!(await check(await readFile(path, "utf8"), { ...options, filepath: path }))) {
    failed = true;
    console.error(`${path}: Formatierung stimmt nicht mit den verbindlichen Regeln überein.`);
  }
}
process.exitCode = failed ? 1 : 0;

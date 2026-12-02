import { ESLint } from "eslint";
import { readFile, writeFile } from "node:fs/promises";
import { extname } from "node:path";
import { format, resolveConfig } from "prettier";
import { sourceFiles } from "./source-files";

const files = sourceFiles();
const typed = files.filter((path) => /\.tsx?$/.test(path));
if (typed.length) {
  const eslint = new ESLint({ fix: true, allowInlineConfig: false });
  await ESLint.outputFixes(await eslint.lintFiles(typed));
}
for (const path of files) {
  if (![".html", ".css", ".ts", ".tsx", ".json"].includes(extname(path))) continue;
  const before = await readFile(path, "utf8");
  const options = await resolveConfig(path, { config: ".prettierrc.json", editorconfig: false });
  const after = await format(before, { ...options, filepath: path });
  if (before !== after) await writeFile(path, after, { mode: 0o600 });
}

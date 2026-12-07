import { ESLint } from "eslint";
import { HtmlValidate, type ConfigData } from "html-validate";
import { readFile } from "node:fs/promises";
import { sourceFiles } from "./source-files";
import { phoneLinkPlugin } from "./phone-link-rule";
import "./check-styles";

const files = sourceFiles();
let failed = false;
const typed = files.filter((path) => /\.tsx?$/.test(path));
if (typed.length) {
  const eslint = new ESLint({ allowInlineConfig: false });
  const results = await eslint.lintFiles(typed);
  failed = results.some((result) => result.errorCount > 0 || result.warningCount > 0);
  console.error(await (await eslint.loadFormatter("stylish")).format(results));
}
const configuration = JSON.parse(await readFile(".htmlvalidate.json", "utf8")) as ConfigData;
const html = new HtmlValidate({ ...configuration, plugins: [...(configuration.plugins ?? []), phoneLinkPlugin] });
for (const path of files.filter((name) => name.endsWith(".html"))) {
  const result = await html.validateString(await readFile(path, "utf8"), path);
  if (result.errorCount || result.warningCount) {
    failed = true;
    console.error(JSON.stringify(result.results));
  }
}
if (failed) process.exitCode = 1;

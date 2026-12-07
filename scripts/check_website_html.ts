import { HtmlValidate, type ConfigData } from "html-validate";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { phoneLinkPlugin } from "../app/website_template/scripts/phone-link-rule";

const configuration = JSON.parse(await readFile("app/website_template/.htmlvalidate.json", "utf8")) as ConfigData;
const validator = new HtmlValidate({ ...configuration, plugins: [...(configuration.plugins ?? []), phoneLinkPlugin] });
let failed = false;
for (const name of process.argv.slice(2)) {
  const report = await validator.validateString(await readFile(name, "utf8"), resolve(name));
  if (report.errorCount || report.warningCount) {
    console.error(JSON.stringify(report.results));
    failed = true;
  }
}
process.exitCode = failed ? 1 : 0;

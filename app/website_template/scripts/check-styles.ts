import { readFile } from "node:fs/promises";
import { parse as parseHtml, type DefaultTreeAdapterMap } from "parse5";
import { CssSyntaxError, parse as parseCss } from "postcss";
import { sourceFiles } from "./source-files";

function stylesheet(code: string, path: string, inline = false): void {
  try {
    const root = parseCss(inline ? `assigned-style {${code}}` : code, { from: path });
    if (inline) {
      const rule = root.nodes[0];
      if (root.nodes.length !== 1 || rule.type !== "rule" || rule.selector !== "assigned-style") throw root.error("Ungültiger Inline-Stil");
      if (rule.nodes.some((node) => node.type !== "decl" && node.type !== "comment")) throw rule.error("Ungültiger Inline-Stil");
    }
  } catch (error) {
    if (!(error instanceof CssSyntaxError)) throw error;
    console.error(`${path}:${error.line ?? 0}:${error.column ?? 0}: ${error.reason}`);
    process.exitCode = 1;
  }
}

function inspect(node: DefaultTreeAdapterMap["node"], path: string): void {
  if ("attrs" in node) {
    const inline = node.attrs.find((attribute) => attribute.name === "style");
    if (inline) stylesheet(inline.value, path, true);
    if (node.tagName === "style") stylesheet(node.childNodes.map((child) => ("value" in child ? child.value : "")).join(""), path);
    if ("content" in node) inspect(node.content, path);
  }
  if ("childNodes" in node) for (const child of node.childNodes) inspect(child, path);
}

for (const path of sourceFiles()) {
  if (path.endsWith(".css")) stylesheet(await readFile(path, "utf8"), path);
  else if (path.endsWith(".html")) inspect(parseHtml(await readFile(path, "utf8")), path);
}

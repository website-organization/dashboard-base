import { readdirSync, readFileSync } from "node:fs";
import { relative, resolve } from "node:path";
import ts from "typescript";

function sources(directory: string): string[] {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    if (entry.name === "generated") return [];
    const path = resolve(directory, entry.name);
    return entry.isDirectory() ? sources(path) : path.endsWith(".ts") || path.endsWith(".tsx") ? [path] : [];
  });
}

function definitions(path: string, repository = "dashboard-base", root = process.cwd()): object[] {
  const source = ts.createSourceFile(path, readFileSync(path, "utf8"), ts.ScriptTarget.Latest, true);
  const imports = source.statements.filter(ts.isImportDeclaration).map((entry) => entry.moduleSpecifier.getText(source).slice(1, -1));
  const results: object[] = [];
  function visit(node: ts.Node, parents: string[] = []): void {
    let name: string | undefined;
    if (ts.isFunctionDeclaration(node) || ts.isMethodDeclaration(node)) name = node.name?.getText(source);
    if (ts.isConstructorDeclaration(node)) name = "constructor";
    if (ts.isGetAccessorDeclaration(node)) name = "get:" + node.name.getText(source);
    if (ts.isSetAccessorDeclaration(node)) name = "set:" + node.name.getText(source);
    if ((ts.isArrowFunction(node) || ts.isFunctionExpression(node)) && ts.isVariableDeclaration(node.parent)) name = node.parent.name.getText(source);
    if (
      name &&
      (ts.isFunctionDeclaration(node) ||
        ts.isMethodDeclaration(node) ||
        ts.isArrowFunction(node) ||
        ts.isFunctionExpression(node) ||
        ts.isConstructorDeclaration(node) ||
        ts.isGetAccessorDeclaration(node) ||
        ts.isSetAccessorDeclaration(node))
    ) {
      const calls = new Set<string>();
      let branches = 0;
      function inspect(child: ts.Node): void {
        if (ts.isCallExpression(child)) calls.add(child.expression.getText(source));
        if (ts.isIfStatement(child) || ts.isConditionalExpression(child) || ts.isSwitchStatement(child) || ts.isTryStatement(child)) branches++;
        ts.forEachChild(child, inspect);
      }
      inspect(node);
      const text = node.getText(source);
      results.push({
        repository,
        scope: repository === "bievjucs-websites" ? "website-shared" : path.includes("/browser/") ? "browser-orchestration" : "frontend",
        path: relative(root, path),
        name: [...parents, name].join("."),
        line: source.getLineAndCharacterOfPosition(node.getStart(source)).line + 1,
        parameters: node.parameters.map((parameter) => parameter.name.getText(source)),
        imports,
        calls: [...calls].sort(),
        branch_candidates: branches,
        signals: [
          ...(/document\.|window\.|element[<(]|addEventListener|createElement/.test(text) ? ["dom"] : []),
          ...(/Date\.|new Date|setTimeout|setInterval|crypto\./.test(text) ? ["clock-or-random"] : []),
          ...(/fetch\(|client\.|\.request\(/.test(text) ? ["transport-candidate"] : []),
        ],
        review_status: "PENDING_BEHAVIOR_GROUP_REVIEW",
      });
    }
    const enclosing = ts.isClassDeclaration(node) || ts.isClassExpression(node) ? node.name?.getText(source) : name;
    ts.forEachChild(node, (child) => visit(child, enclosing ? [...parents, enclosing] : parents));
  }
  visit(source);
  return results;
}

const roots = ["frontends/admin", "frontends/shared", "frontends/customer", "frontends/freelancer", "browser"];
const files = roots.flatMap((root) => sources(resolve(root))).sort();
const websiteRoot = resolve("test-sources/websites");
const websiteFiles = sources(resolve(websiteRoot, "scripts")).sort();
process.stdout.write(
  JSON.stringify({
    files: files.length + websiteFiles.length,
    functions: [
      ...files.flatMap((path) => definitions(path)),
      ...websiteFiles.flatMap((path) => definitions(path, "bievjucs-websites", websiteRoot)),
    ],
  }),
);

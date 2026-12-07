import { ESLint } from "eslint";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import ts from "typescript";

const entry = resolve(process.argv[2]);
const application = resolve("src/main.tsx");
const mountingSource = readFileSync(application, "utf8");
if (!/\bcreateRoot\s*\(/.test(mountingSource) || !/\.render\s*\(/.test(mountingSource)) {
  throw new Error(`${application}: Gemeinsamer React-Einstieg mit createRoot(...).render(...) fehlt.`);
}
if (!/<SiteLayout(?:\s|>)/.test(mountingSource)) {
  throw new Error(`${application}: Der gemeinsame SiteLayout-Rahmen muss außerhalb des Seitenladens bestehen bleiben.`);
}
const configuration = ts.readConfigFile("tsconfig.json", (path) => ts.sys.readFile(path));
const parsed = ts.parseJsonConfigFileContent(configuration.config as object, ts.sys, process.cwd());
const declarations = parsed.fileNames.filter((path) => path.endsWith(".d.ts"));
const program = ts.createProgram([application, entry, ...declarations], { ...parsed.options, noEmit: true });
const checker = program.getTypeChecker();
const page = program.getSourceFile(entry);
const symbol = page && checker.getSymbolAtLocation(page);
const component = symbol && checker.getExportsOfModule(symbol).find((value) => value.name === "default");
if (!page || !component) throw new Error(`${entry}: Seitenmodul muss seine React-Komponente als default exportieren.`);
const componentType = checker.getTypeOfSymbolAtLocation(component, page);
if (!componentType.getCallSignatures().length && !componentType.getConstructSignatures().length) {
  throw new Error(`${entry}: Default-Export muss eine React-Seitenkomponente sein.`);
}
const diagnostics = [...parsed.errors, ...ts.getPreEmitDiagnostics(program)];
let failed = diagnostics.length > 0;
for (const diagnostic of diagnostics) {
  const position = diagnostic.file && diagnostic.start !== undefined ? diagnostic.file.getLineAndCharacterOfPosition(diagnostic.start) : null;
  const location = diagnostic.file ? `${diagnostic.file.fileName}:${(position?.line ?? 0) + 1}:${(position?.character ?? 0) + 1}` : entry;
  console.error(`${location}: TS${diagnostic.code}: ${ts.flattenDiagnosticMessageText(diagnostic.messageText, "\n")}`);
}
const sources = program.getSourceFiles().filter((source) => !source.isDeclarationFile && !source.fileName.includes("/node_modules/"));
for (const source of sources) {
  const text = readFileSync(source.fileName, "utf8");
  if (source.fileName.includes("/src/pages/")) {
    const inspect = (node: ts.Node): void => {
      if (ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) {
        const symbol = checker.getSymbolAtLocation(node.tagName);
        const target = symbol && symbol.flags & ts.SymbolFlags.Alias ? checker.getAliasedSymbol(symbol) : symbol;
        if (target?.name === "SiteLayout") {
          throw new Error(`${source.fileName}: Seiten exportieren nur Inhalt; SiteLayout wird ausschließlich im Einstieg eingehängt.`);
        }
      }
      ts.forEachChild(node, inspect);
    };
    inspect(source);
  }
  if (/\{\{(?:text|paragraphs|items):/.test(text)) throw new Error(`${source.fileName}: HTML-Textplatzhalter sind in React nicht erlaubt.`);
  const lines = text.trimEnd().split(/\r?\n/);
  if (lines.length > 150 || lines.some((line) => [...line].length > 150)) throw new Error(`${source.fileName}: Dateigrenzen überschritten.`);
  if (resolve(source.fileName) !== application) {
    for (const statement of source.statements) {
      if (!ts.isImportDeclaration(statement) || !ts.isStringLiteral(statement.moduleSpecifier)) continue;
      if (/^react-dom(?:\/client)?$/.test(statement.moduleSpecifier.text)) {
        throw new Error(`${source.fileName}: Nur src/main.tsx darf die React-Anwendung einhängen.`);
      }
    }
    if (/\bcreateRoot\s*\(|\bhydrateRoot\s*\(/.test(text)) {
      throw new Error(`${source.fileName}: Seiten exportieren Komponenten; React wird ausschließlich in src/main.tsx eingehängt.`);
    }
  }
}
const typed = sources.map((source) => source.fileName).filter((path) => /\.tsx?$/.test(path));
if (typed.length) {
  const eslint = new ESLint({ allowInlineConfig: false });
  const results = await eslint.lintFiles(typed);
  if (results.some((result) => result.errorCount || result.warningCount)) {
    failed = true;
    console.error(await (await eslint.loadFormatter("stylish")).format(results));
  }
}
process.exitCode = failed ? 1 : 0;

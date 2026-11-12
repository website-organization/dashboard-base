import { strict as assert } from "node:assert";
import { mkdirSync, mkdtempSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve } from "node:path";
import { SiteScope } from "../.test-assets/websites/scripts/site-scope";
import { example } from "./frontend";

export async function websiteFileScope(): Promise<void> {
  const repository = mkdtempSync(resolve(tmpdir(), "own-website-scope-"));
  const root = resolve(repository, "all_websites/own-site");
  const foreign = resolve(repository, "all_websites/foreign-site");
  const importer = resolve(root, "index.html");
  try {
    for (const directory of [root, foreign, resolve(root, "assets"), resolve(repository, "shared"), resolve(repository, "node_modules")])
      mkdirSync(directory, { recursive: true });
    writeFileSync(importer, "own page");
    writeFileSync(resolve(root, "assets/image.png"), "own media");
    writeFileSync(resolve(foreign, "index.html"), "foreign page must remain separate");
    const scope = new SiteScope(root);
    for (const path of [
      importer,
      resolve(root, "assets/new/missing.png"),
      resolve(repository, "shared/a.ts"),
      resolve(repository, "node_modules/a"),
    ]) {
      await example(`Zulässige eigene Builddatei ${path.slice(repository.length)}`, () => assert.equal(scope.file(path, importer), undefined));
    }
    for (const path of [resolve(foreign, "index.html"), root + "-sibling/index.html", resolve(repository, "private.txt"), repository + "-other/a"]) {
      await example(`Keine fremde Builddatei ${path.slice(repository.length)}`, () => assert.throws(() => scope.file(path, importer)));
    }
    for (const [value, expected] of [
      ["./assets/image.png?version=1#part", resolve(root, "assets/image.png")],
      ["/assets/image.png", resolve(root, "assets/image.png")],
      ["../../shared/a.ts", resolve(repository, "shared/a.ts")],
      ["assets/new/*.png", resolve(root, "assets/new")],
    ]) {
      await example(`Eigene Ressource eindeutig auflösen ${value}`, () => assert.equal(scope.resource(value, importer), expected));
    }
    for (const value of [
      "",
      "#part",
      "https://example.org/",
      "//example.org/image.png",
      "mailto:own@example.org",
      "tel:123",
      "data:image/png;base64,AA==",
    ]) {
      await example(`Kein lokaler Dateizugriff für ${value}`, () => assert.equal(scope.resource(value, importer), undefined));
    }
    for (const value of [
      "../foreign-site/index.html",
      "../../private.txt",
      "..\\foreign-site\\index.html",
      "/../foreign-site/index.html",
      "%2e%2e/foreign-site/index.html",
      "%252e%252e/foreign-site/index.html",
      "%25252e%25252e/foreign-site/index.html",
      "file:///tmp/foreign",
      "/@fs/tmp/foreign",
      "javascript:alert(1)",
      "%zz",
      "../foreign-site/*.png",
    ]) {
      await example(`Ressource kann eigenen Bereich nicht verlassen ${value}`, () => assert.throws(() => scope.resource(value, importer)));
    }
    for (const value of ["data:image/png;base64,AA==", "data%3Aimage/png;base64,AA==", "data%253Aimage/png;base64,AA=="]) {
      await example(`Explizit verbotene Datenressource ${value}`, () => assert.throws(() => scope.resource(value, importer, false)));
    }
    const linked = resolve(root, "assets/linked");
    symlinkSync(foreign, linked, "dir");
    for (const path of [resolve(linked, "index.html"), resolve(linked, "missing/new.png")]) {
      await example(`Symlink kann auch mit fehlendem Pfadende nicht ausbrechen ${path.slice(linked.length)}`, () =>
        assert.throws(() => scope.file(path, importer)),
      );
    }
    await example("Virtuelles Buildmodul ohne Dateizugriff zulassen", () => assert.equal(scope.resolved("\0own-virtual", importer), undefined));
    await example("Absolut aufgelöste Fremddatei auch mit Query abweisen", () =>
      assert.throws(() => scope.resolved(resolve(foreign, "index.html") + "?raw", importer)),
    );
  } finally {
    rmSync(repository, { recursive: true, force: true });
  }
}

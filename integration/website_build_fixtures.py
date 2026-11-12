import hashlib
import json
from pathlib import Path

from integration.website_node_fixtures import WebsiteNodeCase


class WebsiteBuildCase(WebsiteNodeCase):
    def setUp(self):
        super().setUp()
        declared = json.loads(Path("package.json").read_text())["devDependencies"]
        for name in ["vite", "typescript", "parse5", "postcss", "postcss-value-parser", "tsx"]:
            installed = json.loads(Path("node_modules", name, "package.json").read_text())
            self.assertEqual(installed["version"], declared[name], "Own build toolchain version mismatch: " + name)

    def build_site(self, slug):
        self.site(slug)
        return self.write(
            f"all_websites/{slug}/index.html",
            '<!doctype html><html lang="de"><head><meta charset="utf-8"><title>Own isolated website</title>'
            '<link rel="stylesheet" href="./style.css"></head><body><h1>Own isolated website</h1>'
            '<script type="module" src="./main.ts"></script></body></html>\n',
        )

    def output_hashes(self, slug):
        directory = self.workspace / "dist" / slug
        return {str(path.relative_to(directory)): hashlib.sha256(path.read_bytes()).hexdigest() for path in directory.rglob("*") if path.is_file()}

    def build(self, slug="own-a", commit=None, sequence=None, success=True, environment=None):
        values = dict(environment or {})
        if commit is not None:
            values["SITE_RELEASE_COMMIT"] = commit
        if sequence is not None:
            values["SITE_RELEASE_SEQUENCE"] = str(sequence)
        return self.node_cli("site.ts", "build", slug, success=success, environment=values)

    def receipt(self, slug):
        return json.loads((self.workspace / "dist" / slug / ".website-release.json").read_text())

    def assert_receipt(self, slug, commit, sequence):
        self.assertEqual(
            self.receipt(slug),
            {
                "version": 1,
                "slug": slug,
                "commit": commit,
                "sequence": sequence,
                "source_tree": self.git("rev-parse", commit + ":all_websites/" + slug),
            },
        )
        self.assertIn(f"/_releases/{sequence:012}-{commit}/", (self.workspace / "dist" / slug / "index.html").read_text())

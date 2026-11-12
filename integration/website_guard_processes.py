import gzip

from integration.website_build_fixtures import WebsiteBuildCase


class ActualWebsiteGuardCases(WebsiteBuildCase):
    def test_actual_vite_guard_rejects_foreign_html_css_and_script_resources_without_reading_or_bundling_private_content(self):
        index = self.build_site("own-a")
        self.build_site("own-b")
        original = index.read_text()
        marker = "OwnForeignSentinelNeverBundle"
        self.write("all_websites/own-b/secret.svg", '<svg xmlns="http://www.w3.org/2000/svg"><text>' + marker + "</text></svg>\n")
        self.write("all_websites/own-b/private.ts", 'export const privateValue = "' + marker + '";\n')
        self.write("all_websites/own-b/private.css", 'body::after { content: "' + marker + '"; }\n')
        self.write("all_websites/own-a/nested.css", 'body { background:url("../own-b/secret.svg"); }\n')
        self.commit()
        self.build("own-b")
        foreign = self.output_hashes("own-b")
        cases = [
            ("image", '<img src="../own-b/secret.svg" alt="">', "", ""),
            ("srcset", '<img srcset="./own.svg 1x, ../own-b/secret.svg 2x" alt="">', "", ""),
            ("metadata", '<meta property="og:image" content="../own-b/secret.svg">', "", ""),
            ("template", '<template><img src="../own-b/secret.svg" alt=""></template>', "", ""),
            ("inline-style", "<p style=\"background:url('../own-b/secret.svg')\">Own</p>", "", ""),
            ("stylesheet", "", "", 'body { background: url("../own-b/secret.svg"); }'),
            ("css-import", "", "", '@import "../own-b/private.css";'),
            ("css-import-url", "", "", '@import url("../own-b/private.css");'),
            ("css-nested-import", "", "", '@import url("./nested.css");'),
            ("css-escaped-function", "", "", r'body { background:u\72l("../own-b/secret.svg"); }'),
            ("css-escaped-address", "", "", r'body { background:url("../\6f wn-b/secret.svg"); }'),
            ("css-module-composition", "", "", '.own { composes: foreign from "../own-b/private.css"; }'),
            ("css-module-value", "", "", '@value foreign from "../own-b/private.css";'),
            ("css-image-set", "", "", 'body { background-image: image-set("../own-b/secret.svg" 1x); }'),
            ("module", "", 'import "../own-b/private";', ""),
            ("dynamic-module", "", 'void import("../own-b/private");', ""),
            ("worker", "", 'new Worker(new URL("../own-b/private.ts", import.meta.url));', ""),
            ("glob", "", 'const files = import.meta.glob("../own-b/*.ts"); console.log(files);', ""),
            ("computed-url", "", 'const path = "secret.svg"; console.log(new URL(path, import.meta.url));', ""),
            ("concatenated-url", "", 'console.log(new URL(("../" + "own-b/secret.svg") as string, import.meta.url));', ""),
            ("data-module", "", 'import "data:text/javascript,console.log(1)";', ""),
            ("invalid-escape", '<img src="%GG" alt="">', "", ""),
            ("encoded-escape", '<img src="%252e%252e/own-b/secret.svg" alt="">', "", ""),
        ]
        for name, html, script, css in cases:
            with self.subTest(resource=name):
                index.write_text(original.replace("</body>", html + "</body>"))
                self.write("all_websites/own-a/main.ts", script or 'export const own = "Own";\n')
                self.write("all_websites/own-a/style.css", css or "body { color: black; }\n")
                error = self.build(success=False)
                self.assertIn("Website-Dateiverweis liegt außerhalb des erlaubten Bereichs", error)
                self.assertNotIn(marker, error)
                self.assertEqual(self.output_hashes("own-b"), foreign)
                for path in (self.workspace / "dist/own-a").rglob("*"):
                    if path.is_file():
                        self.assertNotIn(marker.encode(), path.read_bytes())

    def test_actual_vite_build_preserves_shared_and_compressed_media_and_rejects_inline_or_linked_compressed_sources(self):
        index = self.build_site("own-a")
        self.write("shared/value.ts", 'export const ownShared = "Own shared build marker";\n')
        self.write("all_websites/own-a/main.ts", 'import { ownShared } from "../../shared/value"; console.log(ownShared);\n')
        content = b'<svg xmlns="http://www.w3.org/2000/svg" width="4" height="4"><rect width="4" height="4"/></svg>'
        compressed = gzip.compress(content, mtime=0)
        media = self.workspace / "all_websites/own-a/logo.svgz"
        media.write_bytes(compressed)
        original = index.read_text()
        index.write_text(original.replace("</body>", '<img src="./logo.svgz" alt="Own"></body>'))
        self.commit()
        with self.subTest(actual_compressed_asset=True):
            self.build()
            outputs = list((self.workspace / "dist/own-a/assets").glob("*.svgz"))
            self.assertEqual(len(outputs), 1)
            self.assertEqual(outputs[0].read_bytes(), compressed)
            self.assertEqual(gzip.decompress(outputs[0].read_bytes()), content)
            self.assertIn(outputs[0].name, (self.workspace / "dist/own-a/index.html").read_text())
            javascript = b"".join(path.read_bytes() for path in (self.workspace / "dist/own-a/assets").glob("*.js"))
            self.assertIn(b"Own shared build marker", javascript)
        with self.subTest(inline_compressed_asset=True):
            self.write("all_websites/own-a/main.ts", 'import ownLogo from "./logo.svgz?inline"; console.log(ownLogo);\n')
            self.assertIn("Komprimierte SVG-Dateien müssen als eigenständige Medien geladen werden", self.build(success=False))
        with self.subTest(linked_foreign_media=True):
            own = self.root / "own-protected.svgz"
            own.write_bytes(compressed)
            media.unlink()
            media.symlink_to(own)
            self.assertIn("Website-Dateien dürfen keine Symlinks sein", self.build(success=False))
            self.assertEqual(own.read_bytes(), compressed)

import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from app.source_function_files import publish_function_payload, read_owned_function_payload


class SourceFunctionFileCases(TestCase):
    def test_function_payload_is_private_atomic_immutable_and_bound_to_the_exact_serialized_program(self):
        with TemporaryDirectory() as location:
            root = Path(location)
            identifier = "a" * 32
            content = {"path": "index.html", "cases": [{"id": "own-ä"}]}
            digest = publish_function_payload(root, identifier, content)
            path = root / (identifier + ".functions")
            original = path.read_bytes()
            modified = path.stat().st_mtime_ns
            self.assertEqual(path.stat().st_mode & 0o777, 0o640)
            self.assertEqual(read_owned_function_payload(path), original)
            self.assertEqual(hashlib.sha256(original).hexdigest(), digest)
            self.assertEqual(publish_function_payload(root, identifier, content), digest)
            self.assertEqual(path.stat().st_mtime_ns, modified)
            with self.assertRaises(ValueError):
                publish_function_payload(root, identifier, {"cases": []})
            self.assertEqual(path.read_bytes(), original)

    def test_function_payload_rejects_links_special_files_loose_permissions_traversal_and_oversize_without_private_reads(self):
        with TemporaryDirectory() as location:
            root = Path(location)
            target = root / ("a" * 32 + ".functions")
            outside = root / "outside"
            outside.write_bytes(b"own untouched data")
            target.symlink_to(outside)
            with self.assertRaises(ValueError):
                publish_function_payload(root, "a" * 32, {})
            self.assertEqual(outside.read_bytes(), b"own untouched data")
            target.unlink()
            os.mkfifo(target, mode=0o640)
            with self.assertRaises(ValueError):
                read_owned_function_payload(target)
            target.unlink()
            publish_function_payload(root, "a" * 32, {})
            target.chmod(0o644)
            with self.assertRaises(ValueError):
                read_owned_function_payload(target)
            for identifier, content in [("../outside", {}), ("b" * 32, {"oversized": "x" * 1048576}), ("c" * 32, {"invalid": float("nan")})]:
                with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                    publish_function_payload(root, identifier, content)

import threading
import unittest

from app.media_downloads import parallel_media


class MediaDownloadCases(unittest.TestCase):
    def test_parallel_media_bounds_prefetch_and_preserves_plan_order(self):
        started, lock = [], threading.Lock()
        ready, release = threading.Event(), threading.Event()

        def collect(entry):
            with lock:
                started.append(entry)
                if len(started) == 4:
                    ready.set()
            if not release.wait(5):
                raise TimeoutError("Testfreigabe fehlt")
            return entry

        with parallel_media(range(12), collect) as results:
            try:
                self.assertTrue(ready.wait(5))
                self.assertEqual(sorted(started), [0, 1, 2, 3])
            finally:
                release.set()
            self.assertEqual(list(results), list(range(12)))

    def test_parallel_media_caller_failure_stops_prefetch_and_propagates_download_error(self):
        started, lock = [], threading.Lock()

        def collect(entry):
            with lock:
                started.append(entry)
            return entry

        with self.assertRaisesRegex(RuntimeError, "Eigene Freigabe verloren"), parallel_media(range(20), collect) as results:
            self.assertEqual(next(results), 0)
            raise RuntimeError("Eigene Freigabe verloren")
        self.assertLessEqual(len(started), 4)

        def failed(entry):
            raise ValueError("Eigener Download fehlgeschlagen")

        with parallel_media([0, 1], failed) as results, self.assertRaisesRegex(ValueError, "Eigener Download fehlgeschlagen"):
            next(results)

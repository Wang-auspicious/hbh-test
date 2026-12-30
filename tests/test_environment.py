"""Task 1.1.2: AC-03 source and AC-05 imports and UTF-8 boundaries."""

from codecs import BOM_UTF8
from hashlib import sha256
from importlib import import_module
from io import BytesIO
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline import environment as env


DOC = Path("raw_data/黄賓虹年譜黄賓虹年譜1.doc")
MODULES = (
    "win32com.client", "zhconv", "olefile", "fastapi", "uvicorn",
    "playwright", "PIL", "networkx", "scipy",
)


class EnvironmentTests(unittest.TestCase):
    def test_ac03_ac05_real_inputs(self):
        try:
            report = env.probe_environment()
        except env.EnvironmentBlocked as exc:
            print(exc.report, flush=True)
            raise
        self.assertEqual(report.document, DOC)
        self.assertEqual(report.issues, {})
        self.assertEqual(report.dependencies, dict.fromkeys(MODULES, True))
        for name in MODULES:
            self.assertEqual(import_module(name).__name__, name)
            print(f"AC-05 {name}: OK")

        original = DOC.read_bytes()
        self.assertEqual(report.size_bytes, len(original))
        self.assertEqual(report.size_bytes, DOC.stat().st_size)
        import olefile
        with olefile.OleFileIO(BytesIO(original)) as doc:
            self.assertIn(["WordDocument"], doc.listdir())
            pages = doc.get_metadata().num_pages
        print(f"AC-03 {DOC.as_posix()}: {len(original)} bytes, "
              f"delta vs 2.52 MB: {len(original) - 2_520_000:+d} bytes, saved pages={pages}")
        self.assertEqual(pages, 638)

    def test_ac03_missing_doc_blocks_without_touching_source(self):
        before = sha256(DOC.read_bytes()).digest()
        with patch.object(env, "ROOT", DOC.parent):
            with self.assertRaises(env.EnvironmentBlocked) as caught:
                env.probe_environment()
        self.assertIn("FileNotFoundError", caught.exception.report.issues[DOC.as_posix()])
        self.assertIsNone(caught.exception.report.size_bytes)
        self.assertEqual(sha256(DOC.read_bytes()).digest(), before)

    def test_ac05_each_missing_import_blocks_and_reports_all(self):
        for missing in MODULES:
            def load(name):
                if name == missing:
                    raise ModuleNotFoundError(name)
                return import_module(name)

            with self.subTest(missing=missing), patch.object(env, "import_module", load):
                with self.assertRaises(env.EnvironmentBlocked) as caught:
                    env.probe_environment()
                report = caught.exception.report
                self.assertEqual(report.dependencies, {n: n != missing for n in MODULES})
                self.assertEqual(set(report.issues), {missing})
                self.assertEqual(report.size_bytes, DOC.stat().st_size)

    def test_ac05_chinese_roundtrip_and_independent_byte_check(self):
        import olefile
        with olefile.OleFileIO(str(DOC)) as doc:
            body = doc.openstream("WordDocument").read()
        start = body.index("賓虹".encode("utf-16le"))
        sample = body[start:start + 4].decode("utf-16le") + "\r\n黄宾虹年谱，金华到杭州？\n"
        expected = sample.encode("utf-8")
        for prefix in (b"", BOM_UTF8):
            text = env.read_text(BytesIO(prefix + expected))
            self.assertEqual(text, sample)
            output = BytesIO()
            env.write_text(output, text)
            data = output.getvalue()
            self.assert_clean_output(data, sample)
            self.assertEqual(env.read_text(BytesIO(data)), sample)
            with self.assertRaises(AssertionError):
                self.assert_clean_output(BOM_UTF8 + data, sample)
        print(f"AC-05 UTF-8: {len(expected)} bytes; DOC sample offset={start}")

    def assert_clean_output(self, data, sample):
        self.assertFalse(data.startswith(BOM_UTF8))
        self.assertEqual(data.decode("utf-8"), sample)
        self.assertNotIn(b"??", data)
        self.assertNotIn(b"\xef\xbf\xbd", data)

    def test_ac05_corruption_rejected_before_write(self):
        for bad in ("黄??虹", "黄\ufffd虹", "\ufeff年谱"):
            with self.subTest(marker=ascii(bad)):
                with self.assertRaises(ValueError):
                    env.read_text(BytesIO(BOM_UTF8 + bad.encode("utf-8")))
                output = BytesIO(b"unchanged")
                with self.assertRaises(ValueError):
                    env.write_text(output, bad)
                self.assertEqual(output.getvalue(), b"unchanged")
        with self.assertRaises(UnicodeDecodeError):
            env.read_text(BytesIO(b"\xff"))


if __name__ == "__main__":
    unittest.main(verbosity=2)

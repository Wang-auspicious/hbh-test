"""AC-04: exercise the real DOC without opening Word or publishing a stage."""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dataclasses import replace
from hashlib import sha256
import json
import os
import subprocess
from tempfile import TemporaryDirectory
import unittest

from audit.gates import (CHANGE, FRONTEND, _confirmation, _independent,
                         check_spec, gates, local, parallel)
from pipeline.build import activate, build, restore
from pipeline.environment import SOURCE
from pipeline.word_pages import _binary_paragraphs


def hashes(root):
    return {p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


def sample(version):
    rows = []
    for paragraph in _binary_paragraphs():
        r = paragraph.Range
        if "生於浙江金華縣城西" in r.Text or (rows and r.Text.strip()):
            rows.append(dict(start=r.Start, end=r.End, text=r.Text))
        if len(rows) == (1 if version == "A" else 2):
            break
    if not rows:
        raise ValueError("birth paragraph missing")
    data = json.dumps(dict(version=version, rows=rows), ensure_ascii=False)
    index = {word: [r["start"] for r in rows if word in r["text"]]
             for word in ("金華", "乙丑")}
    return {"data/excerpt.json": data, "web/data/excerpt.js": "window.excerpt=" + data + ";",
            "index/terms.json": json.dumps(dict(version=version, terms=index), ensure_ascii=False)}


def config(store, version, files):
    return dict(store=store, version=version,
                provenance={SOURCE.as_posix(): sha256(SOURCE.read_bytes()).hexdigest()},
                required={k: sha256(v.encode()).hexdigest() for k, v in files.items()})


def child(action, store):
    if action == "restore":
        restore(store)
        return
    files = sample("B")

    def interrupted():
        yield next(iter(files.items()))
        os._exit(73)

    build("cp-1.1.3", interrupted(), config(store, "B", files))


class A(unittest.TestCase):
    def gates(self):
        """A.gates"""
        if not local(CHANGE).exists():
            with self.assertRaises(FileNotFoundError):
                gates("C1", [], "A")
            print("C1 blocked: missing", CHANGE.as_posix(), flush=True)
        else:
            check_spec()
        with self.assertRaisesRegex(ValueError, "independent"):
            _independent(dict(author="core-builder", reviewer=" Core-Builder "))
        for record in ({}, dict(digest="A", actor="core-builder", final=True),
                       dict(digest="A", actor="user", final=False), dict(digest="B")):
            with self.assertRaises(ValueError):
                _confirmation(record, "A")
        for flag in ("skipped", "fabricated"):
            with self.assertRaisesRegex(ValueError, "C1"):
                gates("C2", [{"step": "C1", "version": "A", "status": "passed",
                              flag: True}], "A")
        for stage in ("C3", "C4", "C5", "C6", "1.6.1", "1.6.2", *FRONTEND):
            with self.subTest(stage=stage), self.assertRaisesRegex(ValueError, "prerequisites"):
                gates(stage, [], "A")
        for path in ("../escape", SOURCE.resolve()):
            with self.assertRaises(ValueError):
                local(path)
        job = dict(files=["pipeline/build.py"], dependencies=["1.1.2"], compact=False)
        for jobs, done in (([job, job], ["1.1.2"]), ([job], []),
                           ([dict(job, compact=True)], ["1.1.2"])):
            with self.assertRaises(ValueError):
                parallel(jobs, done)
        with self.assertRaisesRegex(ValueError, "unverified"):
            gates("C2", [dict(step="C1", status="passed", version="A")], "A")
        original = sha256(SOURCE.read_bytes()).hexdigest()
        a, b = sample("A"), sample("B")
        with self.assertRaisesRegex(ValueError, "wrong stage store"):
            build("cp-1.1.3", a.items(), config("checkpoints/C5", "A", a))
        self.assertEqual(len(json.loads(b["data/excerpt.json"])["rows"]), 2)
        self.assertTrue(all(a[k] != b[k] for k in a))
        with TemporaryDirectory(dir=".", prefix=".checkpoint-test-") as directory:
            store = Path(directory).name
            pointer = Path(store) / "active.json"
            first = build("cp-1.1.3", a.items(), config(store, "A", a))
            view = activate(first)
            baseline = hashes(first.root)
            self.assertEqual(baseline, {**config(store, "A", a)["required"],
                                        "manifest.json": first.digest})
            self.assertEqual(hashes(view), baseline)
            active = pointer.read_bytes()
            command = [sys.executable, "-B", "tests/test_checkpoint.py"]
            crash = subprocess.run([*command, "interrupt", store], timeout=60)
            self.assertEqual(crash.returncode, 73)
            partial, = set(first.root.parent.iterdir()) - {first.root}
            self.assertEqual(hashes(partial), {"data/excerpt.json":
                             sha256(b["data/excerpt.json"].encode()).hexdigest()})
            self.assertEqual(pointer.read_bytes(), active)
            self.assertEqual(hashes(view), baseline)
            # Corrupt all three projections before a cold start.
            for name in b:
                (view / name).write_text(b[name], encoding="utf-8")
            with self.assertRaises(AssertionError):
                self.assertEqual(hashes(view), baseline)
            subprocess.run([*command, "restore", store], check=True, timeout=60)
            state = json.loads(pointer.read_bytes())
            self.assertEqual(state["active"], json.loads(active)["active"])
            recovered = Path(store) / "projections" / state["projection"]
            self.assertEqual(hashes(recovered), baseline)
            self.assertEqual(hashes(first.root), baseline)
            active = pointer.read_bytes()
            second = build("cp-1.1.3", b.items(), config(store, "B", b))
            manifest = second.root / "manifest.json"
            saved = manifest.read_bytes()
            manifest.write_bytes((first.root / "manifest.json").read_bytes())
            with self.assertRaisesRegex(ValueError, "manifest mismatch"):
                activate(second)
            manifest.write_bytes(saved)
            for name in b:
                file = second.root / name
                file.unlink()
                with self.assertRaisesRegex(ValueError, "file set"):
                    activate(second)
                file.write_bytes(a[name].encode())
                with self.assertRaisesRegex(ValueError, "digest mismatch"):
                    activate(second)
                self.assertEqual(pointer.read_bytes(), active)
                self.assertEqual(hashes(recovered), baseline)
                file.write_bytes(b[name].encode())
            with self.assertRaisesRegex(ValueError, "candidate mismatch"):
                activate(replace(second, version="A"))
            self.assertEqual(hashes(activate(second)), hashes(second.root))
            self.assertEqual(hashes(recovered), baseline)
            self.assertEqual(hashes(restore(first)), baseline)
            self.assertEqual(sha256(SOURCE.read_bytes()).hexdigest(), original)
            print("A.gates", SOURCE.as_posix(), SOURCE.stat().st_size, "bytes",
                  "offset", json.loads(a["data/excerpt.json"])["rows"][0]["start"],
                  "exit", crash.returncode, "restored", baseline, flush=True)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite([A("gates")])


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] in ("interrupt", "restore"):
        child(*sys.argv[1:])
    else:
        unittest.main(verbosity=2)


class TestCheckpoint(unittest.TestCase):
    def test_gates(self):
        """A.gates"""
        from unittest.mock import patch

        for target in ("1.6.1", "1.6.2", "C4"):
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, "prerequisites"):
                gates(target, [{"step": "C1"}, {"step": "C2"}], "A")
        data_steps = ["C1", "C2", "1.4.9", "layer1", "layer2",
                      *(f"1.7.{n}" for n in range(1, 8)), "architecture", "1.5.5", "C3"]
        sent = [{"step": step} for step in data_steps + ["discussion", "open", "main-chat"]]
        for n in range(8, 23):
            with self.subTest(task=n), self.assertRaisesRegex(ValueError, "prerequisites"):
                gates(f"1.7.{n}", sent, "A")

        a, b = sample("A"), sample("B")
        with TemporaryDirectory(dir=".", prefix=".checkpoint-test-") as directory:
            store = Path(directory).name
            pointer = Path(store) / "active.json"
            first = build("cp-1.1.3", a.items(), config(store, "A", a))
            view = activate(first)
            before = pointer.read_bytes()
            expected = {**config(store, "A", a)["required"], "manifest.json": first.digest}
            self.assertDictEqual(hashes(view), expected)

            with self.assertRaisesRegex(ValueError, "incomplete candidate"):
                build("cp-1.1.3", list(b.items())[:-1], config(store, "B", b))
            with self.assertRaisesRegex(ValueError, "wrong version"):
                build("cp-1.1.3", {**b, "index/terms.json": a["index/terms.json"]}.items(),
                      config(store, "B", b))
            second = build("cp-1.1.3", b.items(), config(store, "B", b))
            with patch("pipeline.build.os.replace", side_effect=OSError("publish interrupted")):
                with self.assertRaisesRegex(OSError, "publish interrupted"):
                    activate(second)
            self.assertEqual(pointer.read_bytes(), before)
            self.assertDictEqual(hashes(view), expected)

            def check_projection(root):
                self.assertEqual(set(hashes(root)), set(expected))
                for name, digest in expected.items():
                    self.assertEqual(sha256((root / name).read_bytes()).hexdigest(), digest, name)

            (view / "index/terms.json").write_bytes(b["index/terms.json"].encode())
            with self.assertRaisesRegex(AssertionError, "index/terms.json"):
                check_projection(view)
            recovered = restore(store)
            check_projection(recovered)
            check_projection(first.root)
            self.assertEqual(json.loads(pointer.read_bytes())["active"]["candidate"], first.candidate)

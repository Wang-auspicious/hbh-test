"""Task 1.6.3: AC-04 prototype confirmation gate and negative injections."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from audit import independent
from pipeline import prototype_gate
from pipeline.prototype_gate import (
    C3_FLAGS,
    FRONTEND,
    PROTOTYPE,
    REQUIRED_BATCH,
    batch_digest,
    canonical_json,
    manifest_digest,
    require_confirmation,
)


def write_batch(root, version="batch-v1", prototype_html=None):
    root = Path(root)
    for relative in REQUIRED_BATCH:
        text = f"same-batch {version} {relative}\n"
        if relative == "data/overview.json":
            text = json.dumps({"meta": {"version": version}},
                              ensure_ascii=False)
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    scripts = "".join(
        f'<script src="../web/data/{Path(relative).name}"></script>'
        for _, relative in independent.JS_OUTPUTS.values()
    )
    html = prototype_html or (
        "<!DOCTYPE html><html><body><main>交互原型</main>"
        f"{scripts}</body></html>"
    )
    prototype = root / PROTOTYPE
    prototype.parent.mkdir(parents=True, exist_ok=True)
    prototype.write_bytes(html.encode("utf-8"))
    outputs = {
        relative: sha256((root / relative).read_bytes()).hexdigest()
        for relative in REQUIRED_BATCH
    }
    manifest = {
        "candidate": "a" * 32,
        "stage": "C3",
        "version": version,
        "outputs": outputs,
        "counts": {"files": len(outputs)},
        "issues": [],
        "provenance": {"batch": version},
        "review": {
            "author": "core-builder",
            "reviewer": "qa-visual-verifier",
            "passed": True,
            **dict.fromkeys(C3_FLAGS, True),
        },
    }
    manifest_path = root / "manifest.json"
    manifest_path.write_text(canonical_json(manifest), encoding="utf-8")
    return manifest


def confirmation_for(root, manifest, prototype_path=PROTOTYPE.as_posix()):
    root = Path(root)
    digest = sha256((root / prototype_path).read_bytes()).hexdigest()
    return {
        "schema": "prototype-confirmation-v1",
        "actor": "user",
        "final": True,
        "path": prototype_path,
        "version": digest,
        "digest": digest,
        "c3": {
            "stage": "C3",
            "version": manifest["version"],
            "manifest_digest": manifest_digest(manifest),
            "batch_digest": batch_digest(manifest["outputs"]),
        },
        "feedback": [
            {"id": "FB-1", "status": "resolved", "note": "按反馈修订后定稿"}
        ],
    }


def tree_bytes(root):
    root = Path(root)
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


class PrototypeGateTests(unittest.TestCase):
    def test_ac04_releases_exactly_fifteen_same_version_cards(self):
        expected = tuple(f"1.7.{number}" for number in range(8, 23))
        self.assertEqual(FRONTEND, expected)
        self.assertEqual(len(FRONTEND), 15)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = write_batch(root)
            confirmation = confirmation_for(root, manifest)
            for card in FRONTEND:
                with self.subTest(card=card):
                    self.assertTrue(require_confirmation(
                        card,
                        confirmation,
                        root=root,
                        checkpoint_root=root,
                        checkpoint_manifest=manifest,
                    ))
            for other in ("1.6.3", "1.7.7", "1.7.23", "1.8.1"):
                with self.subTest(other=other):
                    with self.assertRaisesRegex(ValueError, "frontend card"):
                        require_confirmation(
                            other,
                            confirmation,
                            root=root,
                            checkpoint_root=root,
                            checkpoint_manifest=manifest,
                        )

    def test_injected_silence_and_non_user_records_are_blocked(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = write_batch(root)
            valid = confirmation_for(root, manifest)
            silent = deepcopy(valid)
            silent.pop("actor")
            silent.pop("final")
            cases = {
                "empty": {},
                "missing_actor": {k: v for k, v in valid.items()
                                  if k != "actor"},
                "missing_final": {k: v for k, v in valid.items()
                                  if k != "final"},
                "assistant": deepcopy(valid) | {"actor": "assistant"},
                "not_final": deepcopy(valid) | {"final": False},
                "truthy_not_bool": deepcopy(valid) | {"final": 1},
                "silent": silent,
            }
            for name, record in cases.items():
                with self.subTest(case=name):
                    with self.assertRaisesRegex(
                            ValueError, "explicit user confirmation required"):
                        require_confirmation(
                            "1.7.8",
                            record,
                            root=root,
                            checkpoint_root=root,
                            checkpoint_manifest=manifest,
                        )

    def test_injected_old_prototype_version_and_mutated_output_blocked(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = write_batch(root)
            valid = confirmation_for(root, manifest)
            old_digest = sha256(b"previous prototype").hexdigest()
            old_version = deepcopy(valid) | {
                "version": old_digest,
                "digest": old_digest,
            }
            with self.assertRaisesRegex(ValueError, "prototype mismatch"):
                require_confirmation(
                    "1.7.9",
                    old_version,
                    root=root,
                    checkpoint_root=root,
                    checkpoint_manifest=manifest,
                )
            prototype = root / PROTOTYPE
            prototype.write_bytes(
                prototype.read_bytes() + b"\n<!-- revised after confirmation -->\n"
            )
            with self.assertRaisesRegex(ValueError, "prototype mismatch"):
                require_confirmation(
                    "1.7.9",
                    valid,
                    root=root,
                    checkpoint_root=root,
                    checkpoint_manifest=manifest,
                )

    def test_injected_undecided_feedback_blocks_release(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = write_batch(root)
            valid = confirmation_for(root, manifest)
            with self.assertRaisesRegex(ValueError, "unresolved feedback"):
                require_confirmation(
                    "1.7.10",
                    deepcopy(valid) | {
                        "feedback": [
                            {"id": "FB-2", "status": "undecided"}
                        ]
                    },
                    root=root,
                    checkpoint_root=root,
                    checkpoint_manifest=manifest,
                )
            for feedback in (
                [{"id": "FB-3", "status": "pending"}],
                [{"id": "FB-4"}],
                [{"id": "FB-5", "status": "resolved"},
                 {"id": "FB-6", "status": "open"}],
            ):
                with self.subTest(feedback=feedback):
                    with self.assertRaisesRegex(
                            ValueError, "unresolved feedback"):
                        require_confirmation(
                            "1.7.10",
                            deepcopy(valid) | {"feedback": feedback},
                            root=root,
                            checkpoint_root=root,
                            checkpoint_manifest=manifest,
                        )
            with self.assertRaisesRegex(ValueError, "unresolved feedback"):
                require_confirmation(
                    "1.7.10",
                    deepcopy(valid) | {"pending_feedback": ["待用户确认"]},
                    root=root,
                    checkpoint_root=root,
                    checkpoint_manifest=manifest,
                )

    def test_c3_checkpoint_invariants_and_mutated_output_digest(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = write_batch(root)
            valid = confirmation_for(root, manifest)
            bad_outputs = deepcopy(manifest)
            bad_outputs["outputs"]["data/overview.json"] = "0" * 64
            with self.assertRaisesRegex(
                    ValueError, "digest mismatch: data/overview.json"):
                require_confirmation(
                    "1.7.11",
                    valid,
                    root=root,
                    checkpoint_root=root,
                    checkpoint_manifest=bad_outputs,
                )
            missing_output = deepcopy(manifest)
            missing_output["outputs"].pop("indexes/retrieval.json")
            with self.assertRaisesRegex(ValueError, "C3 batch incomplete"):
                require_confirmation(
                    "1.7.11",
                    valid,
                    root=root,
                    checkpoint_root=root,
                    checkpoint_manifest=missing_output,
                )
            wrong_stage = deepcopy(manifest) | {"stage": "C2"}
            with self.assertRaisesRegex(ValueError, "C3 checkpoint required"):
                require_confirmation(
                    "1.7.11",
                    valid,
                    root=root,
                    checkpoint_root=root,
                    checkpoint_manifest=wrong_stage,
                )
            same_author = deepcopy(manifest)
            same_author["review"]["reviewer"] = " Core-Builder "
            with self.assertRaisesRegex(ValueError, "independent reviewer"):
                require_confirmation(
                    "1.7.11",
                    valid,
                    root=root,
                    checkpoint_root=root,
                    checkpoint_manifest=same_author,
                )
            not_passed = deepcopy(manifest)
            not_passed["review"]["passed"] = False
            with self.assertRaisesRegex(ValueError, "C3 verification not passed"):
                require_confirmation(
                    "1.7.11",
                    valid,
                    root=root,
                    checkpoint_root=root,
                    checkpoint_manifest=not_passed,
                )
            missing_flag = deepcopy(manifest)
            missing_flag["review"].pop("archive_verified")
            with self.assertRaisesRegex(ValueError, "C3 flag missing"):
                require_confirmation(
                    "1.7.11",
                    valid,
                    root=root,
                    checkpoint_root=root,
                    checkpoint_manifest=missing_flag,
                )

            bind_cases = (
                ("manifest_digest", "C3 manifest mismatch"),
                ("batch_digest", "C3 batch mismatch"),
                ("version", "C3 version mismatch"),
            )
            for key, message in bind_cases:
                bad = deepcopy(valid)
                bad["c3"][key] = "f" * 64 if key != "version" else "other"
                with self.subTest(binding=key):
                    with self.assertRaisesRegex(ValueError, message):
                        require_confirmation(
                            "1.7.11",
                            bad,
                            root=root,
                            checkpoint_root=root,
                            checkpoint_manifest=manifest,
                        )

    def test_checkpoint_file_and_workspace_must_stay_same_batch(self):
        with TemporaryDirectory() as checkpoint_dir, \
                TemporaryDirectory() as workspace_dir:
            checkpoint = Path(checkpoint_dir)
            workspace = Path(workspace_dir)
            manifest = write_batch(checkpoint)
            write_batch(workspace)
            confirmation = confirmation_for(checkpoint, manifest)
            self.assertTrue(require_confirmation(
                "1.7.12",
                confirmation,
                root=workspace,
                checkpoint_root=checkpoint,
            ))
            changed = workspace / "data/river.json"
            changed.write_text("不同批次\n", encoding="utf-8")
            with self.assertRaisesRegex(
                    ValueError, "same-batch mismatch: data/river.json"):
                require_confirmation(
                    "1.7.12",
                    confirmation,
                    root=workspace,
                    checkpoint_root=checkpoint,
                )
            tampered = checkpoint / "web/data/life_journey.js"
            tampered.write_text("篡改输出\n", encoding="utf-8")
            with self.assertRaisesRegex(
                    ValueError, "digest mismatch: web/data/life_journey.js"):
                require_confirmation(
                    "1.7.12",
                    confirmation,
                    root=workspace,
                    checkpoint_root=checkpoint,
                )

    def test_real_prototype_and_same_batch_data(self):
        outputs = independent.batch_file_digests(ROOT)
        overview = json.loads(
            (ROOT / "data/overview.json").read_text(encoding="utf-8")
        )
        version = overview["meta"]["version"]
        manifest = {
            "candidate": "b" * 32,
            "stage": "C3",
            "version": version,
            "outputs": outputs,
            "counts": {"files": len(outputs)},
            "issues": [],
            "provenance": {"batch": version},
            "review": {
                "author": "core-builder",
                "reviewer": "qa-visual-verifier",
                "passed": True,
                **dict.fromkeys(C3_FLAGS, True),
            },
        }
        confirmation = confirmation_for(ROOT, manifest)
        self.assertTrue(require_confirmation(
            "1.7.8",
            confirmation,
            root=ROOT,
            checkpoint_root=ROOT,
            checkpoint_manifest=manifest,
        ))
        print(
            "AC-04 confirmed prototype",
            confirmation["version"],
            "with C3 batch",
            version,
            "cards",
            len(FRONTEND),
            flush=True,
        )

    def test_gate_is_read_only_and_never_forges_confirmation(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = write_batch(root)
            before = tree_bytes(root)
            valid = confirmation_for(root, manifest)
            snapshot = deepcopy(valid)
            self.assertTrue(require_confirmation(
                "1.7.22",
                valid,
                root=root,
                checkpoint_root=root,
                checkpoint_manifest=manifest,
            ))
            self.assertEqual(valid, snapshot)
            self.assertEqual(tree_bytes(root), before)
            self.assertFalse((root / "confirmation.json").exists())
            silent = {}
            with self.assertRaisesRegex(
                    ValueError, "explicit user confirmation required"):
                require_confirmation(
                    "1.7.22",
                    silent,
                    root=root,
                    checkpoint_root=root,
                    checkpoint_manifest=manifest,
                )
            self.assertEqual(silent, {})
            self.assertEqual(tree_bytes(root), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)

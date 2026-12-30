"""Execute browser assistant acceptance checks with real services and Chromium."""
import sys
sys.dont_write_bytecode = True

import copy
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import browser_assistant


class _RecordingCase:
    """Forward unittest assertions while counting the real browser assertions."""

    def __init__(self, case):
        self._case = case
        self.assertions = 0

    def __getattr__(self, name):
        attribute = getattr(self._case, name)
        if not name.startswith("assert"):
            return attribute

        def recorded(*args, **kwargs):
            self.assertions += 1
            return attribute(*args, **kwargs)

        return recorded


def _validate_offline_answer(answer, expected_version):
    """Independent invariant validator for the frozen offline answer contract."""
    if not isinstance(answer, dict):
        raise AssertionError("answer must be a JSON object")
    if answer.get("mode") != "evidence":
        raise AssertionError("answer mode must be pure retrieval evidence")
    if answer.get("index_version") != expected_version:
        raise AssertionError("answer index_version must match health version")
    text = answer.get("answer")
    if not isinstance(text, str):
        raise AssertionError("answer text must be present")
    if "[[人物:傅雷]]" not in text:
        raise AssertionError("answer must cite [[人物:傅雷]]")
    if not re.search(r"\[\[地名:[^\]]+\]\]", text):
        raise AssertionError("answer must cite an evidenced place badge")
    claims = answer.get("claims")
    if not isinstance(claims, list) or not claims:
        raise AssertionError("answer must carry evidence claims")
    saw_fact = False
    for claim in claims:
        if not isinstance(claim, dict):
            raise AssertionError("claim must be an object")
        claim_type = claim.get("type")
        if claim_type == "fact":
            saw_fact = True
            year = claim.get("year")
            age = claim.get("age_sui")
            pages = claim.get("pages")
            if not isinstance(year, int) or not 1865 <= year <= 1955:
                raise AssertionError("fact year must be within 1865..1955")
            if not isinstance(age, int) or age < 1:
                raise AssertionError("fact must carry a positive age_sui")
            if not isinstance(pages, list) or not pages or not all(
                isinstance(page, int) and page > 0 for page in pages
            ):
                raise AssertionError("fact must carry positive chronicle pages")
        elif claim_type == "review":
            claim_text = claim.get("text")
            if not isinstance(claim_text, str) or not claim_text.startswith("画史一般认为"):
                raise AssertionError("review claim must be marked 画史一般认为")
        else:
            raise AssertionError("unknown claim type")
    if not saw_fact:
        raise AssertionError("answer must include at least one fact claim")
    mentions = answer.get("mentions")
    if not isinstance(mentions, list):
        raise AssertionError("answer must include mentions")
    if not any(
        isinstance(item, dict)
        and item.get("type") == "人物"
        and item.get("display_name") == "傅雷"
        for item in mentions
    ):
        raise AssertionError("answer mentions must include 傅雷")
    if not any(
        isinstance(item, dict) and item.get("type") == "地名"
        for item in mentions
    ):
        raise AssertionError("answer mentions must include an evidenced place")


class BrowserAssistantTest(unittest.TestCase):
    maxDiff = None

    def test_offline(self):
        recorder = _RecordingCase(self)
        browser_assistant.W.offline(recorder)
        self.assertGreaterEqual(
            recorder.assertions,
            80,
            "W.offline must execute real rejection and evidence assertions",
        )

    def test_assistant(self):
        recorder = _RecordingCase(self)
        browser_assistant.W.assistant(recorder)
        self.assertGreaterEqual(
            recorder.assertions,
            200,
            "W.assistant must execute real drag, badge, resume and degradation assertions",
        )

    def test_offline_validator_rejects_mutated_invariants(self):
        valid = {
            "mode": "evidence",
            "index_version": "test-version",
            "answer": "傅雷 [[人物:傅雷]] 上海 [[地名:上海]]",
            "claims": [
                {
                    "type": "fact",
                    "year": 1948,
                    "age_sui": 85,
                    "pages": [612],
                },
                {
                    "type": "review",
                    "text": "画史一般认为黄宾虹晚年笔墨浑厚。",
                },
            ],
            "mentions": [
                {"type": "人物", "display_name": "傅雷", "id": "傅雷"},
                {"type": "地名", "display_name": "上海", "id": "上海"},
            ],
        }
        _validate_offline_answer(valid, "test-version")

        mutations = []

        generated = copy.deepcopy(valid)
        generated["mode"] = "generated"
        mutations.append(("mode", generated, "mode must be pure retrieval evidence"))

        wrong_version = copy.deepcopy(valid)
        wrong_version["index_version"] = "older-version"
        mutations.append(
            ("index_version", wrong_version, "index_version must match health version")
        )

        missing_person = copy.deepcopy(valid)
        missing_person["answer"] = "傅雷 上海 [[地名:上海]]"
        mutations.append(("person", missing_person, "must cite [[人物:傅雷]]"))

        missing_place = copy.deepcopy(valid)
        missing_place["answer"] = "傅雷 [[人物:傅雷]]"
        mutations.append(("place", missing_place, "must cite an evidenced place"))

        bad_year = copy.deepcopy(valid)
        bad_year["claims"][0]["year"] = 1956
        mutations.append(("year", bad_year, "year must be within 1865..1955"))

        bad_age = copy.deepcopy(valid)
        bad_age["claims"][0]["age_sui"] = 0
        mutations.append(("age", bad_age, "positive age_sui"))

        bad_page = copy.deepcopy(valid)
        bad_page["claims"][0]["pages"] = [0]
        mutations.append(("page", bad_page, "positive chronicle pages"))

        unmarked_review = copy.deepcopy(valid)
        unmarked_review["claims"][1]["text"] = "黄宾虹晚年笔墨浑厚。"
        mutations.append(
            ("review", unmarked_review, "must be marked 画史一般认为")
        )

        missing_mention = copy.deepcopy(valid)
        missing_mention["mentions"] = missing_mention["mentions"][:1]
        mutations.append(("mention", missing_mention, "must include an evidenced place"))

        for name, candidate, expected_message in mutations:
            with self.subTest(mutation=name):
                with self.assertRaises(AssertionError) as caught:
                    _validate_offline_answer(candidate, "test-version")
                error = caught.exception
                self.assertTrue(
                    isinstance(error, AssertionError),
                    "validator must reject with AssertionError",
                )
                self.assertIn(expected_message, str(error))


if __name__ == "__main__":
    unittest.main(verbosity=2)

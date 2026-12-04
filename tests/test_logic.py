import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "app", "curriculum_explorer"))
sys.path.insert(0, HERE)

import ce_logic as L  # noqa: E402
import sample_data as S  # noqa: E402


def ask_all(detail, answers):
    """Answer KS4 questions in turn; returns (questions asked, final choice)."""
    choice, asked = {}, []
    while True:
        q = L.next_question(detail, choice)
        if q is None:
            return asked, choice
        factor, _, opts = q
        asked.append(factor)
        slug = answers[factor]
        assert slug in [s for s, _ in opts], (factor, opts)
        choice = dict(choice)
        choice[factor] = slug
        choice[factor + "_title"] = dict(opts)[slug]


class Env(unittest.TestCase):
    def test_parse(self):
        v = L.parse_env("# c\nexport OAK_API_KEY='abc'\nX = 1\n\nbad line\n")
        self.assertEqual(v, {"OAK_API_KEY": "abc", "X": "1"})


class KeyStagesAndYears(unittest.TestCase):
    def test_key_stages(self):
        ks = L.key_stages(S.DETAILS["maths"])
        self.assertEqual([k[0] for k in ks], ["ks1", "ks2", "ks3", "ks4"])
        self.assertEqual(ks[1][2], [3, 4, 5, 6])
        self.assertEqual(ks[3][2], [10, 11])

    def test_ks3_prefers_sequence_without_option(self):
        self.assertEqual(L.sequence_below_ks4(S.DETAILS["maths"], "ks3"), "maths-secondary")
        self.assertEqual(L.sequence_below_ks4(S.DETAILS["science"], "ks3"), "science-secondary-aqa")
        self.assertEqual(L.sequence_below_ks4(S.DETAILS["science"], "ks2"), "science-primary")

    def test_suffix(self):
        self.assertEqual(L.seq_suffix("computing", "computing-secondary-core"), "core")
        self.assertEqual(L.seq_suffix("maths", "maths-secondary"), "")
        self.assertEqual(L.seq_suffix("physical-education", "physical-education-secondary-aqa"), "aqa")


class KS4Choices(unittest.TestCase):
    def test_maths_tier_only(self):
        asked, choice = ask_all(S.DETAILS["maths"], {"tier": "higher"})
        self.assertEqual(asked, ["tier"])
        self.assertEqual(L.ks4_sequence(S.DETAILS["maths"], choice), "maths-secondary")
        self.assertEqual(L.choice_text(choice), "Higher")

    def test_science(self):
        asked, choice = ask_all(S.DETAILS["science"], {"examBoard": "ocr", "childSubject": "physics",
                                                        "tier": "foundation"})
        self.assertEqual(asked, ["examBoard", "childSubject", "tier"])
        self.assertEqual(L.ks4_sequence(S.DETAILS["science"], choice), "science-secondary-ocr")
        self.assertEqual(L.choice_text(choice), "OCR, Physics, Foundation")

    def test_computing_core_skips_board(self):
        asked, choice = ask_all(S.DETAILS["computing"], {"pathway": "core"})
        self.assertEqual(asked, ["pathway"])
        self.assertEqual(L.ks4_sequence(S.DETAILS["computing"], choice), "computing-secondary-core")

    def test_computing_gcse(self):
        asked, choice = ask_all(S.DETAILS["computing"], {"pathway": "gcse", "examBoard": "aqa"})
        self.assertEqual(asked, ["pathway", "examBoard"])
        self.assertEqual(L.ks4_sequence(S.DETAILS["computing"], choice), "computing-secondary-aqa")

    def test_single_board_answered_automatically(self):
        d = {"subjectSlug": "english", "sequenceSlugs": [
            {"sequenceSlug": "english-secondary-aqa", "years": [7, 8, 9, 10, 11],
             "keyStages": S.KS34}],
            "ks4ProgrammeFactors": {"examBoard": [{"title": "AQA", "slug": "aqa"}]}}
        asked, choice = ask_all(d, {})
        self.assertEqual(asked, [])
        self.assertEqual(choice["examBoard"], "aqa")

    def test_no_factors(self):
        self.assertIsNone(L.next_question({"subjectSlug": "art", "sequenceSlugs": []}, {}))

    def test_param_sets(self):
        choice = {"examBoard": "ocr", "pathway": "gcse", "tier": "higher"}
        sets = L.unit_param_sets("ks4", choice)
        self.assertEqual(sets[0], [("examBoard", "ocr"), ("pathway", "gcse"), ("tier", "higher")])
        self.assertEqual(sets[1], [("examBoard", "ocr"), ("tier", "higher")])
        self.assertEqual(sets[-1], [])
        self.assertEqual(L.unit_param_sets("ks3", choice), [[]])
        self.assertEqual(L.path_unit_summary("surds", sets[1]),
                         "/api/v1/units/surds/summary?examBoard=ocr&tier=higher")


class Units(unittest.TestCase):
    def test_tiers(self):
        units, notes = L.units_for_year(S.SEQUENCE_UNITS[("maths-secondary", "10")], 10, {"tier": "higher"})
        self.assertEqual([u["slug"] for u in units], ["surds", "circle-theorems"])
        self.assertEqual(notes, [])

    def test_exam_subject_and_tier(self):
        data = S.SEQUENCE_UNITS[("science-secondary-aqa", "11")]
        units, notes = L.units_for_year(data, 11, {"childSubject": "combined-science", "tier": "higher"})
        self.assertEqual([u["slug"] for u in units], ["nuclear-physics"])
        self.assertEqual(units[0]["categories"], ["Physics"])

    def test_missing_exam_subject_falls_back_with_note(self):
        data = S.SEQUENCE_UNITS[("science-secondary-aqa", "11")]
        units, notes = L.units_for_year(data, 11, {"childSubject": "physics", "childSubject_title": "Physics",
                                                   "tier": "foundation"})
        self.assertEqual([u["slug"] for u in units], ["electrolysis"])
        self.assertIn("Physics isn't available", notes[0])

    def test_unit_options(self):
        units, _ = L.units_for_year(S.SEQUENCE_UNITS[("computing-secondary-ocr", "10")], 10, {})
        self.assertIsNone(units[0]["slug"])
        self.assertEqual(units[0]["options"][1], ("algorithms-2", "Algorithms in pseudocode"))
        page = L.units_page({"subject_title": "Computing", "year": 10, "choice": {}}, units, [])
        self.assertEqual(page["items"][0]["act"], (L.A_UNIT, 0))
        self.assertEqual(page["items"][0]["sub"], "2 options")

    def test_wrong_year(self):
        self.assertEqual(L.units_for_year(S.SEQUENCE_UNITS[("maths-primary", "3")], 4, {}), ([], []))


class Pages(unittest.TestCase):
    ctx = {"subject_title": "Maths", "year": 10, "ks": "ks4", "choice": {"tier": "higher", "tier_title": "Higher"}}

    def test_lesson_order_and_state(self):
        lessons = L.lesson_list(S._unit_summary("surds", {}))
        self.assertEqual([t for _, t, _ in lessons][:3], ["surds lesson 1", "surds lesson 2", "surds lesson 3"])
        self.assertFalse(lessons[3][2])

    def test_unit_page(self):
        summary = S._unit_summary("surds", {"tier": "higher"})
        listing = L.compact_unit(S._unit("Surds", "surds", cats=("Number",)))
        lessons = L.lesson_list(summary)
        p = L.unit_page(self.ctx, summary, listing, lessons)
        labels = [t for s, t in p["blocks"] if s == "label"]
        self.assertEqual(labels, ["Unit description", "Why this, why now", "Prior knowledge requirements",
                                  "National curriculum content", "Threads", "Categories", "Programme",
                                  "Lessons (4, 1 not yet available)"])
        self.assertIn(("p", "Tier: Higher"), p["blocks"])
        self.assertIn(("muted", "Maths, Year 10, Higher"), p["blocks"])
        self.assertIsNone(p["items"][3]["act"])
        self.assertEqual(p["items"][3]["sub"], "Not yet available")
        # The two-paragraph description stays as two paragraphs
        i = p["blocks"].index(("label", "Unit description"))
        self.assertEqual(p["blocks"][i + 2], ("p", "It has two paragraphs."))

    def test_lesson_page(self):
        lessons = [("a", "A", True), ("b", "B", False), ("c", "C", True)]
        p = L.lesson_page(self.ctx, "Surds", S._lesson("a"), 0, lessons)
        text = " ".join(t for _, t in p["blocks"])
        self.assertNotIn("SHOULD NOT BE SHOWN", text)
        self.assertNotIn("example.invalid", text)
        self.assertIn(("bullet", "Calculator"), p["blocks"])
        self.assertIn(("bullet", "Surd: a root that can't be simplified to an integer"), p["blocks"])
        self.assertIn(("sub", "Response: Show the whole expression."), p["blocks"])
        self.assertIn(("bullet", "Equipment safety"), p["blocks"])
        self.assertEqual(p["next"], (L.A_LESSON, 2))   # skips the unpublished lesson
        last = L.lesson_page(self.ctx, "Surds", S._lesson("c"), 2, lessons)
        self.assertIsNone(last["next"])

    def test_empty_lesson_fields(self):
        p = L.lesson_page(self.ctx, "Surds", {"lessonTitle": "Bare", "contentGuidance": None,
                                              "supervisionLevel": None}, 0, [("a", "A", True)])
        self.assertEqual([s for s, _ in p["blocks"]], ["h", "muted", "muted"])

    def test_clean(self):
        self.assertEqual(L.clean("  a\t b \r\n\n c  "), "a b\nc")
        self.assertEqual(L.clean(None), "")


if __name__ == "__main__":
    unittest.main()

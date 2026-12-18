"""Lock the published wording and source metadata of both instruments."""

from __future__ import annotations

import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

from mental_health_check.instruments import (
    CATEGORY_ORDER,
    INSTRUMENT_IDS,
    MAX_SCORE,
    MIN_SCORE,
    THRESHOLD,
    get_instrument,
    list_instruments,
)
from mental_health_check.screening import score_answers


class InstrumentDefinitionTests(unittest.TestCase):
    def test_ids_order_and_public_metadata(self) -> None:
        self.assertEqual(INSTRUMENT_IDS[:2], ("phq2", "gad2"))
        self.assertGreaterEqual(len(INSTRUMENT_IDS), 44)
        self.assertEqual(len(set(INSTRUMENT_IDS)), len(INSTRUMENT_IDS))
        self.assertEqual(THRESHOLD, 3)
        self.assertEqual(MIN_SCORE, 0)
        self.assertEqual(MAX_SCORE, 6)
        instruments = list_instruments()
        self.assertEqual([item.id for item in instruments], list(INSTRUMENT_IDS))
        self.assertEqual(
            [item.title for item in instruments[:2]],
            ["Depression screen (PHQ-2)", "Anxiety screen (GAD-2)"],
        )
        self.assertIs(get_instrument("phq2"), instruments[0])
        self.assertIs(get_instrument("gad2"), instruments[1])
        for bad in ("", "PHQ2", "not_an_instrument", "depression"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    get_instrument(bad)

    def test_phq2_exact_published_wording(self) -> None:
        instrument = get_instrument("phq2")
        self.assertEqual(instrument.short_name, "PHQ-2")
        self.assertEqual(instrument.screen_name, "Depression screen")
        self.assertEqual(
            instrument.question_stem,
            "Over the last 2 weeks, how often have you been bothered by any of "
            "the following problems?",
        )
        self.assertEqual(
            [(q.number, q.text) for q in instrument.questions],
            [
                (1, "Little interest or pleasure in doing things"),
                (2, "Feeling down, depressed, or hopeless"),
            ],
        )
        self.assertEqual(
            [(option.value, option.label) for option in instrument.options],
            [
                (0, "Not at all"),
                (1, "Several days"),
                (2, "More than 1/2 the days"),
                (3, "Nearly every day"),
            ],
        )
        self.assertEqual(instrument.threshold, 3)
        self.assertEqual(instrument.min_score, 0)
        self.assertEqual(instrument.max_score, 6)

    def test_gad2_exact_published_wording(self) -> None:
        instrument = get_instrument("gad2")
        self.assertEqual(instrument.short_name, "GAD-2")
        self.assertEqual(instrument.screen_name, "Anxiety screen")
        self.assertEqual(
            instrument.question_stem,
            "Over the last 2 weeks, how often have you been bothered by the "
            "following problems?",
        )
        self.assertEqual(
            [(q.number, q.text) for q in instrument.questions],
            [
                (1, "Feeling nervous, anxious, or on edge"),
                (2, "Not being able to stop or control worrying"),
            ],
        )
        self.assertEqual(
            [(option.value, option.label) for option in instrument.options],
            [
                (0, "Not at all"),
                (1, "Several days"),
                (2, "More than half the days"),
                (3, "Nearly every day"),
            ],
        )
        self.assertEqual(instrument.threshold, 3)
        self.assertEqual(instrument.min_score, 0)
        self.assertEqual(instrument.max_score, 6)

    def test_phq2_source_attribution_and_reuse(self) -> None:
        source = get_instrument("phq2").source
        self.assertEqual(
            source.form_url, "https://cde.nlm.nih.gov/formView?tinyId=XJzVz1TZDe"
        )
        self.assertEqual(
            source.validation_url, "https://pubmed.ncbi.nlm.nih.gov/14583691/"
        )
        self.assertEqual(source.instrument_name, "Patient Health Questionnaire-2 (PHQ-2)")
        self.assertIn("v1.0 2014Jul2", source.version)
        self.assertIn("NIDA", source.form_citation)
        self.assertIn("Kroenke K, Spitzer RL, Williams JB", source.validation_citation)
        self.assertIn("Med Care. 2003;41(11):1284-1292.", source.validation_citation)
        self.assertIn("R.L. Spitzer", source.attribution)
        self.assertIn("J.B.W. Williams", source.attribution)
        self.assertIn("K. Kroenke", source.attribution)
        self.assertIn("educational grant from Pfizer, Inc.", source.attribution)
        self.assertIn(
            "No permission required to reproduce, translate, display or distribute.",
            source.reuse_terms,
        )
        self.assertIn("Form is copyrighted, but can be freely used.", source.reuse_terms)
        self.assertIn("1/2", source.wording_note)
        lines = "\n".join(source.display_lines())
        self.assertIn(source.form_url, lines)
        self.assertIn(source.validation_url, lines)
        self.assertIn("Reuse terms:", lines)
        self.assertIn("Attribution:", lines)
        self.assertIn("Scoring:", lines)

    def test_gad2_source_attribution_and_reuse(self) -> None:
        source = get_instrument("gad2").source
        self.assertEqual(
            source.form_url,
            "https://www.rcpsych.ac.uk/docs/default-source/improving-care/"
            "nccmh/iapt/nccmh-iapt-manual-appendices-helpful-resources-v2.pdf"
            "#page=33",
        )
        self.assertEqual(
            source.validation_url, "https://pubmed.ncbi.nlm.nih.gov/17339617/"
        )
        self.assertEqual(
            source.instrument_name,
            "Generalised Anxiety Disorder Scale – 2 items (GAD-2)",
        )
        self.assertIn("section 3.1, p. 33", source.version)
        self.assertIn("December 2019", source.version)
        self.assertIn("IAPT Manual", source.form_citation)
        self.assertIn(
            "Kroenke K, Spitzer RL, Williams JB, Monahan PO, Löwe B",
            source.validation_citation,
        )
        self.assertIn("Ann Intern Med. 2007;146(5):317-325.", source.validation_citation)
        self.assertIn("Robert L. Spitzer", source.attribution)
        self.assertIn("Janet B.W. Williams", source.attribution)
        self.assertIn("Kurt Kroenke", source.attribution)
        self.assertIn("educational grant from Pfizer Inc.", source.attribution)
        self.assertIn(
            "No permission required to reproduce, translate, display or distribute.",
            source.reuse_terms,
        )
        self.assertIn("CAMH", source.reuse_terms_source)
        self.assertIn("hiv.uw.edu", source.reuse_terms_source)
        self.assertIn("half the days", source.wording_note)
        lines = "\n".join(source.display_lines())
        self.assertIn(source.form_url, lines)
        self.assertIn(source.validation_url, lines)
        self.assertIn("Reuse terms:", lines)
        self.assertIn("Attribution:", lines)
        self.assertIn("Scoring:", lines)

    def test_definitions_are_immutable(self) -> None:
        instrument = get_instrument("phq2")
        with self.assertRaises(FrozenInstanceError):
            instrument.threshold = 2  # type: ignore[misc]
        with self.assertRaises(FrozenInstanceError):
            instrument.options[0].label = "Changed"  # type: ignore[misc]
        self.assertIsInstance(instrument.questions, tuple)
        self.assertIsInstance(instrument.options, tuple)

    def test_limitations_do_not_diagnose_or_claim_safety_assessment(self) -> None:
        for instrument in list_instruments():
            lowered_about = instrument.about.lower()
            self.assertIn("not a diagnosis", lowered_about)
            self.assertIn("does not assess immediate safety", lowered_about)
            self.assertIn("follow-up threshold", instrument.threshold_explainer.lower())
            if instrument.id != "dsm_level1":
                self.assertNotIn("dsm", instrument.about.lower())

    def test_source_details_match_docs_sources(self) -> None:
        docs = Path(__file__).resolve().parents[1] / "docs" / "SOURCES.md"
        text = docs.read_text(encoding="utf-8")
        self.assertIn("background context only", text)
        self.assertIn("does not imply endorsement", text)
        for instrument in list_instruments():
            source = instrument.source
            with self.subTest(instrument=instrument.id):
                for needle in (
                    source.instrument_name,
                    source.form_url,
                    source.validation_url,
                    source.attribution,
                    f"({instrument.id})",
                ):
                    self.assertTrue(needle and needle in text, needle)
                self.assertTrue(source.license_status.strip())
                self.assertTrue(source.recall_period.strip())
                self.assertTrue(source.authors.strip())
                self.assertTrue(source.year.strip())
                self.assertTrue(source.scoring_note.strip())
                self.assertTrue(source.wording_note.strip())
                self.assertTrue(source.form_citation.strip())
                self.assertTrue(source.validation_citation.strip())
                self.assertTrue(source.reuse_terms.strip())
                self.assertTrue(source.reuse_terms_source.strip())
        for needle in (
            "No permission required to reproduce, translate, display or distribute.",
            "Each item is scored from 0 to 3.",
            "section 3.1, p. 33",
            "December 2019",
            "v1.0 2014Jul2",
            "Kroenke K, Spitzer RL, Williams JB",
            "Kroenke K, Spitzer RL, Williams JB, Monahan PO, Löwe B",
        ):
            self.assertIn(needle, text)

    def test_every_instrument_has_complete_metadata_and_valid_options(self) -> None:
        for instrument in list_instruments():
            with self.subTest(instrument=instrument.id):
                self.assertTrue(instrument.id)
                self.assertTrue(instrument.short_name)
                self.assertTrue(instrument.title)
                self.assertTrue(instrument.home_description)
                self.assertTrue(instrument.question_stem)
                self.assertTrue(instrument.questions)
                self.assertIn(instrument.category, CATEGORY_ORDER)
                self.assertIn(instrument.brief_or_full, ("Brief", "Full"))
                self.assertGreater(instrument.estimated_minutes, 0)
                self.assertGreater(instrument.max_score, instrument.min_score)
                self.assertGreaterEqual(instrument.threshold, instrument.min_score)
                self.assertLessEqual(instrument.threshold, instrument.max_score)
                for question in instrument.questions:
                    options = instrument.question_options(question)
                    self.assertTrue(options)
                    values = [option.value for option in options]
                    self.assertEqual(len(values), len(set(values)))
                    for option in options:
                        self.assertIsInstance(option.value, int)
                        self.assertTrue(option.label.strip())
                for link in instrument.escalations:
                    self.assertIn(link.target_id, INSTRUMENT_IDS)
                    self.assertNotEqual(link.target_id, instrument.id)
                    self.assertTrue(link.label.strip())

    def test_paywalled_instruments_are_absent(self) -> None:
        banned = {"bdi", "bdi2", "bdi_ii", "bai", "mmpi", "scid", "scid5", "oq45", "basis24", "ybocs", "epworth", "isi"}
        for instrument_id in INSTRUMENT_IDS:
            self.assertNotIn(instrument_id, banned)

    def test_result_texts_have_no_labels_beyond_the_threshold_terms(self) -> None:
        for instrument_id in ("phq2", "gad2"):
            for answers in ((0, 0), (1, 1), (1, 2), (2, 2), (3, 3)):
                text = score_answers(instrument_id, answers).result_text.lower()
                for banned in (
                    "%",
                    "percent",
                    "mild",
                    "moderate",
                    "severe",
                    "diagnosis",
                    "disorder",
                    "positive screen",
                    "negative screen",
                    "likely",
                    "rank",
                    "score of",
                ):
                    with self.subTest(instrument=instrument_id, answers=answers, banned=banned):
                        self.assertNotIn(banned, text)


if __name__ == "__main__":
    unittest.main()

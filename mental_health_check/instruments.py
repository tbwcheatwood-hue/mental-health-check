"""Published screening instruments used by Mental Health Check.

This module contains data only.  It has no user-interface or input/output
dependencies, so the definitions can be reused by another front end.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

THRESHOLD = 3
MIN_SCORE = 0
MAX_SCORE = 6
INSTRUMENT_IDS = ("phq2", "gad2")


@dataclass(frozen=True)
class ResponseOption:
    """One of the four published response choices."""

    value: int
    label: str


@dataclass(frozen=True)
class Question:
    """One screening question, numbered from 1."""

    number: int
    text: str


@dataclass(frozen=True)
class SourceDetails:
    """Source, attribution, and reuse information for one instrument."""

    instrument_name: str
    version: str
    form_citation: str
    form_url: str
    validation_citation: str
    validation_url: str
    attribution: str
    reuse_terms: str
    reuse_terms_source: str
    scoring_note: str
    wording_note: str

    def display_lines(self) -> tuple[str, ...]:
        """Return plain-text source lines for an in-app source view."""

        return (
            f"Instrument: {self.instrument_name}",
            f"Version: {self.version}",
            f"Form source: {self.form_citation}",
            f"Form URL: {self.form_url}",
            f"Validation: {self.validation_citation}",
            f"Validation URL: {self.validation_url}",
            f"Attribution: {self.attribution}",
            f"Reuse terms: {self.reuse_terms}",
            f"Reuse terms source: {self.reuse_terms_source}",
            f"Scoring: {self.scoring_note}",
            f"Wording: {self.wording_note}",
        )


@dataclass(frozen=True)
class Instrument:
    """Everything a front end needs to present and explain one screen."""

    id: str
    short_name: str
    screen_name: str
    title: str
    home_description: str
    question_stem: str
    questions: tuple[Question, Question]
    options: tuple[ResponseOption, ResponseOption, ResponseOption, ResponseOption]
    threshold: int
    min_score: int
    max_score: int
    source: SourceDetails
    about: str
    threshold_explainer: str


_PHQ2 = Instrument(
    id="phq2",
    short_name="PHQ-2",
    screen_name="Depression screen",
    title="Depression screen (PHQ-2)",
    home_description="Two questions about mood and interest over the last 2 weeks.",
    question_stem=(
        "Over the last 2 weeks, how often have you been bothered by any of "
        "the following problems?"
    ),
    questions=(
        Question(number=1, text="Little interest or pleasure in doing things"),
        Question(number=2, text="Feeling down, depressed, or hopeless"),
    ),
    options=(
        ResponseOption(value=0, label="Not at all"),
        ResponseOption(value=1, label="Several days"),
        ResponseOption(value=2, label="More than 1/2 the days"),
        ResponseOption(value=3, label="Nearly every day"),
    ),
    threshold=THRESHOLD,
    min_score=MIN_SCORE,
    max_score=MAX_SCORE,
    source=SourceDetails(
        instrument_name="Patient Health Questionnaire-2 (PHQ-2)",
        version=(
            "v1.0 2014Jul2 (NIDA record); English form as displayed in the "
            "NIH NLM Common Data Elements form preview"
        ),
        form_citation=(
            "National Library of Medicine, Common Data Elements. "
            "Patient Health Questionnaire-2 (PHQ-2), v1.0 2014Jul2 (NIDA)."
        ),
        form_url="https://cde.nlm.nih.gov/formView?tinyId=XJzVz1TZDe",
        validation_citation=(
            "Kroenke K, Spitzer RL, Williams JB. The Patient Health "
            "Questionnaire-2: validity of a two-item depression screener. "
            "Med Care. 2003;41(11):1284-1292."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/14583691/",
        attribution=(
            "Developed by Drs. R.L. Spitzer, J.B.W. Williams, K. Kroenke and "
            "colleagues, with an educational grant from Pfizer, Inc."
        ),
        reuse_terms=(
            "No permission required to reproduce, translate, display or "
            "distribute. The NLM record also states: Form is copyrighted, but "
            "can be freely used."
        ),
        reuse_terms_source=(
            "NIH NLM Common Data Elements record, description and copyright "
            "fields."
        ),
        scoring_note=(
            "Each item is scored from 0 to 3. Add the two answers for a total "
            "from 0 to 6. The authors identified a score of 3 as the optimal "
            "cut-off for screening. This app uses 3 as the follow-up "
            "threshold. The result is not a diagnosis."
        ),
        wording_note=(
            "The two-week question stem, two items, and four response choices "
            "are reproduced from the NLM form preview. The preview uses the "
            "response label 'More than 1/2 the days'."
        ),
    ),
    about=(
        "The PHQ-2 contains the first two items of the PHQ-9. It is a "
        "screening aid, not a diagnosis, and it does not assess immediate "
        "safety."
    ),
    threshold_explainer=(
        "Each answer is scored from 0 to 3. The two answers are added. "
        "A score of 3 or higher is at or above the follow-up threshold. "
        "This screen does not diagnose depression."
    ),
)

_GAD2 = Instrument(
    id="gad2",
    short_name="GAD-2",
    screen_name="Anxiety screen",
    title="Anxiety screen (GAD-2)",
    home_description=(
        "Two questions about feeling anxious and worrying over the last 2 weeks."
    ),
    question_stem=(
        "Over the last 2 weeks, how often have you been bothered by the "
        "following problems?"
    ),
    questions=(
        Question(number=1, text="Feeling nervous, anxious, or on edge"),
        Question(
            number=2,
            text="Not being able to stop or control worrying",
        ),
    ),
    options=(
        ResponseOption(value=0, label="Not at all"),
        ResponseOption(value=1, label="Several days"),
        ResponseOption(value=2, label="More than half the days"),
        ResponseOption(value=3, label="Nearly every day"),
    ),
    threshold=THRESHOLD,
    min_score=MIN_SCORE,
    max_score=MAX_SCORE,
    source=SourceDetails(
        instrument_name="Generalised Anxiety Disorder Scale – 2 items (GAD-2)",
        version=(
            "GAD-2 (Kroenke et al., 2007), reproduced in the NCCMH IAPT "
            "Manual – Appendices and Helpful Resources (PDF created December "
            "2019), section 3.1, p. 33"
        ),
        form_citation=(
            "National Collaborating Centre for Mental Health (NCCMH). IAPT "
            "Manual – Appendices and Helpful Resources, section 3.1 "
            "'Generalised Anxiety Disorder Scale – 2 items (GAD-2)', p. 33 "
            "(PDF created December 2019)."
        ),
        form_url=(
            "https://www.rcpsych.ac.uk/docs/default-source/improving-care/"
            "nccmh/iapt/nccmh-iapt-manual-appendices-helpful-resources-v2.pdf"
            "#page=33"
        ),
        validation_citation=(
            "Kroenke K, Spitzer RL, Williams JB, Monahan PO, Löwe B. Anxiety "
            "disorders in primary care: prevalence, impairment, comorbidity, "
            "and detection. Ann Intern Med. 2007;146(5):317-325."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/17339617/",
        attribution=(
            "GAD-2 is based on the GAD-7, which was developed by Drs. Robert "
            "L. Spitzer, Janet B.W. Williams, Kurt Kroenke and colleagues, "
            "with an educational grant from Pfizer Inc."
        ),
        reuse_terms=(
            "No permission required to reproduce, translate, display or "
            "distribute."
        ),
        reuse_terms_source=(
            "GAD-7 form, Centre for Addiction and Mental Health (CAMH), "
            "https://www.camh.ca/-/media/files/gad-7_english-pdf.pdf ; GAD-2 "
            "acknowledgement, University of Washington National HIV "
            "Curriculum, "
            "https://www.hiv.uw.edu/page/mental-health-screening/gad-2"
        ),
        scoring_note=(
            "Each item is scored from 0 to 3. Add the two answers for a total "
            "from 0 to 6. The source states that the cut-off score for a "
            "positive screening response is 3 or higher. This app uses 3 as "
            "the follow-up threshold. The result is not a diagnosis."
        ),
        wording_note=(
            "The two-week question stem, two items, and four response choices "
            "are reproduced from section 3.1, p. 33, of the NCCMH IAPT "
            "manual appendix. That page uses the response label 'More than "
            "half the days'."
        ),
    ),
    about=(
        "The GAD-2 contains the first two items of the GAD-7. It is a "
        "screening aid, not a diagnosis, and it does not assess immediate "
        "safety."
    ),
    threshold_explainer=(
        "Each answer is scored from 0 to 3. The two answers are added. "
        "A score of 3 or higher is at or above the follow-up threshold. "
        "This screen does not diagnose an anxiety disorder."
    ),
)

_INSTRUMENTS: Mapping[str, Instrument] = MappingProxyType(
    {"phq2": _PHQ2, "gad2": _GAD2}
)


def get_instrument(instrument_id: str) -> Instrument:
    """Return the instrument for an ID, or raise ``ValueError``."""

    if not isinstance(instrument_id, str) or instrument_id not in _INSTRUMENTS:
        raise ValueError(f"Unknown instrument: {instrument_id!r}")
    return _INSTRUMENTS[instrument_id]


def list_instruments() -> tuple[Instrument, Instrument]:
    """Return instruments in display order: depression, then anxiety."""

    return tuple(_INSTRUMENTS[instrument_id] for instrument_id in INSTRUMENT_IDS)


# Stage 1 cross-cutting definitions and optional context tags are exposed here
# for front ends that route users from Stage 1 to a validated instrument.
from .adaptive.engine import (  # noqa: E402
    cross_cutting_domains,
    cultural_prompts,
    stressor_tags,
    whodas_domains,
)

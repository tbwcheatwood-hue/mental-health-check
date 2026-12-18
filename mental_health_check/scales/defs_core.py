"""Core legacy instruments retained with their exact published metadata."""

from __future__ import annotations

from .builders import YES_NO
from .schema import (
    EscalationLink,
    Instrument,
    Question,
    ResponseOption,
    ScoringSpec,
    SourceDetails,
)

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
    threshold=3,
    min_score=0,
    max_score=6,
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
        license_status="Public domain / free to use (NLM record)",
        recall_period="Past 2 weeks",
        authors="Spitzer, Williams, Kroenke et al.",
        year="2003",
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
    category="Quick Triage",
    keywords=("depression", "mood", "interest", "pleasure", "sad", "triage", "brief"),
    estimated_minutes=1.0,
    brief_or_full="Brief",
    scoring=ScoringSpec(kind="sum"),
    escalations=(
        EscalationLink("phq9", "Continue to PHQ-9 →", prefill=((1, 1), (2, 2))),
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
    threshold=3,
    min_score=0,
    max_score=6,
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
        license_status="Public domain / free to reproduce (CAMH / UW)",
        recall_period="Past 2 weeks",
        authors="Kroenke, Spitzer, Williams, Monahan, Löwe",
        year="2007",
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
    category="Quick Triage",
    keywords=("anxiety", "worry", "nervous", "triage", "brief"),
    estimated_minutes=1.0,
    brief_or_full="Brief",
    scoring=ScoringSpec(kind="sum"),
    escalations=(
        EscalationLink("gad7", "Continue to GAD-7 →", prefill=((1, 1), (2, 2))),
    ),
)

INSTRUMENTS: tuple[Instrument, ...] = (_PHQ2, _GAD2)

"""Safety, suicide-risk, and personality screening instruments."""

from __future__ import annotations

from .builders import YES_NO, make_instrument, source_details
from .schema import (
    BranchSpec,
    CompoundSpec,
    Instrument,
    ScoringSpec,
)

_ASQ = make_instrument(
    id="asq",
    short_name="ASQ",
    title="Ask Suicide-Screening Questions (ASQ)",
    screen_name="Suicide-risk screen",
    category="Safety",
    brief_or_full="Brief",
    estimated_minutes=1.5,
    home_description=(
        "Five brief yes/no questions about suicidal thoughts and past attempts. "
        "Any positive answer opens immediate crisis support."
    ),
    question_stem=(
        "Please answer the following questions about how you have been feeling."
    ),
    items=(
        "In the past few weeks, have you wished you were dead?",
        "In the past few weeks, have you felt that you or your family would be better off if you were dead?",
        "In the past week, have you been having thoughts about killing yourself?",
        "Have you ever tried to kill yourself?",
        "Are you having thoughts of killing yourself right now?",
    ),
    options=YES_NO,
    scored_numbers=(1, 2, 3, 4),
    threshold=1,
    max_score=4,
    scoring=ScoringSpec(
        kind="compound",
        compound=CompoundSpec(require_any_positive=(1, 2, 3, 4, 5)),
    ),
    crisis_items=(1, 2, 3, 4, 5),
    keywords=(
        "suicide",
        "suicidal",
        "self-harm",
        "safety",
        "crisis",
        "acute",
        "screening",
    ),
    source=source_details(
        instrument_name="Ask Suicide-Screening Questions (ASQ)",
        version="ASQ Toolkit (NIMH), 4 screening items plus 1 acuity item",
        form_citation=(
            "National Institute of Mental Health (NIMH). Ask Suicide-Screening "
            "Questions (ASQ) Toolkit. NIMH, 2022."
        ),
        form_url=(
            "https://www.nimh.nih.gov/research/research-conducted-at-nimh/"
            "asq-toolkit-materials"
        ),
        validation_citation=(
            "Horowitz LM, Bridge JA, Teach SJ, et al. Ask Suicide-Screening "
            "Questions (ASQ): a brief instrument for the pediatric emergency "
            "department. Arch Pediatr Adolesc Med. 2012;166(12):1170-1176."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/23027437/",
        attribution=(
            "Developed by Lisa M. Horowitz and colleagues at the National "
            "Institute of Mental Health (NIMH), Intramural Research Program."
        ),
        reuse_terms=(
            "U.S. Government work / public domain. May be reproduced and used "
            "without permission with attribution to NIMH and the ASQ authors."
        ),
        reuse_terms_source="NIMH ASQ Toolkit materials and U.S. Government work status.",
        scoring_note=(
            "Items 1 through 4 are scored yes/no. Any yes answer on items 1-4 "
            "is a positive screen and calls for a brief suicide safety "
            "assessment. A yes on item 5 indicates acute risk and calls for "
            "immediate safety intervention. This app treats any yes, including "
            "item 5, as a positive screen and opens the crisis banner."
        ),
        wording_note=(
            "Items follow the public-domain NIMH ASQ form: four screening "
            "questions plus the acuity question. Item 4 asks about lifetime "
            "suicide attempts; item 5 asks about current thoughts of killing "
            "yourself."
        ),
        license_status="Public domain (U.S. Government work, NIMH)",
        recall_period="Past few weeks (with lifetime attempt item and current acuity item)",
        authors="Horowitz LM, Bridge JA, Teach SJ, et al.",
        year="2012",
    ),
)

_CSSRS = make_instrument(
    id="cssrs",
    short_name="C-SSRS Screener",
    title="Columbia-Suicide Severity Rating Scale Screener (C-SSRS, 6-item Recent)",
    screen_name="Suicide-risk screen",
    category="Safety",
    brief_or_full="Brief",
    estimated_minutes=2.0,
    home_description=(
        "Six plain-language yes/no questions about suicidal thoughts, plans, "
        "intent, and recent behavior. Any positive answer opens crisis support."
    ),
    question_stem=(
        "Ask the person about each question. Answer yes or no for the recent "
        "screener timeframe."
    ),
    items=(
        "Have you wished you were dead or wished you could go to sleep and not wake up?",
        "Have you actually had any thoughts of killing yourself?",
        "Have you been thinking about how you might do this?",
        "Have you had these thoughts and had some intention of acting on them?",
        "Have you started to work out or worked out the details of how to kill yourself? Do you intend to carry out this plan?",
        "In the past 3 months, have you done anything, started to do anything, or prepared to do anything to end your life?",
    ),
    options=YES_NO,
    threshold=1,
    max_score=6,
    scoring=ScoringSpec(
        kind="cssrs",
        branch=BranchSpec(
            gate_questions=(1, 2),
            # If items 1 and 2 are both No, skip items 3-5. Item 6 asks
            # about recent behavior and is always asked.
            downstream=(3, 4, 5),
        ),
    ),
    crisis_items=(1, 2, 3, 4, 5, 6),
    keywords=(
        "suicide",
        "suicidal",
        "self-harm",
        "safety",
        "crisis",
        "behavior",
        "ideation",
        "screener",
    ),
    source=source_details(
        instrument_name=(
            "Columbia-Suicide Severity Rating Scale – Screener Version "
            "(C-SSRS Screener, 6-item Recent)"
        ),
        version="C-SSRS Screener – Recent (6 items, plain-language adult form)",
        form_citation=(
            "Columbia Lighthouse Project / Columbia University. Columbia-Suicide "
            "Severity Rating Scale (C-SSRS) Screener, recent version."
        ),
        form_url="https://cssrs.columbia.edu/",
        validation_citation=(
            "Posner K, Brown GK, Stanley B, et al. The Columbia-Suicide "
            "Severity Rating Scale: initial validity and internal consistency "
            "findings from three multisite studies with adolescents and adults. "
            "Am J Psychiatry. 2011;168(12):1266-1277."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/22193671/",
        attribution=(
            "Developed at Columbia University, the University of Pennsylvania, "
            "and the National Institute of Mental Health by Posner, Brown, "
            "Stanley, Brent, and colleagues. The C-SSRS is managed by the "
            "Columbia Lighthouse Project."
        ),
        reuse_terms=(
            "Free for clinical, research, and educational use with attribution "
            "to the Columbia Lighthouse Project. Commercial use may require "
            "permission; do not remove copyright and attribution notices."
        ),
        reuse_terms_source=(
            "Columbia Lighthouse Project C-SSRS website and screener form "
            "copyright notice."
        ),
        scoring_note=(
            "Items 1 and 2 are gate questions. If both are answered no, items "
            "3-5 are skipped; item 6 about recent behavior is always asked. "
            "If either gate item is yes, continue through items 3-6. Any yes "
            "answer is a positive suicide-risk screen and opens the crisis "
            "banner. Triage is shown as Low (items 1-2 only), Moderate "
            "(items 3-5), or High (item 6 behavior) for discussion with a "
            "qualified clinician; this app does not assign a diagnosis."
        ),
        wording_note=(
            "The six plain-language recent screener questions follow the "
            "publicly available C-SSRS Screener. The questions are reproduced "
            "for screening only with attribution to the Columbia Lighthouse "
            "Project."
        ),
        license_status=(
            "Free for clinical, research, and educational use with attribution; "
            "commercial use may need permission"
        ),
        recall_period="Lifetime and past month; behavior past 3 months",
        authors="Posner K, Brown GK, Stanley B, et al.",
        year="2011",
    ),
)

_MSI_BPD = make_instrument(
    id="msi_bpd",
    short_name="MSI-BPD",
    title="McLean Screening Instrument for Borderline Personality Disorder (MSI-BPD)",
    screen_name="Borderline personality features screen",
    category="OCD & Personality",
    brief_or_full="Brief",
    estimated_minutes=2.5,
    home_description=(
        "Ten yes/no questions about relationships, impulsivity, mood, and "
        "identity experiences over the past year."
    ),
    question_stem=(
        "Please answer yes or no for each question about the past year."
    ),
    items=(
        "Have any of your closest relationships been troubled by a lot of arguments or repeated breakups?",
        "Have you deliberately hurt yourself physically (e.g., punched yourself, cut yourself, burned yourself)? How about made a suicide attempt?",
        "Have you had at least two other problems with impulsivity (e.g., eating binges and spending sprees, drinking too much and verbal outbursts)?",
        "Have you been extremely moody?",
        "Have you felt very angry a lot of the time? How about often acted in an angry or sarcastic manner?",
        "Have you often been distrustful of other people?",
        "Have you frequently felt unreal or as if things around you were unreal?",
        "Have you chronically felt empty?",
        "Have you often felt that you had no idea of who you are or that you have no identity?",
        "Have you made desperate efforts to avoid feeling abandoned or being abandoned (e.g., repeatedly called someone to reassure yourself that he or she still cared, begged them not to leave you, clung to them physically)?",
    ),
    options=YES_NO,
    threshold=7,
    max_score=10,
    scoring=ScoringSpec(kind="sum"),
    crisis_items=(2,),
    keywords=(
        "borderline",
        "personality",
        "bpd",
        "self-harm",
        "suicide",
        "impulsivity",
        "abandonment",
        "relationships",
        "safety",
    ),
    source=source_details(
        instrument_name=(
            "McLean Screening Instrument for Borderline Personality Disorder "
            "(MSI-BPD)"
        ),
        version="MSI-BPD, 10-item self-report screening form",
        form_citation=(
            "Zanarini MC, Vujanovic AA, Parachini EA, Boulanger JL, "
            "Frankenburg FR, Hennen J. McLean Screening Instrument for "
            "Borderline Personality Disorder (MSI-BPD). McLean Hospital / "
            "Harvard Medical School, 2003."
        ),
        form_url=(
            "https://www.uthsc.edu/psychiatry/residency/psychsign/documents/"
            "mclean-screening-instrument-psychsign.pdf"
        ),
        validation_citation=(
            "Zanarini MC, Vujanovic AA, Parachini EA, Boulanger JL, "
            "Frankenburg FR, Hennen J. A screening measure for BPD: the McLean "
            "Screening Instrument for Borderline Personality Disorder "
            "(MSI-BPD). J Pers Disord. 2003;17(6):568-573."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/14660150/",
        attribution=(
            "Developed by Mary C. Zanarini and colleagues at McLean Hospital / "
            "Harvard Medical School. Copyright Mary C. Zanarini."
        ),
        reuse_terms=(
            "Free for clinical, research, and educational use with attribution "
            "to the authors and McLean Hospital. Do not alter the item wording "
            "or remove the copyright notice."
        ),
        reuse_terms_source=(
            "Published MSI-BPD form and Zanarini et al. (2003) validation "
            "article."
        ),
        scoring_note=(
            "Each yes answer scores 1 and each no answer scores 0, for a total "
            "from 0 to 10. A total of 7 or more is the published screening "
            "cutoff. Item 2 asks about deliberate self-harm or a suicide "
            "attempt and opens the crisis banner immediately when endorsed. "
            "This screen is not a diagnosis."
        ),
        wording_note=(
            "The 10 items reproduce the MSI-BPD screening form with attribution "
            "to Zanarini and colleagues. The two additional validity items "
            "sometimes printed after item 10 are not part of this 10-item "
            "version."
        ),
        license_status=(
            "Free for clinical, research, and educational use with attribution "
            "(copyright Mary C. Zanarini)"
        ),
        recall_period="Past year (lifetime for some items as worded)",
        authors="Zanarini MC, Vujanovic AA, Parachini EA, Boulanger JL, Frankenburg FR, Hennen J",
        year="2003",
    ),
)

INSTRUMENTS: tuple[Instrument, ...] = (_ASQ, _CSSRS, _MSI_BPD)

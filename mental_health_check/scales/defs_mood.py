"""Depression, mood, and bipolar screening instruments."""

from __future__ import annotations

from .builders import (
    FREQ_0_2_PHQ2,
    FREQ_0_3,
    YES_NO,
    freq_options,
    make_instrument,
    options_with_scores,
    source_details,
)
from .schema import (
    CompoundSpec,
    EscalationLink,
    Instrument,
    ResponseOption,
    ScoringSpec,
    SeverityBand,
    SubscaleSpec,
)

_PHQ_REUSE = (
    "No permission required to reproduce, translate, display, or distribute. "
    "Forms are free to use for clinical and research purposes."
)
_PHQ_SOURCE = "https://www.phqscreeners.com/"
_PHQ_VALIDATION_9 = (
    "Kroenke K, Spitzer RL, Williams JB. The PHQ-9: validity of a brief "
    "depression severity measure. J Gen Intern Med. 2001;16(9):606-613."
)
_PHQ_VALIDATION_URL_9 = "https://pubmed.ncbi.nlm.nih.gov/11556941/"

_PHQ4 = make_instrument(
    id="phq4",
    short_name="PHQ-4",
    title="Depression and anxiety screen (PHQ-4)",
    screen_name="Depression and anxiety screen",
    home_description=(
        "Four ultra-brief mood and worry questions from the PHQ-2 and GAD-2."
    ),
    question_stem=(
        "Over the last 2 weeks, how often have you been bothered by any of "
        "the following problems?"
    ),
    items=[
        "Feeling nervous, anxious, or on edge",
        "Not being able to stop or control worrying",
        "Little interest or pleasure in doing things",
        "Feeling down, depressed, or hopeless",
    ],
    options=FREQ_0_3,
    threshold=3,
    max_score=12,
    category="Quick Triage",
    brief_or_full="Brief",
    estimated_minutes=1.0,
    keywords=("depression", "anxiety", "worry", "mood", "triage", "brief"),
    source=source_details(
        instrument_name="Patient Health Questionnaire-4 (PHQ-4)",
        version="PHQ-4 (2009), English self-report form",
        form_citation=(
            "Kroenke K, Spitzer RL, Williams JBW, Löwe B. An ultra-brief "
            "screening scale for anxiety and depression: the PHQ-4. "
            "Psychosomatics. 2009;50(6):613-621."
        ),
        form_url=_PHQ_SOURCE,
        validation_citation=(
            "Kroenke K, Spitzer RL, Williams JBW, Löwe B. An ultra-brief "
            "screening scale for anxiety and depression: the PHQ-4. "
            "Psychosomatics. 2009;50(6):613-621."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/19996233/",
        attribution=(
            "Developed by Drs. Kurt Kroenke, Robert L. Spitzer, Janet B.W. "
            "Williams, and Bernd Löwe with support from Pfizer Inc."
        ),
        reuse_terms=_PHQ_REUSE,
        reuse_terms_source="Official PHQ screener forms and Pfizer permissions notice.",
        scoring_note=(
            "Each item is scored 0-3. The four items sum to 0-12; items 1-2 "
            "form the GAD-2 anxiety subscale and items 3-4 form the PHQ-2 "
            "depression subscale, matching the published PHQ-4 item order. A "
            "follow-up discussion is suggested at 3 or higher. This is not a "
            "diagnosis."
        ),
        wording_note=(
            "Items follow the published PHQ-4 order: GAD-2 anxiety items 1-2 "
            "first, then PHQ-2 depression items 3-4, with the official PHQ "
            "response labels using 'More than half the days'."
        ),
        license_status="Public domain / free to use with attribution (Pfizer PHQ family)",
        recall_period="Past 2 weeks",
        authors="Kroenke, Spitzer, Williams, Löwe",
        year="2009",
    ),
    scoring=ScoringSpec(
        kind="sum",
        subscales=(
            SubscaleSpec(
                id="anxiety",
                name="Anxiety (GAD-2)",
                item_numbers=(1, 2),
                threshold=3,
            ),
            SubscaleSpec(
                id="depression",
                name="Depression (PHQ-2)",
                item_numbers=(3, 4),
                threshold=3,
            ),
        ),
    ),
    escalations=(
        EscalationLink(
            "phq9", "Continue to PHQ-9 →", prefill=((3, 1), (4, 2)), domain="depression"
        ),
        EscalationLink(
            "gad7", "Continue to GAD-7 →", prefill=((1, 1), (2, 2)), domain="anxiety"
        ),
    ),
)

PHQ8_ITEMS = [
    "Little interest or pleasure in doing things",
    "Feeling down, depressed, or hopeless",
    "Trouble falling or staying asleep, or sleeping too much",
    "Feeling tired or having little energy",
    "Poor appetite or overeating",
    "Feeling bad about yourself — or that you are a failure or have let yourself or your family down",
    "Trouble concentrating on things, such as reading the newspaper or television",
    "Moving or speaking so slowly that other people could have noticed? Or the opposite — being so fidgety or restless that you have been moving around a lot more than usual",
]

_PHQ8 = make_instrument(
    id="phq8",
    short_name="PHQ-8",
    title="Depression screen (PHQ-8)",
    screen_name="Depression screen",
    home_description="Eight depression questions over the last 2 weeks, without the self-harm item.",
    question_stem=(
        "Over the last 2 weeks, how often have you been bothered by any of "
        "the following problems?"
    ),
    items=PHQ8_ITEMS,
    options=FREQ_0_3,
    threshold=10,
    max_score=24,
    category="Depression",
    brief_or_full="Full",
    estimated_minutes=3.0,
    keywords=("depression", "mood", "sleep", "energy", "appetite", "concentration"),
    source=source_details(
        instrument_name="Patient Health Questionnaire-8 (PHQ-8)",
        version="PHQ-8 (2001), English self-report form",
        form_citation="PHQ-8 depression scale, official PHQ screener family.",
        form_url=_PHQ_SOURCE,
        validation_citation=_PHQ_VALIDATION_9,
        validation_url=_PHQ_VALIDATION_URL_9,
        attribution="Developed by Drs. Robert L. Spitzer, Janet B.W. Williams, Kurt Kroenke, and colleagues with an educational grant from Pfizer Inc.",
        reuse_terms=_PHQ_REUSE,
        reuse_terms_source="Official PHQ screener forms and Pfizer permissions notice.",
        scoring_note=(
            "Each item is scored 0-3 and summed to 0-24. Scores of 5, 10, 15, "
            "and 20 are used as follow-up discussion thresholds; this app uses "
            "10 as the primary follow-up threshold. The result is not a diagnosis."
        ),
        wording_note="The eight items are the first eight items of the PHQ-9 as published by the PHQ screener developers.",
        license_status="Public domain / free to use with attribution (Pfizer PHQ family)",
        recall_period="Past 2 weeks",
        authors="Kroenke, Spitzer, Williams et al.",
        year="2001",
    ),
    scoring=ScoringSpec(
        kind="sum",
        bands=(
            SeverityBand(0, 4, "Minimal"),
            SeverityBand(5, 9, "Mild"),
            SeverityBand(10, 14, "Moderate"),
            SeverityBand(15, 19, "Moderately severe"),
            SeverityBand(20, 24, "Severe"),
        ),
    ),
)

_PHQ9_ITEMS = PHQ8_ITEMS + [
    "Thoughts that you would be better off dead, or of hurting yourself in some way",
    "If you checked off any problems, how difficult have these problems made it for you to do your work, take care of things at home, or get along with other people?",
]
_PHQ9_FUNCTION_OPTIONS = freq_options(
    ["Not difficult at all", "Somewhat difficult", "Very difficult", "Extremely difficult"]
)

_PHQ9 = make_instrument(
    id="phq9",
    short_name="PHQ-9",
    title="Depression screen (PHQ-9)",
    screen_name="Depression screen",
    home_description=(
        "Nine depression questions over the last 2 weeks plus a functional difficulty item."
    ),
    question_stem=(
        "Over the last 2 weeks, how often have you been bothered by any of "
        "the following problems?"
    ),
    items=_PHQ9_ITEMS,
    options=FREQ_0_3,
    question_options={10: _PHQ9_FUNCTION_OPTIONS},
    scored_numbers=tuple(range(1, 10)),
    optional_numbers=(10,),
    threshold=10,
    max_score=27,
    category="Depression",
    brief_or_full="Full",
    estimated_minutes=4.0,
    keywords=("depression", "mood", "sleep", "energy", "self-harm", "suicide", "function"),
    crisis_items=(9,),
    source=source_details(
        instrument_name="Patient Health Questionnaire-9 (PHQ-9)",
        version="PHQ-9 (2001), English self-report form",
        form_citation="PHQ-9 depression scale, official PHQ screener family.",
        form_url=_PHQ_SOURCE,
        validation_citation=_PHQ_VALIDATION_9,
        validation_url=_PHQ_VALIDATION_URL_9,
        attribution="Developed by Drs. Robert L. Spitzer, Janet B.W. Williams, Kurt Kroenke, and colleagues with an educational grant from Pfizer Inc.",
        reuse_terms=_PHQ_REUSE,
        reuse_terms_source="Official PHQ screener forms and Pfizer permissions notice.",
        scoring_note=(
            "Items 1-9 are scored 0-3 and summed to 0-27. The optional item 10 "
            "records functional difficulty and is not added to the score. "
            "Scores of 5, 10, 15, and 20 mark severity bands; this app uses 10 "
            "as the primary follow-up threshold. Item 9 above 0 opens the crisis "
            "support banner. This is not a diagnosis."
        ),
        wording_note=(
            "Items 1-9 and the functional difficulty item follow the published "
            "PHQ-9 form; the item 9 wording is the official self-harm item."
        ),
        license_status="Public domain / free to use with attribution (Pfizer PHQ family)",
        recall_period="Past 2 weeks",
        authors="Kroenke, Spitzer, Williams",
        year="2001",
    ),
    scoring=ScoringSpec(
        kind="sum",
        bands=(
            SeverityBand(0, 4, "Minimal"),
            SeverityBand(5, 9, "Mild"),
            SeverityBand(10, 14, "Moderate"),
            SeverityBand(15, 19, "Moderately severe"),
            SeverityBand(20, 27, "Severe"),
        ),
    ),
)

CESD_ITEMS = [
    "I was bothered by things that usually don't bother me.",
    "I did not feel like eating; my appetite was poor.",
    "I felt that I could not shake off the blues even with help from my family or friends.",
    "I felt I was just as good as other people.",
    "I had trouble keeping my mind on what I was doing.",
    "I felt depressed.",
    "I felt that everything I did was an effort.",
    "I felt hopeful about the future.",
    "I thought my life had been a failure.",
    "I felt fearful.",
    "My sleep was restless.",
    "I was happy.",
    "I talked less than usual.",
    "I felt lonely.",
    "People were unfriendly.",
    "I enjoyed life.",
    "I had crying spells.",
    "I felt sad.",
    "I felt that people dislike me.",
    "I could not get \"going.\"",
]
_CESD_OPTIONS = freq_options(
    [
        "Rarely or none of the time (less than 1 day)",
        "Some or a little of the time (1-2 days)",
        "Occasionally or a moderate amount of the time (3-4 days)",
        "Most or all of the time (5-7 days)",
    ]
)

_CESD = make_instrument(
    id="cesd",
    short_name="CES-D",
    title="Depression scale (CES-D)",
    screen_name="Depression scale",
    home_description="Twenty questions about depressive symptoms over the past week.",
    question_stem="Below is a list of the ways you might have felt or behaved. Please indicate how often you have felt this way during the past week.",
    items=CESD_ITEMS,
    options=_CESD_OPTIONS,
    threshold=16,
    max_score=60,
    category="Depression",
    brief_or_full="Full",
    estimated_minutes=5.0,
    keywords=("depression", "mood", "sleep", "lonely", "crying", "appetite", "energy"),
    source=source_details(
        instrument_name="Center for Epidemiologic Studies Depression Scale (CES-D)",
        version="CES-D 20-item form (Radloff, 1977)",
        form_citation="National Institute of Mental Health (NIMH) CES-D 20-item scale.",
        form_url="https://www.nimh.nih.gov/",
        validation_citation="Radloff LS. The CES-D Scale: a self-report depression scale for research in the general population. Appl Psychol Meas. 1977;1(3):385-401.",
        validation_url="https://journals.sagepub.com/doi/10.1177/014662167700100306",
        attribution="Developed by Lenore Sawyer Radloff at the National Institute of Mental Health (NIMH).",
        reuse_terms="NIMH public-domain scale; free to reproduce and use with attribution.",
        reuse_terms_source="NIMH CES-D documentation and 1977 publication.",
        scoring_note=(
            "Each item is scored 0-3; items 4, 8, 12, and 16 are reverse-scored "
            "before summing. Total 0-60; 16 or higher is the commonly used "
            "follow-up threshold. This is not a diagnosis."
        ),
        wording_note="Items and response anchors follow the 20-item CES-D form published by Radloff (1977).",
        license_status="Public domain (NIMH)",
        recall_period="Past week",
        authors="Lenore Sawyer Radloff",
        year="1977",
    ),
    scoring=ScoringSpec(
        kind="sum",
        reverse_items=(4, 8, 12, 16),
        bands=(
            SeverityBand(0, 15, "Below threshold"),
            SeverityBand(16, 26, "Mild to moderate range"),
            SeverityBand(27, 60, "High score range"),
        ),
    ),
)

GDS15_ITEMS = [
    "Are you basically satisfied with your life?",
    "Have you dropped many of your activities and interests?",
    "Do you feel that your life is empty?",
    "Do you often get bored?",
    "Are you in good spirits most of the time?",
    "Are you afraid that something bad is going to happen to you?",
    "Do you feel happy most of the time?",
    "Do you often feel helpless?",
    "Do you prefer to stay at home, rather than going out and doing new things?",
    "Do you feel you have more of a problem with memory than most?",
    "Do you think it is wonderful to be alive now?",
    "Do you feel worthless the way you are now?",
    "Do you feel full of energy?",
    "Do you feel that your situation is hopeless?",
    "Do you think that most people are better off than you are?",
]

_GDS15 = make_instrument(
    id="gds15",
    short_name="GDS-15",
    title="Geriatric depression screen (GDS-15)",
    screen_name="Geriatric depression screen",
    home_description="Fifteen yes/no questions about mood and outlook for older adults.",
    question_stem="Please answer each question by choosing Yes or No for how you have felt over the past week.",
    items=GDS15_ITEMS,
    options=YES_NO,
    threshold=5,
    max_score=15,
    category="Depression",
    brief_or_full="Brief",
    estimated_minutes=2.0,
    keywords=("depression", "older adults", "geriatric", "memory", "energy", "mood"),
    source=source_details(
        instrument_name="Geriatric Depression Scale – Short Form (GDS-15)",
        version="GDS-15 (Sheikh & Yesavage, 1986)",
        form_citation="Sheikh JI, Yesavage JA. Geriatric Depression Scale (GDS): recent evidence and development of a shorter version. Clin Gerontol. 1986;5:165-173.",
        form_url="https://www.hiv.uw.edu/page/mental-health-screening/gds",
        validation_citation="Sheikh JI, Yesavage JA. Geriatric Depression Scale (GDS): recent evidence and development of a shorter version. Clin Gerontol. 1986;5:165-173.",
        validation_url="https://pubmed.ncbi.nlm.nih.gov/3813513/",
        attribution="Developed by J.I. Sheikh and J.A. Yesavage; original GDS by Yesavage et al.",
        reuse_terms="Free to use for clinical, research, and educational purposes with attribution.",
        reuse_terms_source="Stanford GDS documentation and 1986 publication.",
        scoring_note=(
            "Each yes/no item is scored 0 or 1; items 1, 5, 7, 11, and 13 "
            "are reverse-scored. Total 0-15; 5 or higher is the follow-up "
            "threshold (common bands 0-4, 5-8, 9-11, 12-15). This is not a diagnosis."
        ),
        wording_note="Items follow the published 15-item Geriatric Depression Scale short form.",
        license_status="Free for clinical and research use with attribution",
        recall_period="Past week",
        authors="Sheikh, Yesavage",
        year="1986",
    ),
    scoring=ScoringSpec(
        kind="sum",
        reverse_items=(1, 5, 7, 11, 13),
        bands=(
            SeverityBand(0, 4, "Normal"),
            SeverityBand(5, 8, "Mild"),
            SeverityBand(9, 11, "Moderate"),
            SeverityBand(12, 15, "Severe"),
        ),
    ),
)

_QIDS_OPTIONS = {
    1: freq_options(
        [
            "Never takes longer than 30 minutes to fall asleep",
            "Takes at least 30 minutes but less than 1 hour to fall asleep",
            "Takes at least 1 hour but less than 2 hours to fall asleep",
            "Takes more than 2 hours to fall asleep",
        ]
    ),
    2: freq_options(
        [
            "Does not wake up at night",
            "Wakes up at night but falls back asleep easily",
            "Wakes up at night and has trouble falling back asleep",
            "Wakes up at least 3 times a night and gets out of bed",
        ]
    ),
    3: freq_options(
        [
            "Does not wake up too early",
            "Wakes up slightly before the alarm",
            "Wakes up at least 1 hour before the alarm",
            "Wakes up 2 or more hours before the alarm",
        ]
    ),
    4: freq_options(
        [
            "Sleeps no more than 7-8 hours a night",
            "Sleeps no more than 10 hours a night",
            "Sleeps no more than 12 hours a night",
            "Sleeps more than 12 hours a night",
        ]
    ),
    5: freq_options(
        [
            "Does not feel sad",
            "Feels sad less than half the time",
            "Feels sad more than half the time",
            "Feels sad nearly every day",
        ]
    ),
    6: freq_options(
        [
            "Does not feel appetite decreased",
            "Feels appetite decreased",
            "Eats less than usual and only with effort",
            "Eats little and only with persuasion or force",
        ]
    ),
    7: freq_options(
        [
            "Does not feel appetite increased",
            "Feels appetite increased",
            "Eats more often than usual",
            "Eats constantly throughout the day and night",
        ]
    ),
    8: freq_options(
        [
            "Weight did not change",
            "Feels weight somewhat decreased",
            "Weight decreased by 2 pounds or more",
            "Weight decreased by 5 pounds or more",
        ]
    ),
    9: freq_options(
        [
            "Weight did not change",
            "Feels weight somewhat increased",
            "Weight increased by 2 pounds or more",
            "Weight increased by 5 pounds or more",
        ]
    ),
    10: freq_options(
        [
            "Concentrates as well as usual",
            "Occasionally feels indecisive",
            "Most of the time struggles to concentrate or decide",
            "Cannot concentrate or make decisions",
        ]
    ),
    11: freq_options(
        [
            "Sees self as equally worthwhile",
            "More self-blaming than usual",
            "Largely believes they caused problems",
            "Thinks constantly about past failures",
        ]
    ),
    12: freq_options(
        [
            "Does not think about suicide or death",
            "Feels life is empty or wonders if it is worth living",
            "Thinks about suicide or death several times a week",
            "Thinks about suicide or death several times a day or has made a plan or attempt",
        ]
    ),
    13: freq_options(
        [
            "Interested in other people or activities as usual",
            "Less interested than usual",
            "Interested in only one or two activities",
            "Almost no interest in anything",
        ]
    ),
    14: freq_options(
        [
            "Energy level as usual",
            "Tires more easily",
            "Needs effort to do routine tasks",
            "Unable to do routine tasks",
        ]
    ),
    15: freq_options(
        [
            "Thinking and speech as fast as usual",
            "Thinking slightly slower",
            "Speech noticeably slow",
            "Cannot understand speech without difficulty",
        ]
    ),
    16: freq_options(
        [
            "Does not feel restless",
            "Feels somewhat restless",
            "Cannot sit still",
            "Cannot sit still and paces or wrings hands",
        ]
    ),
}

_QIDS_ITEMS = [
    "Falling asleep",
    "Staying asleep",
    "Waking up too early",
    "Sleeping too much",
    "Feeling sad",
    "Decreased appetite",
    "Increased appetite",
    "Decreased weight (in the past 2 weeks)",
    "Increased weight (in the past 2 weeks)",
    "Concentration/decision making",
    "Self-criticism/blame",
    "Thoughts of death or suicide",
    "Interest",
    "Energy/fatigability",
    "Psychomotor slowing",
    "Psychomotor agitation",
]

_QIDS = make_instrument(
    id="qids_sr16",
    short_name="QIDS-SR16",
    title="Depression symptom checklist (QIDS-SR16)",
    screen_name="Depression symptom checklist",
    home_description="Sixteen depression items collapsed into nine DSM symptom domains.",
    question_stem="For each item, choose the response that best describes how you have felt in the past 7 days.",
    items=_QIDS_ITEMS,
    options=_QIDS_OPTIONS[1],
    question_options=_QIDS_OPTIONS,
    threshold=6,
    max_score=27,
    category="Depression",
    brief_or_full="Full",
    estimated_minutes=8.0,
    keywords=("depression", "sleep", "appetite", "weight", "concentration", "energy", "suicide", "mood"),
    crisis_items=(12,),
    source=source_details(
        instrument_name="Quick Inventory of Depressive Symptomatology – Self-Report (QIDS-SR16)",
        version="QIDS-SR16 (Rush et al., 2003)",
        form_citation="Rush AJ, et al. The 16-Item Quick Inventory of Depressive Symptomatology (QIDS), clinician rating (QIDS-C), and self-report (QIDS-SR16). Biol Psychiatry. 2003;54(5):504-514.",
        form_url="https://www.ids-qids.org/",
        validation_citation="Rush AJ, Trivedi MH, Ibrahim HM, et al. The 16-Item Quick Inventory of Depressive Symptomatology (QIDS), clinician rating (QIDS-C), and self-report (QIDS-SR16): a psychometric evaluation in patients with chronic major depression. Biol Psychiatry. 2003;54(5):504-514.",
        validation_url="https://pubmed.ncbi.nlm.nih.gov/12946880/",
        attribution="Developed by A. John Rush and colleagues (University of Texas Southwestern Medical Center) with the QIDS-SR16 developers.",
        reuse_terms="Free for clinical and research use with attribution to the QIDS developers.",
        reuse_terms_source="IDS/QIDS official website and 2003 publication.",
        scoring_note=(
            "Items map to nine symptom domains; sleep items 1-4, appetite/weight "
            "items 6-9, and psychomotor items 15-16 use the highest item score "
            "in each group. The nine domain scores sum to 0-27. Common bands are "
            "0-5 none, 6-10 mild, 11-15 moderate, 16-20 severe, 21-27 very "
            "severe; this app uses 6 as the follow-up threshold. Item 12 above "
            "0 opens the crisis support banner. This is not a diagnosis."
        ),
        wording_note="Items and anchors follow the 16-item self-report QIDS-SR16 form.",
        license_status="Free for clinical and research use with attribution",
        recall_period="Past 7 days",
        authors="Rush, Trivedi, Ibrahim et al.",
        year="2003",
    ),
    scoring=ScoringSpec(
        kind="domain_max",
        domain_max_groups=(
            ("sleep", (1, 2, 3, 4)),
            ("sad_mood", (5,)),
            ("appetite_weight", (6, 7, 8, 9)),
            ("concentration", (10,)),
            ("self_view", (11,)),
            ("suicidal_ideation", (12,)),
            ("interest", (13,)),
            ("energy", (14,)),
            ("psychomotor", (15, 16)),
        ),
        bands=(
            SeverityBand(0, 5, "None"),
            SeverityBand(6, 10, "Mild"),
            SeverityBand(11, 15, "Moderate"),
            SeverityBand(16, 20, "Severe"),
            SeverityBand(21, 27, "Very severe"),
        ),
    ),
)

_EPDS_OPTIONS = {
    1: freq_options(
        ["As much as I always could", "Not quite so much now", "Definitely not so much now", "Not at all"]
    ),
    2: freq_options(
        ["As much as I ever did", "Rather less than I used to", "Definitely less than I used to", "Hardly at all"]
    ),
    3: freq_options(
        ["No, never", "Not very often", "Yes, some of the time", "Yes, most of the time"]
    ),
    4: freq_options(
        ["No, not at all", "Hardly ever", "Yes, sometimes", "Yes, very often"]
    ),
    5: (
        ResponseOption(3, "Yes, quite a lot"),
        ResponseOption(2, "Yes, sometimes"),
        ResponseOption(1, "No, not much"),
        ResponseOption(0, "No, not at all"),
    ),
    6: freq_options(
        [
            "No, I have been coping as well as ever",
            "No, most of the time I have coped quite well",
            "Yes, sometimes I haven't been coping as well as usual",
            "Yes, most of the time I have not been able to cope at all",
        ]
    ),
    7: freq_options(
        ["No, not at all", "Not very often", "Yes, sometimes", "Yes, most of the time"]
    ),
    8: freq_options(
        ["No, not at all", "Not very often", "Yes, quite often", "Yes, most of the time"]
    ),
    9: freq_options(
        ["No, never", "Only occasionally", "Yes, quite often", "Yes, most of the time"]
    ),
    10: freq_options(
        ["Never", "Hardly ever", "Sometimes", "Yes, quite often"]
    ),
}

_EPDS_ITEMS = [
    "I have been able to laugh and see the funny side of things.",
    "I have looked forward with enjoyment to things.",
    "I have blamed myself unnecessarily when things went wrong.",
    "I have been anxious or worried for no good reason.",
    "I have felt scared or panicky for no very good reason.",
    "Things have been getting on top of me.",
    "I have been so unhappy that I have had difficulty sleeping.",
    "I have felt sad or miserable.",
    "I have been so unhappy that I have been crying.",
    "The thought of harming myself has occurred to me.",
]

_EPDS = make_instrument(
    id="epds",
    short_name="EPDS",
    title="Perinatal depression screen (EPDS)",
    screen_name="Perinatal depression screen",
    home_description="Ten questions about mood and wellbeing during pregnancy or after birth.",
    question_stem="Please choose the response that comes closest to how you have been feeling in the past 7 days.",
    items=_EPDS_ITEMS,
    options=_EPDS_OPTIONS[1],
    question_options=_EPDS_OPTIONS,
    threshold=10,
    max_score=30,
    category="Depression",
    brief_or_full="Brief",
    estimated_minutes=3.0,
    keywords=("depression", "perinatal", "postpartum", "pregnancy", "self-harm", "crying", "sleep"),
    crisis_items=(10,),
    source=source_details(
        instrument_name="Edinburgh Postnatal Depression Scale (EPDS)",
        version="EPDS (Cox, Holden & Sagovsky, 1987)",
        form_citation="Cox JL, Holden JM, Sagovsky R. Detection of postnatal depression: development of the 10-item Edinburgh Postnatal Depression Scale. Br J Psychiatry. 1987;150:782-786.",
        form_url="https://www.rcpsych.ac.uk/",
        validation_citation="Cox JL, Holden JM, Sagovsky R. Detection of postnatal depression: development of the 10-item Edinburgh Postnatal Depression Scale. Br J Psychiatry. 1987;150:782-786.",
        validation_url="https://pubmed.ncbi.nlm.nih.gov/3610434/",
        attribution="Developed by J.L. Cox, J.M. Holden, and R. Sagovsky; copyright Royal College of Psychiatrists.",
        reuse_terms="May be reproduced and used for clinical and research purposes with attribution to the authors and the Royal College of Psychiatrists.",
        reuse_terms_source="Royal College of Psychiatrists EPDS user notes.",
        scoring_note=(
            "Each item is scored 0-3 and summed to 0-30. A score of 10 or "
            "higher is a common follow-up threshold; 13 or higher is sometimes "
            "used for a higher score range. Item 10 above 0 opens the crisis "
            "support banner. This is not a diagnosis."
        ),
        wording_note="Items and response anchors follow the published 10-item EPDS form.",
        license_status="Free for clinical and research use with attribution (Royal College of Psychiatrists)",
        recall_period="Past 7 days",
        authors="Cox, Holden, Sagovsky",
        year="1987",
    ),
    scoring=ScoringSpec(
        kind="sum",
        bands=(
            SeverityBand(0, 9, "Below threshold"),
            SeverityBand(10, 12, "At or above threshold"),
            SeverityBand(13, 30, "Higher score range"),
        ),
    ),
)

_MDQ_ITEMS = [
    "Has there ever been a period of time when you were not your usual self and you felt so good or so hyper that other people thought you were not your normal self or you were so hyper that you got into trouble?",
    "Has there ever been a period of time when you were not your usual self and you were so irritable that you shouted at people or started fights or arguments?",
    "Has there ever been a period of time when you were not your usual self and you felt much more self-confident than usual?",
    "Has there ever been a period of time when you were not your usual self and you got much less sleep than usual and found you didn't really miss it?",
    "Has there ever been a period of time when you were not your usual self and you were much more talkative or spoke much faster than usual?",
    "Has there ever been a period of time when you were not your usual self and thoughts raced through your head or you couldn't slow your mind down?",
    "Has there ever been a period of time when you were not your usual self and you were so easily distracted by things around you that you had trouble concentrating or staying on track?",
    "Has there ever been a period of time when you were not your usual self and you had much more energy than usual?",
    "Has there ever been a period of time when you were not your usual self and you were much more active or did many more things than usual?",
    "Has there ever been a period of time when you were not your usual self and you were much more social or outgoing than usual, for example, you telephoned friends in the middle of the night?",
    "Has there ever been a period of time when you were not your usual self and you were much more interested in sex than usual?",
    "Has there ever been a period of time when you were not your usual self and you did things that were unusual for you or that other people might have thought were excessive, foolish, or risky?",
    "Has there ever been a period of time when you were not your usual self and spending money got you or your family into trouble?",
    "If you checked YES to more than one of the above, have several of these ever happened during the same period of time?",
    "How much of a problem did any of these cause you — like being unable to work; having family, money or legal troubles; getting into arguments or fights?",
]
_MDQ_OPTIONS = {
    14: YES_NO,
    15: freq_options(["No problem", "Minor problem", "Moderate problem", "Serious problem"]),
}

_MDQ = make_instrument(
    id="mdq",
    short_name="MDQ",
    title="Bipolar symptom screen (MDQ)",
    screen_name="Bipolar symptom screen",
    home_description="Thirteen yes/no symptom questions plus co-occurrence and impairment checks.",
    question_stem="For items 1-13, select Yes or No for whether this has ever happened; then complete items 14-15.",
    items=_MDQ_ITEMS,
    options=YES_NO,
    question_options=_MDQ_OPTIONS,
    scored_numbers=tuple(range(1, 14)),
    threshold=1,
    max_score=13,
    category="Bipolar",
    brief_or_full="Brief",
    estimated_minutes=4.0,
    keywords=("bipolar", "mania", "hypomania", "mood", "sleep", "energy", "impulsivity"),
    source=source_details(
        instrument_name="Mood Disorder Questionnaire (MDQ)",
        version="MDQ (Hirschfeld et al., 2000)",
        form_citation="Hirschfeld RMA, Williams JBW, Spitzer RL, et al. Development and validation of a screening instrument for bipolar spectrum disorder: the Mood Disorder Questionnaire. Am J Psychiatry. 2000;157(11):1873-1875.",
        form_url="https://www.dbsalliance.org/",
        validation_citation="Hirschfeld RMA, Williams JBW, Spitzer RL, et al. Development and validation of a screening instrument for bipolar spectrum disorder: the Mood Disorder Questionnaire. Am J Psychiatry. 2000;157(11):1873-1875.",
        validation_url="https://pubmed.ncbi.nlm.nih.gov/11058490/",
        attribution="Developed by Robert M.A. Hirschfeld, Janet B.W. Williams, Robert L. Spitzer, and colleagues.",
        reuse_terms="Free to use for clinical, research, and educational purposes with attribution to the authors.",
        reuse_terms_source="MDQ publication and Depression and Bipolar Support Alliance materials.",
        scoring_note=(
            "The screen is positive only when at least 7 of items 1-13 are Yes, "
            "item 14 confirms co-occurrence, and item 15 impairment is at least "
            "moderate. The score display counts Yes answers in items 1-13. "
            "This screen does not diagnose bipolar disorder."
        ),
        wording_note="Items follow the published 15-question MDQ form.",
        license_status="Free for clinical and research use with attribution",
        recall_period="Lifetime",
        authors="Hirschfeld, Williams, Spitzer et al.",
        year="2000",
    ),
    scoring=ScoringSpec(
        kind="compound",
        compound=CompoundSpec(
            yes_count_items=tuple(range(1, 14)),
            min_yes_count=7,
            cooccurrence_item=14,
            impairment_item=15,
            impairment_min=2,
        ),
    ),
)

INSTRUMENTS: tuple[Instrument, ...] = (
    _PHQ4,
    _PHQ8,
    _PHQ9,
    _CESD,
    _GDS15,
    _QIDS,
    _EPDS,
    _MDQ,
)

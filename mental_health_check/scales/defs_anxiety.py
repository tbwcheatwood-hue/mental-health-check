"""Anxiety, panic, somatic, OCD, and eating-disorder screening instruments."""

from __future__ import annotations

from .builders import (
    FREQ_0_3,
    YES_NO,
    freq_options,
    make_instrument,
    options_with_scores,
    source_details,
)
from .schema import (
    BranchSpec,
    CompoundSpec,
    Instrument,
    ResponseOption,
    ScoringSpec,
    SeverityBand,
    SubscaleSpec,
)

_GAD7 = make_instrument(
    id="gad7",
    short_name="GAD-7",
    screen_name="Anxiety screen",
    title="Anxiety screen (GAD-7)",
    home_description=(
        "Seven questions about worry and anxiety over the last 2 weeks, plus "
        "an optional difficulty question."
    ),
    question_stem=(
        "Over the last 2 weeks, how often have you been bothered by the "
        "following problems?"
    ),
    items=[
        "Feeling nervous, anxious, or on edge",
        "Not being able to stop or control worrying",
        "Worrying too much about different things",
        "Trouble relaxing",
        "Being so restless that it is hard to sit still",
        "Becoming easily annoyed or irritable",
        "Feeling afraid, as if something awful might happen",
        (
            "If you checked any problems, how difficult have these problems "
            "made it for you to do your work, take care of things at home, or "
            "get along with other people?"
        ),
    ],
    options=FREQ_0_3,
    question_options={
        8: (
            ResponseOption(0, "Not difficult at all"),
            ResponseOption(1, "Somewhat difficult"),
            ResponseOption(2, "Very difficult"),
            ResponseOption(3, "Extremely difficult"),
        )
    },
    scored_numbers=range(1, 8),
    optional_numbers=(8,),
    threshold=10,
    max_score=21,
    scoring=ScoringSpec(
        kind="sum",
        bands=(
            SeverityBand(0, 4, "Minimal"),
            SeverityBand(5, 9, "Mild"),
            SeverityBand(10, 14, "Moderate"),
            SeverityBand(15, 21, "Severe"),
        ),
    ),
    source=source_details(
        instrument_name="Generalised Anxiety Disorder Scale – 7 items (GAD-7)",
        version="GAD-7 English form (PHQ Screeners / Pfizer release)",
        form_citation=(
            "Kroenke K, Spitzer RL, Williams JBW, Löwe B. GAD-7 form, "
            "PHQ Screeners (Pfizer)."
        ),
        form_url="https://www.phqscreeners.com/sites/g/files/g10060481/files/2017-11/GAD-7_English.pdf",
        validation_citation=(
            "Spitzer RL, Kroenke K, Williams JBW, Löwe B. A brief measure for "
            "assessing generalized anxiety disorder: the GAD-7. Arch Intern "
            "Med. 2006;166(10):1092-1097."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/16717171/",
        attribution=(
            "Developed by Drs. Robert L. Spitzer, Kurt Kroenke, Janet B.W. "
            "Williams and Bernd Löwe, with an educational grant from Pfizer Inc."
        ),
        reuse_terms=(
            "No permission required to reproduce, translate, display or "
            "distribute."
        ),
        reuse_terms_source="PHQ Screeners terms of use, https://www.phqscreeners.com/",
        scoring_note=(
            "Add items 1-7 (each 0-3) for a total from 0 to 21. Cutoffs are "
            "commonly shown as 5, 10 and 15. Item 8 records functional "
            "difficulty and is not added to the score."
        ),
        wording_note=(
            "Standard two-week GAD-7 stem and seven items; response choices "
            "are Not at all, Several days, More than half the days, and Nearly "
            "every day. Item 8 uses the standard difficulty choices."
        ),
        license_status="Public domain / free to reproduce (Pfizer release, PHQ Screeners)",
        recall_period="Past 2 weeks",
        authors="Spitzer, Kroenke, Williams, Löwe",
        year="2006",
    ),
    category="Anxiety & Panic",
    keywords=("anxiety", "worry", "panic", "nervous", "restless", "fear", "gad"),
    estimated_minutes=2.0,
    brief_or_full="Full",
    about=(
        "The GAD-7 is a seven-item self-report screen for generalised anxiety "
        "symptoms and is a screening aid, not a diagnosis. It does not assess "
        "immediate safety. Item 8 records how much difficulty the problems "
        "caused and does not change the score."
    ),
)

_PD_GATE = [
    "In the last 4 weeks, have you had an anxiety attack — suddenly feeling fear or panic?",
    "Has this ever happened before?",
    "Do some of these attacks come suddenly out of the blue — that is, in situations where you don't expect to be nervous or uncomfortable?",
    "Do these attacks bother you a lot or are you worried about having another attack?",
]
_PD_SYMPTOMS = [
    "Shortness of breath",
    "Heart pounding or racing",
    "Chest pain or discomfort",
    "Sweating",
    "Feeling faint, dizzy, or lightheaded",
    "Feeling that you are choking or smothering",
    "Trembling or shaking",
    "Numbness or tingling",
    "Feeling hot or having hot flashes or chills",
    "Nausea, upset stomach, or diarrhea",
    "Fear of dying",
]

_PHQ_PD = make_instrument(
    id="phq_pd",
    short_name="PHQ-PD",
    screen_name="Panic screen",
    title="Panic screen (PHQ Panic Module)",
    home_description=(
        "Four gate questions about panic attacks, followed by 11 somatic "
        "symptoms only when item 1 is positive."
    ),
    question_stem=(
        "Answer Yes or No to each question about panic attacks in the last 4 "
        "weeks. If you have not had an anxiety attack, answer No to question 1."
    ),
    items=_PD_GATE + _PD_SYMPTOMS,
    options=YES_NO,
    scored_numbers=range(5, 16),
    threshold=4,
    max_score=11,
    scoring=ScoringSpec(
        kind="sum",
        branch=BranchSpec(gate_question=1, stop_value=0, downstream=tuple(range(2, 16))),
        compound=CompoundSpec(
            require_all_positive=(2, 3, 4),
            cluster_min_counts=(("somatic symptoms", tuple(range(5, 16)), 4),),
        ),
    ),
    source=source_details(
        instrument_name="Primary Care Evaluation of Mental Disorders (PRIME-MD) Panic Module / PHQ Panic Module",
        version="PHQ Panic Module (Pfizer public-domain release)",
        form_citation=(
            "Spitzer RL, Williams JBW, Kroenke K, et al. PRIME-MD panic "
            "module; PHQ Screeners release."
        ),
        form_url="https://www.phqscreeners.com/",
        validation_citation=(
            "Spitzer RL, Williams JBW, Kroenke K, et al. Utility of a new "
            "procedure for diagnosing mental disorders in primary care: the "
            "PRIME-MD 1000 study. JAMA. 1994;272(22):1749-1756."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/7966923/",
        attribution="Developed by Drs. Robert L. Spitzer, Janet B.W. Williams, Kurt Kroenke and colleagues, with an educational grant from Pfizer Inc.",
        reuse_terms="No permission required to reproduce, translate, display or distribute.",
        reuse_terms_source="PHQ Screeners terms of use, https://www.phqscreeners.com/",
        scoring_note=(
            "Item 1 is a screening gate. If it is answered No, items 2-15 are "
            "skipped and the score is 0. If item 1 is Yes, answer items 2-4 "
            "and the 11 somatic symptom items 5-15. The screen is positive "
            "only when items 2, 3, and 4 are all Yes and at least 4 of the 11 "
            "symptoms are Yes."
        ),
        wording_note=(
            "Standard PHQ panic module: the four attack gate questions and "
            "the 11 somatic symptom labels from the public-domain PHQ form."
        ),
        license_status="Public domain / free to reproduce (Pfizer release, PHQ Screeners)",
        recall_period="Past 4 weeks",
        authors="Spitzer, Williams, Kroenke et al.",
        year="1994",
    ),
    category="Anxiety & Panic",
    keywords=("panic", "anxiety", "attack", "palpitations", "breath", "somatic"),
    estimated_minutes=2.5,
    brief_or_full="Full",
)

_PHQ15_ITEMS = [
    "Stomach pain",
    "Back pain",
    "Pain in your arms, legs, or joints (knees, hips, etc.)",
    "Menstrual cramps or other problems with your periods",
    "Headaches",
    "Chest pain",
    "Dizziness",
    "Fainting spells",
    "Feeling your heart pound or race",
    "Shortness of breath",
    "Pain or problems during sexual intercourse",
    "Constipation, loose bowels, or diarrhea",
    "Nausea, gas, or indigestion",
    "Feeling tired or having low energy",
    "Trouble sleeping",
]

_PHQ15 = make_instrument(
    id="phq15",
    short_name="PHQ-15",
    screen_name="Somatic symptom screen",
    title="Somatic symptom screen (PHQ-15)",
    home_description=(
        "Fifteen physical symptoms rated over the past 4 weeks."
    ),
    question_stem=(
        "During the last 4 weeks, how much have you been bothered by any of "
        "the following problems?"
    ),
    items=_PHQ15_ITEMS,
    options=(
        ResponseOption(0, "Not bothered at all"),
        ResponseOption(1, "Bothered a little"),
        ResponseOption(2, "Bothered a lot"),
    ),
    question_options={
        4: (
            ResponseOption(0, "Not bothered at all"),
            ResponseOption(1, "Bothered a little"),
            ResponseOption(2, "Bothered a lot"),
            ResponseOption(3, "Does not apply", 0),
        ),
    },
    threshold=10,
    max_score=30,
    scoring=ScoringSpec(
        kind="sum",
        bands=(
            SeverityBand(0, 4, "Minimal"),
            SeverityBand(5, 9, "Low"),
            SeverityBand(10, 14, "Medium"),
            SeverityBand(15, 30, "High"),
        ),
    ),
    source=source_details(
        instrument_name="Patient Health Questionnaire-15 (PHQ-15)",
        version="PHQ-15 Pfizer public-domain release",
        form_citation="Kroenke K, Spitzer RL, Williams JBW. Patient Health Questionnaire-15: Physical Symptoms. PHQ Screeners.",
        form_url="https://www.phqscreeners.com/",
        validation_citation=(
            "Kroenke K, Spitzer RL, Williams JBW. The PHQ-15: validity of a "
            "new measure for evaluating the severity of somatic symptoms. "
            "Psychosom Med. 2002;64(2):258-266."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/11890452/",
        attribution="Developed by Drs. Robert L. Spitzer, Janet B.W. Williams, Kurt Kroenke and colleagues, with an educational grant from Pfizer Inc.",
        reuse_terms="No permission required to reproduce, translate, display or distribute.",
        reuse_terms_source="PHQ Screeners terms of use, https://www.phqscreeners.com/",
        scoring_note=(
            "Each item is scored 0 (Not bothered at all), 1 (Bothered a "
            "little), or 2 (Bothered a lot). Add all 15 items for a total from "
            "0 to 30. A score of 10 or higher is at or above the follow-up "
            "threshold."
        ),
        wording_note="Standard PHQ-15 physical symptom list and three response labels.",
        license_status="Public domain / free to reproduce (Pfizer release, PHQ Screeners)",
        recall_period="Past 4 weeks",
        authors="Kroenke, Spitzer, Williams",
        year="2002",
    ),
    category="Eating & Somatic",
    keywords=("somatic", "physical", "pain", "headache", "stomach", "sleep", "fatigue"),
    estimated_minutes=3.0,
    brief_or_full="Full",
)

_SSS8_ITEMS = [
    "Stomach or bowel problems",
    "Back pain",
    "Pain in your arms, legs, or joints",
    "Headaches",
    "Chest pain or shortness of breath",
    "Dizziness",
    "Feeling tired or having low energy",
    "Trouble sleeping",
]

_SSS8 = make_instrument(
    id="sss8",
    short_name="SSS-8",
    screen_name="Somatic burden screen",
    title="Somatic burden screen (SSS-8)",
    home_description=(
        "Eight physical symptom items rated over the past 7 days."
    ),
    question_stem=(
        "During the past 7 days, how much have you been bothered by any of "
        "the following problems?"
    ),
    items=_SSS8_ITEMS,
    options=(
        ResponseOption(0, "Not at all"),
        ResponseOption(1, "A little bit"),
        ResponseOption(2, "Somewhat"),
        ResponseOption(3, "Quite a bit"),
        ResponseOption(4, "Very much"),
    ),
    threshold=12,
    max_score=32,
    scoring=ScoringSpec(
        kind="sum",
        bands=(
            SeverityBand(0, 3, "Minimal"),
            SeverityBand(4, 7, "Low"),
            SeverityBand(8, 11, "Medium"),
            SeverityBand(12, 15, "High"),
            SeverityBand(16, 32, "Very high"),
        ),
    ),
    source=source_details(
        instrument_name="Somatic Symptom Scale-8 (SSS-8)",
        version="SSS-8 English form (Gierk et al., 2014)",
        form_citation=(
            "Gierk B, Kohlmann S, Kroenke K, et al. Somatic Symptom Scale-8 "
            "(SSS-8) English form."
        ),
        form_url="https://www.phqscreeners.com/",
        validation_citation=(
            "Gierk B, Kohlmann S, Kroenke K, Spangenberg L, Zenger M, Brähler "
            "E, Löwe B. The Somatic Symptom Scale-8 (SSS-8): a brief measure "
            "of somatic symptom burden. JAMA Intern Med. 2014;174(3):399-407."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/24276929/",
        attribution="Developed by Gierk, Kohlmann, Kroenke, Spangenberg, Zenger, Brähler and Löwe.",
        reuse_terms="Free to use in clinical and research practice with attribution to the authors and source.",
        reuse_terms_source="SSS-8 publication and form attribution notice.",
        scoring_note=(
            "Each item is scored 0 to 4 over the past 7 days; sums range 0-32. "
            "The 12-15 band is high and 16 or higher is very high; this app "
            "uses 12 as the follow-up threshold."
        ),
        wording_note="Standard eight-item SSS-8 symptom list with five response labels.",
        license_status="Free to use with attribution (clinical and research use)",
        recall_period="Past 7 days",
        authors="Gierk, Kohlmann, Kroenke et al.",
        year="2014",
    ),
    category="Eating & Somatic",
    keywords=("somatic", "physical", "pain", "sleep", "fatigue", "dizziness", "sss"),
    estimated_minutes=1.5,
    brief_or_full="Brief",
)

_MINI_SPIN_ITEMS = [
    "Fear of embarrassment causes me to avoid doing things or speaking to people",
    "I avoid activities in which I am the center of attention",
    "Being embarrassed or looking stupid are among my worst fears",
]

_MINI_SPIN = make_instrument(
    id="mini_spin",
    short_name="Mini-SPIN",
    screen_name="Social anxiety screen",
    title="Social anxiety screen (Mini-SPIN)",
    home_description=(
        "Three questions about social anxiety and avoidance over the past week."
    ),
    question_stem=(
        "For each statement, indicate how much it has been true for you in the past week."
    ),
    items=_MINI_SPIN_ITEMS,
    options=(
        ResponseOption(0, "Not at all"),
        ResponseOption(1, "A little bit"),
        ResponseOption(2, "Somewhat"),
        ResponseOption(3, "Very much"),
        ResponseOption(4, "Extremely"),
    ),
    threshold=6,
    max_score=12,
    scoring=ScoringSpec(
        kind="sum",
        bands=(
            SeverityBand(0, 5, "Below threshold"),
            SeverityBand(6, 12, "At or above threshold"),
        ),
    ),
    source=source_details(
        instrument_name="Mini-Social Phobia Inventory (Mini-SPIN)",
        version="Mini-SPIN 3-item brief screen (Connor et al., 2001)",
        form_citation=(
            "Connor KM, Kobak KA, Churchill LE, Katzelnick D, Davidson JRT. "
            "Mini-SPIN, brief screening assessment form."
        ),
        form_url="https://bpb-us-w2.wpmucdn.com/voices.uchicago.edu/dist/9/2662/files/2025/02/Mini-SPIN.pdf",
        validation_citation=(
            "Connor KM, Kobak KA, Churchill LE, Katzelnick D, Davidson JRT. "
            "Mini-SPIN: a brief screening assessment for generalized social "
            "anxiety disorder. Depress Anxiety. 2001;14(2):137-140."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/11568974/",
        attribution="Developed by Connor, Kobak, Churchill, Katzelnick and Davidson; copyright retained by the authors.",
        reuse_terms=(
            "Free for clinical, research and educational use with attribution "
            "to the authors; copyright retained by the authors."
        ),
        reuse_terms_source="Mini-SPIN form and publication attribution notice.",
        scoring_note=(
            "Each item is scored 0-4; add the three items for a total from 0 "
            "to 12. A score of 6 or higher is at or above the follow-up threshold."
        ),
        wording_note="Standard three Mini-SPIN items and five response labels.",
        license_status="Free to use with attribution (copyright retained by authors)",
        recall_period="Past week",
        authors="Connor, Kobak, Churchill, Katzelnick, Davidson",
        year="2001",
    ),
    category="Anxiety & Panic",
    keywords=("social anxiety", "avoidance", "embarrassment", "fear", "social"),
    estimated_minutes=1.0,
    brief_or_full="Brief",
)

_OCIR_ITEMS = [
    "I have saved up so many things that they get in the way.",
    "I check things more often than necessary.",
    "I get upset if objects are not arranged properly.",
    "I feel compelled to count while I am doing things.",
    "I find it difficult to touch an object when I know it has been touched by strangers or certain people.",
    "I find it difficult to control my own thoughts.",
    "I collect things I don't need.",
    "I repeatedly check doors, windows, drawers, etc.",
    "I get upset if others change the way I have arranged things.",
    "I feel I have to repeat certain numbers.",
    "I sometimes have to wash or clean myself simply because I feel contaminated.",
    "I am upset by unpleasant thoughts that come into my mind against my will.",
    "I avoid throwing things away because I am afraid I might need them later.",
    "I repeatedly check gas and water taps and light switches after turning them off.",
    "I need things to be arranged in a particular order.",
    "I feel that there are good and bad numbers.",
    "I wash my hands more often and longer than necessary.",
    "I frequently get nasty thoughts and have difficulty in getting rid of them.",
]

_OCIR_SUBSCALES = (
    SubscaleSpec("washing", "Washing", (5, 11, 17)),
    SubscaleSpec("checking", "Checking", (2, 8, 14)),
    SubscaleSpec("ordering", "Ordering", (3, 9, 15)),
    SubscaleSpec("obsessing", "Obsessing", (6, 12, 18)),
    SubscaleSpec("hoarding", "Hoarding", (1, 7, 13)),
    SubscaleSpec("neutralizing", "Neutralizing", (4, 10, 16)),
)

_OCIR = make_instrument(
    id="oci_r",
    short_name="OCI-R",
    screen_name="OCD symptom screen",
    title="OCD symptom screen (OCI-R)",
    home_description=(
        "Eighteen questions about obsessive-compulsive distress over the past month."
    ),
    question_stem=(
        "The following statements refer to experiences that many people have "
        "in their everyday lives. How much has that experience distressed or "
        "bothered you during the past month?"
    ),
    items=_OCIR_ITEMS,
    options=(
        ResponseOption(0, "Not at all"),
        ResponseOption(1, "A little"),
        ResponseOption(2, "Moderately"),
        ResponseOption(3, "A lot"),
        ResponseOption(4, "Extremely"),
    ),
    threshold=21,
    max_score=72,
    scoring=ScoringSpec(kind="sum", subscales=_OCIR_SUBSCALES),
    source=source_details(
        instrument_name="Obsessive-Compulsive Inventory-Revised (OCI-R)",
        version="OCI-R (Foa et al., 2002), 18-item form",
        form_citation="Foa EB, Huppert JD, Leiberg S, et al. Obsessive-Compulsive Inventory-Revised (OCI-R) form.",
        form_url="https://pcl.psychiatry.uw.edu/wp-content/uploads/2025/04/OCI-R-Scale-and-Manual.pdf",
        validation_citation=(
            "Foa EB, Huppert JD, Leiberg S, Langner R, Kichic R, Hajcak G, "
            "Salkovskis PM. The Obsessive-Compulsive Inventory: development "
            "and validation of a short version. Psychol Assess. 2002;14(4):485-496."
        ),
        validation_url="https://doi.org/10.1037/1040-3590.14.4.485",
        attribution="Developed by Edna B. Foa and colleagues (2002); copyright by Edna B. Foa 2002.",
        reuse_terms=(
            "Free for clinical, research and educational use with attribution "
            "to the authors; copyright retained by Edna B. Foa."
        ),
        reuse_terms_source="OCI-R form copyright notice, University of Washington scale resource.",
        scoring_note=(
            "Each item is scored 0-4. Add all 18 items for a total from 0 to "
            "72; six three-item subscales are also shown. A total of 21 or "
            "higher is used as the follow-up threshold."
        ),
        wording_note=(
            "Standard 18 OCI-R statements and five response labels; the six "
            "subscales follow the published item grouping."
        ),
        license_status="Free to use with attribution (copyright retained by Edna B. Foa)",
        recall_period="Past month",
        authors="Foa, Huppert, Leiberg et al.",
        year="2002",
    ),
    category="OCD & Personality",
    keywords=("ocd", "obsessions", "compulsions", "washing", "checking", "hoarding", "ordering"),
    estimated_minutes=4.0,
    brief_or_full="Full",
)

_SCOFF_ITEMS = [
    "Do you make yourself sick because you feel uncomfortably full?",
    "Do you worry that you have lost control over how much you eat?",
    "Have you recently lost more than one stone (14 lb) in a 3-month period?",
    "Do you believe yourself to be fat when others say you are too thin?",
    "Would you say that food dominates your life?",
]

_SCOFF = make_instrument(
    id="scoff",
    short_name="SCOFF",
    screen_name="Eating concern screen",
    title="Eating concern screen (SCOFF)",
    home_description=(
        "Five yes/no questions about eating behaviour and weight concerns."
    ),
    question_stem="Please answer Yes or No to each question.",
    items=_SCOFF_ITEMS,
    options=YES_NO,
    threshold=2,
    max_score=5,
    scoring=ScoringSpec(
        kind="sum",
        bands=(
            SeverityBand(0, 1, "Below threshold"),
            SeverityBand(2, 5, "At or above threshold"),
        ),
    ),
    source=source_details(
        instrument_name="SCOFF Questionnaire",
        version="SCOFF five-question screen (Morgan et al., 1999)",
        form_citation=(
            "Morgan JF, Reid F, Lacey JH. The SCOFF questionnaire: assessment "
            "of a new screening tool for eating disorders. BMJ. 1999;319:1467."
        ),
        form_url="https://www.bmj.com/content/319/7223/1467",
        validation_citation=(
            "Morgan JF, Reid F, Lacey JH. The SCOFF questionnaire: assessment "
            "of a new screening tool for eating disorders. BMJ. "
            "1999;319(7223):1467-1468."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/10582927/",
        attribution="Developed by Morgan, Reid and Lacey (1999); published in BMJ.",
        reuse_terms="Free to reproduce for clinical and research screening with attribution to the authors and BMJ.",
        reuse_terms_source="SCOFF publication and open screening form notices.",
        scoring_note=(
            "Each Yes is one point and No is zero. Scores range 0-5. Two or "
            "more Yes answers is at or above the follow-up threshold."
        ),
        wording_note="Standard SCOFF five questions with Yes/No responses.",
        license_status="Free to reproduce with attribution",
        recall_period="Current / recent, including the past 3 months for weight loss",
        authors="Morgan, Reid, Lacey",
        year="1999",
    ),
    category="Eating & Somatic",
    keywords=("eating", "food", "weight", "body", "purging", "scoff"),
    estimated_minutes=1.0,
    brief_or_full="Brief",
)

_EAT26_OPTIONS = options_with_scores(
    (
        (0, "Never", 0),
        (1, "Rarely", 0),
        (2, "Sometimes", 0),
        (3, "Often", 1),
        (4, "Usually", 2),
        (5, "Always", 3),
    )
)

_EAT26_ITEMS = [
    "Am terrified about being overweight.",
    "Avoid eating when I am hungry.",
    "Find myself preoccupied with food.",
    "Have gone on eating binges where I feel that I may not be able to stop.",
    "Cut my food into small pieces.",
    "Aware of the calorie content of foods that I eat.",
    "Particularly avoid food with a high carbohydrate content (i.e. bread, rice, potatoes, etc.)",
    "Feel that others would prefer if I ate more.",
    "Vomit after I have eaten.",
    "Feel extremely guilty after eating.",
    "Am preoccupied with a desire to be thinner.",
    "Think about burning up calories when I exercise.",
    "Other people think that I am too thin.",
    "Am preoccupied with the thought of having fat on my body.",
    "Take longer than others to eat my meals.",
    "Avoid foods with sugar in them.",
    "Eat diet foods.",
    "Feel that food controls my life.",
    "Display self-control around food.",
    "Feel that others pressure me to eat.",
    "Give too much time and thought to food.",
    "Feel uncomfortable after eating sweets.",
    "Engage in dieting behavior.",
    "Like my stomach to be empty.",
    "Have the impulse to vomit after meals.",
    "Enjoy trying new rich foods.",
]

_EAT26 = make_instrument(
    id="eat26",
    short_name="EAT-26",
    screen_name="Eating attitude screen",
    title="Eating attitude screen (EAT-26)",
    home_description=(
        "Twenty-six questions about eating attitudes and behaviours, with "
        "weighted responses and one reverse-scored item."
    ),
    question_stem=(
        "Please choose the response that best describes how often each "
        "statement applies to you."
    ),
    items=_EAT26_ITEMS,
    options=_EAT26_OPTIONS,
    threshold=20,
    max_score=78,
    scoring=ScoringSpec(kind="sum", reverse_items=(26,)),
    source=source_details(
        instrument_name="Eating Attitudes Test-26 (EAT-26)",
        version="EAT-26 (Garner et al., 1982), standard 26-item form",
        form_citation="Garner DM, Olmsted MP, Bohr Y, Garfinkel PE. Eating Attitudes Test (EAT-26).",
        form_url="https://www.eat-26.com/eat-26",
        validation_citation=(
            "Garner DM, Olmsted MP, Bohr Y, Garfinkel PE. The Eating Attitudes "
            "Test: psychometric features and clinical correlates. Psychol "
            "Med. 1982;12(4):871-878."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/6961471/",
        attribution="Developed by David M. Garner and colleagues (1982); copyright retained by the authors.",
        reuse_terms=(
            "Free for non-commercial clinical, research and educational use "
            "with attribution to the authors; copyright retained by the authors."
        ),
        reuse_terms_source="EAT-26 form and publication attribution notice.",
        scoring_note=(
            "Items use weighted scores 0, 0, 0, 1, 2, 3 for Never through "
            "Always; item 26 is reverse-scored. The total ranges from 0 to 78 "
            "and 20 or higher is at or above the follow-up threshold."
        ),
        wording_note="Standard 26 EAT-26 statements and six response labels.",
        license_status="Free for non-commercial use with attribution (copyright retained by authors)",
        recall_period="Current eating attitudes and behaviours",
        authors="Garner, Olmsted, Bohr, Garfinkel",
        year="1982",
    ),
    category="Eating & Somatic",
    keywords=("eating", "dieting", "weight", "body", "bingeing", "purging", "eat26"),
    estimated_minutes=5.0,
    brief_or_full="Full",
)

INSTRUMENTS: tuple[Instrument, ...] = (
    _GAD7,
    _PHQ_PD,
    _PHQ15,
    _SSS8,
    _MINI_SPIN,
    _OCIR,
    _SCOFF,
    _EAT26,
)

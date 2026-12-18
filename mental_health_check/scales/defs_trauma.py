"""Trauma, bipolar, dissociation, distress, well-being and functioning scales."""

from __future__ import annotations

from .builders import (
    YES_NO,
    freq_options,
    make_instrument,
    options_with_scores,
    source_details,
)
from .schema import (
    BranchSpec,
    CompoundSpec,
    EscalationLink,
    Instrument,
    ResponseOption,
    ScoringSpec,
    SeverityBand,
    SubscaleSpec,
)

_FREQ_0_4 = freq_options(
    ("Not at all", "A little bit", "Moderately", "Quite a bit", "Extremely")
)

_PC_PTSD5 = make_instrument(
    id="pc_ptsd5",
    short_name="PC-PTSD-5",
    title="Trauma screen (PC-PTSD-5)",
    screen_name="Trauma & PTSD screen",
    home_description="A trauma exposure gate plus five past-month PTSD screening items.",
    question_stem=(
        "Sometimes things happen to people that are unusually or especially "
        "frightening, horrible, or upsetting. Please answer the following."
    ),
    items=(
        "Have you ever experienced or witnessed or had to deal with an "
        "unusually or especially frightening, horrible, or upsetting traumatic "
        "event? (for example, a serious accident, physical or sexual assault, "
        "combat, or the sudden death of a loved one)",
        "In the past month, have you had nightmares about the event(s) or "
        "thought about the event(s) when you did not want to?",
        "In the past month, have you tried hard not to think about the "
        "event(s) or went out of your way to avoid situations that reminded "
        "you of the event(s)?",
        "In the past month, have you been constantly on guard, watchful, or "
        "easily startled?",
        "In the past month, have you felt numb or detached from people, "
        "activities, or your surroundings?",
        "In the past month, have you felt guilty or unable to stop blaming "
        "yourself or others for the event(s) or any problems the event(s) may "
        "have caused?",
    ),
    options=YES_NO,
    threshold=3,
    max_score=5,
    source=source_details(
        instrument_name="Primary Care PTSD Screen for DSM-5 (PC-PTSD-5)",
        version="PC-PTSD-5 (Prins et al., 2016)",
        form_citation=(
            "U.S. Department of Veterans Affairs, National Center for PTSD. "
            "Primary Care PTSD Screen for DSM-5 (PC-PTSD-5)."
        ),
        form_url="https://www.ptsd.va.gov/professional/assessment/screens/pc-ptsd.asp",
        validation_citation=(
            "Prins A, Bovin MJ, Smolenski DJ, et al. The Primary Care PTSD "
            "Screen for DSM-5 (PC-PTSD-5): Development and Evaluation Within "
            "a Veteran Affairs Primary Care Setting. J Gen Intern Med. "
            "2016;31(10):1206-1211."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/26580295/",
        attribution="Developed by the U.S. Department of Veterans Affairs National Center for PTSD.",
        reuse_terms="Public-domain U.S. Government instrument; free to reproduce with attribution.",
        reuse_terms_source="U.S. Department of Veterans Affairs National Center for PTSD.",
        scoring_note=(
            "Item 1 is a trauma exposure gate. If item 1 is No, the screen stops "
            "and scores 0. If item 1 is Yes, count Yes answers on items 2-6 "
            "from 0 to 5; 3 or higher is the follow-up threshold."
        ),
        wording_note="Public VA PC-PTSD-5 wording; item 1 is the exposure gate.",
        license_status="Public domain (U.S. Government work)",
        recall_period="Past month (items 2-6); lifetime exposure gate",
        authors="Prins, Bovin, Smolenski, et al.",
        year="2016",
    ),
    category="Trauma & PTSD",
    scoring=ScoringSpec(
        kind="sum",
        branch=BranchSpec(gate_question=1, stop_value=0, downstream=(2, 3, 4, 5, 6)),
    ),
    scored_numbers=(2, 3, 4, 5, 6),
    escalations=(EscalationLink("pcl5", "Continue to PCL-5 →"),),
    keywords=("trauma", "ptsd", "nightmares", "avoidance", "startle", "triage"),
    estimated_minutes=1.5,
    brief_or_full="Brief",
)

_PCL5 = make_instrument(
    id="pcl5",
    short_name="PCL-5",
    title="PTSD checklist (PCL-5)",
    screen_name="Trauma & PTSD screen",
    home_description="Twenty past-month PTSD symptom items with cluster scoring.",
    question_stem=(
        "Below is a list of problems that people sometimes have in response to "
        "a very stressful experience. Please read each problem carefully and "
        "select how much you have been bothered by that problem in the past month."
    ),
    items=(
        "Repeated, disturbing, and unwanted memories of the stressful experience?",
        "Repeated, disturbing dreams of the stressful experience?",
        "Suddenly feeling or acting as if the stressful experience were actually happening again (as if you were actually back there reliving it)?",
        "Feeling very upset when something reminded you of the stressful experience?",
        "Having strong physical reactions when something reminded you of the stressful experience (for example, heart pounding, trouble breathing, sweating)?",
        "Avoiding memories, thoughts, or feelings related to the stressful experience?",
        "Avoiding external reminders of the stressful experience (for example, people, places, conversations, activities, objects, or situations)?",
        "Trouble remembering important parts of the stressful experience?",
        "Having strong negative beliefs about yourself, other people, or the world (for example, having thoughts such as: I am bad, there is something seriously wrong with me, no one can be trusted, the world is completely dangerous)?",
        "Blaming yourself or someone else for the stressful experience or what happened after it?",
        "Having strong negative feelings such as fear, horror, anger, guilt, or shame?",
        "Loss of interest in activities that you used to enjoy?",
        "Feeling distant or cut off from other people?",
        "Feeling emotionally numb or unable to experience positive feelings?",
        "Taking too many risks or doing things that could cause you harm?",
        "Being superalert or watchful or on guard?",
        "Feeling jumpy or easily startled?",
        "Having difficulty concentrating?",
        "Trouble falling or staying asleep?",
        "Feeling irritable or aggressive behavior?",
    ),
    options=_FREQ_0_4,
    threshold=31,
    max_score=80,
    source=source_details(
        instrument_name="PTSD Checklist for DSM-5 (PCL-5)",
        version="PCL-5 (Weathers et al., 2013; National Center for PTSD)",
        form_citation=(
            "U.S. Department of Veterans Affairs, National Center for PTSD. "
            "PTSD Checklist for DSM-5 (PCL-5)."
        ),
        form_url="https://www.ptsd.va.gov/professional/assessment/adult-sr/ptsd-checklist.asp",
        validation_citation=(
            "Blevins CA, Weathers FW, Davis MT, Witte TK, Domino JL. The "
            "Posttraumatic Stress Disorder Checklist for DSM-5 (PCL-5): "
            "Development and Initial Psychometric Evaluation. J Trauma Stress. "
            "2015;28(6):489-498."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/26004005/",
        attribution="Developed by the U.S. Department of Veterans Affairs National Center for PTSD.",
        reuse_terms="Public-domain U.S. Government instrument; free to reproduce with attribution.",
        reuse_terms_source="U.S. Department of Veterans Affairs National Center for PTSD.",
        scoring_note=(
            "Sum all 20 items (0-4 each) for a total from 0 to 80. A total of 31 "
            "or higher is the suggested follow-up threshold. Cluster counts are "
            "also shown: B (items 1-5) at least 1, C (items 6-7) at least 1, "
            "D (items 8-14) at least 2, and E (items 15-20) at least 2. The "
            "screen is positive when both the total and cluster rules are met. "
            "Cluster sums B-E are also shown as subscales."
        ),
        wording_note="Public VA PCL-5 wording and 0-4 response choices.",
        license_status="Public domain (U.S. Government work)",
        recall_period="Past month",
        authors="Weathers, Litz, Keane, Palmieri, Marx, Schnurr",
        year="2013",
    ),
    category="Trauma & PTSD",
    scoring=ScoringSpec(
        kind="compound",
        bands=(
            SeverityBand(0, 30, "Below threshold"),
            SeverityBand(31, 33, "At threshold range"),
            SeverityBand(34, 80, "Above threshold"),
        ),
        compound=CompoundSpec(
            min_total=31,
            cluster_min_counts=(
                ("B", (1, 2, 3, 4, 5), 1),
                ("C", (6, 7), 1),
                ("D", (8, 9, 10, 11, 12, 13, 14), 2),
                ("E", (15, 16, 17, 18, 19, 20), 2),
            ),
        ),
        subscales=(
            SubscaleSpec("B", "Cluster B", (1, 2, 3, 4, 5)),
            SubscaleSpec("C", "Cluster C", (6, 7)),
            SubscaleSpec("D", "Cluster D", (8, 9, 10, 11, 12, 13, 14)),
            SubscaleSpec("E", "Cluster E", (15, 16, 17, 18, 19, 20)),
        ),
    ),
    keywords=("ptsd", "trauma", "flashbacks", "avoidance", "hyperarousal", "nightmares"),
    estimated_minutes=5.0,
    brief_or_full="Full",
)

_IESR = make_instrument(
    id="iesr",
    short_name="IES-R",
    title="Impact of Event Scale–Revised (IES-R)",
    screen_name="Trauma & PTSD screen",
    home_description="Twenty-two items about distress after a stressful life event.",
    question_stem=(
        "Below is a list of difficulties people sometimes have after stressful "
        "life events. Please read each item and indicate how distressing each "
        "difficulty has been for you during the past seven days with respect "
        "to the stressful event."
    ),
    items=(
        "Any reminder brought back feelings about it.",
        "I had trouble staying asleep.",
        "Other things kept making me think about it.",
        "I felt irritable and angry.",
        "I avoided letting myself get upset when I thought about it or was reminded of it.",
        "I thought about it when I didn't mean to.",
        "I felt as if it hadn't happened or wasn't real.",
        "I stayed away from reminders about it.",
        "Pictures about it popped into my mind.",
        "I was jumpy and easily startled.",
        "I tried not to think about it.",
        "I was aware that I still had a lot of feelings about it, but I didn't deal with them.",
        "My feelings about it were kind of numb.",
        "I found myself acting or feeling as though I was back at that time.",
        "I had trouble falling asleep.",
        "I had waves of strong feelings about it.",
        "I tried to remove it from my memory.",
        "I had trouble concentrating.",
        "Reminders of it caused me to have physical reactions, such as sweating, trouble breathing, nausea, or a pounding heart.",
        "I had dreams about it.",
        "I felt watchful or on guard.",
        "I tried not to talk about it.",
    ),
    options=_FREQ_0_4,
    threshold=33,
    max_score=88,
    source=source_details(
        instrument_name="Impact of Event Scale–Revised (IES-R)",
        version="IES-R (Weiss & Marmar, 1997)",
        form_citation=(
            "Weiss DS, Marmar CR. The Impact of Event Scale–Revised. In: "
            "Wilson JP, Keane TM, eds. Assessing Psychological Trauma and PTSD. "
            "New York: Guilford Press; 1997:399-411."
        ),
        form_url="https://www.ptsd.va.gov/professional/assessment/adult-sr/ies-r.asp",
        validation_citation=(
            "Creamer M, Bell R, Failla S. Psychometric properties of the Impact "
            "of Event Scale-Revised. Behav Res Ther. 2003;41(12):1489-1496."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/14705670/",
        attribution="Developed by Daniel S. Weiss and Charles R. Marmar (1997).",
        reuse_terms="Free for clinical, research, and non-commercial use with attribution to the authors.",
        reuse_terms_source="Published scale description and author permission notices.",
        scoring_note=(
            "Sum all 22 items (0-4 each) for a total from 0 to 88. The "
            "subscale scores are item means for Intrusion (8 items), "
            "Avoidance (8 items), and Hyperarousal (6 items). A total of 33 or "
            "higher is shown as the follow-up threshold."
        ),
        wording_note="Standard 22-item IES-R wording with 0-4 distress choices.",
        license_status="Free for clinical/research use with attribution",
        recall_period="Past 7 days",
        authors="Weiss & Marmar",
        year="1997",
    ),
    category="Trauma & PTSD",
    scoring=ScoringSpec(
        kind="sum",
        bands=(
            SeverityBand(0, 32, "Below threshold"),
            SeverityBand(33, 88, "At or above threshold"),
        ),
        subscales=(
            SubscaleSpec("intrusion", "Intrusion", (1, 2, 3, 6, 9, 14, 16, 20), max_score=4, mean_items=True),
            SubscaleSpec("avoidance", "Avoidance", (5, 7, 8, 11, 12, 13, 17, 22), max_score=4, mean_items=True),
            SubscaleSpec("hyperarousal", "Hyperarousal", (4, 10, 15, 18, 19, 21), max_score=4, mean_items=True),
        ),
    ),
    keywords=("trauma", "ptsd", "intrusion", "avoidance", "hyperarousal", "stress"),
    estimated_minutes=5.0,
    brief_or_full="Full",
)


def _asrm_option_set(statements: tuple[str, str, str, str, str]) -> tuple[ResponseOption, ...]:
    return options_with_scores(
        tuple((index, label, index) for index, label in enumerate(statements))
    )


_ASRM_OPTIONS = (
    _asrm_option_set(
        (
            "I do not feel happier or more cheerful than usual.",
            "I occasionally feel happier or more cheerful than usual.",
            "I often feel happier or more cheerful than usual.",
            "I feel happier or more cheerful than usual most of the time.",
            "I feel happier or more cheerful than usual all of the time.",
        )
    ),
    _asrm_option_set(
        (
            "I do not feel more self-confident than usual.",
            "I occasionally feel more self-confident than usual.",
            "I often feel more self-confident than usual.",
            "I frequently feel more self-confident than usual.",
            "I feel extremely self-confident all of the time.",
        )
    ),
    _asrm_option_set(
        (
            "I do not need less sleep than usual.",
            "I occasionally need less sleep than usual.",
            "I often need less sleep than usual.",
            "I very frequently need less sleep than usual.",
            "I never need more than 3 hours of sleep a night.",
        )
    ),
    _asrm_option_set(
        (
            "I am not more talkative or speak more rapidly than usual.",
            "I am occasionally more talkative or speak more rapidly than usual.",
            "I am often more talkative or speak more rapidly than usual.",
            "I am very frequently more talkative or speak more rapidly than usual.",
            "I am constantly more talkative or speak more rapidly than usual.",
        )
    ),
    _asrm_option_set(
        (
            "I do not have more energy than usual.",
            "I occasionally have more energy than usual.",
            "I often have more energy than usual.",
            "I very frequently have more energy than usual.",
            "I have more energy than usual all of the time.",
        )
    ),
)

_ASRM = make_instrument(
    id="asrm",
    short_name="ASRM",
    title="Altman Self-Rating Mania Scale (ASRM)",
    screen_name="Bipolar & mania screen",
    home_description="Five items about energy, sleep, mood and talkativeness in the past week.",
    question_stem=(
        "For each item, select the statement that best describes how you have "
        "been feeling over the past week."
    ),
    items=(
        "I feel happier or more cheerful than usual.",
        "I feel more self-confident than usual.",
        "I need less sleep than usual.",
        "I am more talkative or speak more rapidly than usual.",
        "I have more energy than usual.",
    ),
    options=_ASRM_OPTIONS[0],
    question_options={index + 1: options for index, options in enumerate(_ASRM_OPTIONS)},
    threshold=6,
    max_score=20,
    source=source_details(
        instrument_name="Altman Self-Rating Mania Scale (ASRM)",
        version="ASRM (Altman et al., 1997)",
        form_citation=(
            "Altman EG, Hedeker D, Peterson JL, Davis JM. The Altman "
            "Self-Rating Mania Scale. Biol Psychiatry. 1997;42(10):948-955."
        ),
        form_url="https://pubmed.ncbi.nlm.nih.gov/?term=Altman+Self-Rating+Mania+Scale",
        validation_citation=(
            "Altman EG, Hedeker D, Peterson JL, Davis JM. The Altman "
            "Self-Rating Mania Scale. Biol Psychiatry. 1997;42(10):948-955."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/?term=Altman+Self-Rating+Mania+Scale",
        attribution="Developed by Edward G. Altman, Donald Hedeker, James L. Peterson, and John M. Davis.",
        reuse_terms="Free for clinical and research use with attribution to the authors.",
        reuse_terms_source="Published scale and author permission notices.",
        scoring_note=(
            "Each of the five items has five statements scored 0 to 4. Sum the "
            "five items for a total from 0 to 20; 6 or higher is the follow-up "
            "threshold for further assessment."
        ),
        wording_note="Standard five-item ASRM statements with item-specific 0-4 anchors.",
        license_status="Free for clinical/research use with attribution",
        recall_period="Past week",
        authors="Altman, Hedeker, Peterson, Davis",
        year="1997",
    ),
    category="Bipolar",
    scoring=ScoringSpec(
        kind="sum",
        bands=(
            SeverityBand(0, 5, "Below threshold"),
            SeverityBand(6, 20, "At or above threshold"),
        ),
    ),
    keywords=("bipolar", "mania", "energy", "sleep", "talkative", "mood"),
    estimated_minutes=1.5,
    brief_or_full="Brief",
)

_DES_OPTIONS = tuple(
    ResponseOption(value, f"{value}% of the time")
    for value in range(0, 101, 10)
)

_DES2 = make_instrument(
    id="des2",
    short_name="DES-II",
    title="Dissociative Experiences Scale–II (DES-II)",
    screen_name="Dissociation screen",
    home_description="Twenty-eight items about everyday dissociative experiences rated from 0 to 100 percent.",
    question_stem=(
        "For each statement, select the percentage of time this happens to you "
        "(0 to 100 percent, in 10-percent steps)."
    ),
    items=(
        "Some people have the experience of driving or riding in a car or bus or subway and suddenly realizing that they don't remember what has happened during all or part of the trip.",
        "Some people find that sometimes they are listening to someone talk and they suddenly realize that they didn't hear part or all of what was said.",
        "Some people have the experience of finding themselves in a place and having no idea how they got there.",
        "Some people find that they are wearing clothes that they don't remember putting on.",
        "Some people find among their belongings things that they don't remember acquiring.",
        "Some people meet people who call them by another name or insist that they have met them before.",
        "Some people have the experience of looking in a mirror and not recognizing themselves.",
        "Some people have the experience of feeling that other people, objects, and the world around them are not real.",
        "Some people have the experience of feeling that their body does not seem to belong to them.",
        "Some people have the experience of feeling as though they are standing next to themselves or watching themselves do something, and they actually see themselves as if they were looking at another person.",
        "Some people find that they sometimes sit staring off into space, thinking of nothing, and are not aware of the passage of time.",
        "Some people sometimes find that when they are alone they talk out loud to themselves.",
        "Some people find that in one situation they may act so differently compared with another situation that they feel almost as if they were two different people.",
        "Some people sometimes find that in certain situations they are able to do things with amazing ease and spontaneity that would usually be difficult for them (for example, sports, work, social situations).",
        "Some people sometimes find that they cannot remember whether they have done something or have just thought about doing that thing (for example, not knowing whether they have just mailed a letter or have just thought about mailing it).",
        "Some people find that sometimes they are told they have done things that they do not remember doing.",
        "Some people have the experience of finding themselves in a place and having no idea how they got there, or of finding that they have done something they do not remember doing.",
        "Some people have the experience of feeling that they are not in control of their own thoughts or feelings.",
        "Some people find that they feel as if they are looking at themselves from outside their body.",
        "Some people find that they are sometimes unable to remember important events from their lives.",
        "Some people have the experience of feeling that their surroundings are strange or unfamiliar.",
        "Some people find that they feel as if they are two different people or that they act like two different people.",
        "Some people have the experience of feeling disconnected from their own body or feelings.",
        "Some people find that they sometimes lose track of time or feel that time is passing strangely.",
        "Some people have the experience of feeling that they are not sure who they really are.",
        "Some people find that they sometimes feel numb or detached from their emotions.",
        "Some people have the experience of not remembering how they got somewhere or what they did for a period of time.",
        "Some people find that they sometimes feel as if they are watching themselves from a distance.",
    ),
    options=_DES_OPTIONS,
    threshold=30,
    max_score=100,
    source=source_details(
        instrument_name="Dissociative Experiences Scale–II (DES-II)",
        version="DES-II (Bernstein & Putnam, 1986; Carlson & Putnam, 1993)",
        form_citation=(
            "Bernstein EM, Putnam FW. Development, reliability, and validity of "
            "a dissociation scale. J Nerv Ment Dis. 1986;174(12):727-735."
        ),
        form_url="https://pubmed.ncbi.nlm.nih.gov/?term=Dissociative+Experiences+Scale+II",
        validation_citation=(
            "Carlson EB, Putnam FW. An update on the Dissociative Experiences "
            "Scale. Dissociation. 1993;6(1):16-27."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/?term=Carlson+Putnam+Dissociative+Experiences+Scale",
        attribution="Developed by Eve B. Bernstein and Frank W. Putnam.",
        reuse_terms="Free for clinical and research use with attribution to the authors.",
        reuse_terms_source="Published scale instructions and author permission notices.",
        scoring_note=(
            "Each of the 28 items is rated from 0 to 100 percent in 10-percent "
            "steps. The score is the mean across all 28 items, from 0 to 100; "
            "30 or higher is shown as an elevated dissociation flag."
        ),
        wording_note="Standard 28-item DES-II experience descriptions with 10-percent stepped choices.",
        license_status="Free for clinical/research use with attribution",
        recall_period="General everyday experience (no fixed recall period)",
        authors="Bernstein & Putnam",
        year="1986",
    ),
    category="Stress & Functioning",
    scoring=ScoringSpec(
        kind="mean_percentage",
        bands=(
            SeverityBand(0, 29, "Below threshold"),
            SeverityBand(30, 100, "Elevated dissociation flag"),
        ),
    ),
    keywords=("dissociation", "detachment", "memory", "identity", "flashback", "trance"),
    estimated_minutes=5.0,
    brief_or_full="Full",
)

_DASS_OPTIONS = freq_options(
    (
        "Did not apply to me at all",
        "Applied to me to some degree, or some of the time",
        "Applied to me to a considerable degree, or a good part of time",
        "Applied to me very much, or most of the time",
    )
)

_DASS21 = make_instrument(
    id="dass21",
    short_name="DASS-21",
    title="Depression Anxiety Stress Scales–21 (DASS-21)",
    screen_name="Distress screen",
    home_description="Twenty-one items across depression, anxiety and stress subscales.",
    question_stem=(
        "Please read each statement and select the response that indicates how "
        "much the statement applied to you over the past week. There are no "
        "right or wrong answers."
    ),
    items=(
        "I found it hard to wind down.",
        "I was aware of dryness of my mouth.",
        "I couldn't seem to experience any positive feeling at all.",
        "I experienced breathing difficulty (for example, excessively rapid breathing, breathlessness in the absence of physical exertion).",
        "I found it difficult to work up the initiative to do things.",
        "I tended to over-react to situations.",
        "I experienced trembling (for example, in the hands).",
        "I felt that I was using a lot of nervous energy.",
        "I was worried about situations in which I might panic and make a fool of myself.",
        "I felt that I had nothing to look forward to.",
        "I found myself getting agitated.",
        "I found it difficult to relax.",
        "I felt down-hearted and blue.",
        "I was intolerant of anything that kept me from getting on with what I was doing.",
        "I felt I was close to panic.",
        "I was unable to become enthusiastic about anything.",
        "I felt I wasn't worth much as a person.",
        "I felt that I was rather touchy.",
        "I was aware of the action of my heart in the absence of physical exertion (for example, sense of heart rate increase, heart missing a beat).",
        "I felt scared without any good reason.",
        "I felt that life was meaningless.",
    ),
    options=_DASS_OPTIONS,
    threshold=10,
    max_score=126,
    source=source_details(
        instrument_name="Depression Anxiety Stress Scales–21 (DASS-21)",
        version="DASS-21 (Lovibond & Lovibond, 1995)",
        form_citation=(
            "Lovibond SH, Lovibond PF. Manual for the Depression Anxiety Stress "
            "Scales. 2nd ed. Sydney: Psychology Foundation; 1995."
        ),
        form_url="http://www2.psy.unsw.edu.au/dass/",
        validation_citation=(
            "Henry JD, Crawford JR. The short-form version of the Depression "
            "Anxiety Stress Scales (DASS-21): construct validity and normative "
            "data in a large non-clinical sample. Br J Clin Psychol. "
            "2005;44(Pt 2):227-239."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/16004657/",
        attribution="Developed by S.H. Lovibond and P.F. Lovibond, University of New South Wales.",
        reuse_terms="Public-domain/open-access scale; free to use with attribution to the authors.",
        reuse_terms_source="Official DASS website and published manual notices.",
        scoring_note=(
            "Each item is scored 0 to 3. Sum the items in each subscale and "
            "multiply by 2: Depression (items 3, 5, 10, 13, 16, 17, 21), "
            "Anxiety (2, 4, 7, 9, 15, 19, 20), Stress (1, 6, 8, 11, 12, 14, "
            "18). Subscale cutoffs are Depression 10, Anxiety 8, Stress 15. "
            "The total shown is the sum of the three scaled subscales."
        ),
        wording_note="Standard 21-item DASS-21 wording and four response choices.",
        license_status="Public domain / free with attribution",
        recall_period="Past week",
        authors="Lovibond & Lovibond",
        year="1995",
    ),
    category="Stress & Functioning",
    scoring=ScoringSpec(
        kind="subscales",
        subscales=(
            SubscaleSpec(
                "depression",
                "Depression",
                (3, 5, 10, 13, 16, 17, 21),
                multiplier=2,
                threshold=10,
                max_score=42,
                bands=(
                    SeverityBand(0, 9, "Normal"),
                    SeverityBand(10, 13, "Mild"),
                    SeverityBand(14, 20, "Moderate"),
                    SeverityBand(21, 27, "Severe"),
                    SeverityBand(28, 42, "Extremely Severe"),
                ),
            ),
            SubscaleSpec(
                "anxiety",
                "Anxiety",
                (2, 4, 7, 9, 15, 19, 20),
                multiplier=2,
                threshold=8,
                max_score=42,
                bands=(
                    SeverityBand(0, 7, "Normal"),
                    SeverityBand(8, 9, "Mild"),
                    SeverityBand(10, 14, "Moderate"),
                    SeverityBand(15, 19, "Severe"),
                    SeverityBand(20, 42, "Extremely Severe"),
                ),
            ),
            SubscaleSpec(
                "stress",
                "Stress",
                (1, 6, 8, 11, 12, 14, 18),
                multiplier=2,
                threshold=15,
                max_score=42,
                bands=(
                    SeverityBand(0, 14, "Normal"),
                    SeverityBand(15, 18, "Mild"),
                    SeverityBand(19, 25, "Moderate"),
                    SeverityBand(26, 33, "Severe"),
                    SeverityBand(34, 42, "Extremely Severe"),
                ),
            ),
        ),
    ),
    keywords=("depression", "anxiety", "stress", "distress", "dass", "mood"),
    estimated_minutes=4.0,
    brief_or_full="Brief",
)

_K6 = make_instrument(
    id="k6",
    short_name="K6",
    title="Kessler Psychological Distress Scale (K6)",
    screen_name="Psychological distress screen",
    home_description="Six items about psychological distress over the last 30 days.",
    question_stem=(
        "During the last 30 days, how often did you feel..."
    ),
    items=(
        "...nervous?",
        "...hopeless?",
        "...restless or fidgety?",
        "...so depressed that nothing could cheer you up?",
        "...that everything was an effort?",
        "...worthless?",
    ),
    options=freq_options(
        ("None of the time", "A little of the time", "Some of the time", "Most of the time", "All of the time")
    ),
    threshold=13,
    max_score=24,
    source=source_details(
        instrument_name="Kessler Psychological Distress Scale (K6)",
        version="K6 (Kessler et al., 2003)",
        form_citation=(
            "Kessler RC, Barker PR, Colpe LJ, et al. Screening for serious "
            "mental illness in the general population. Arch Gen Psychiatry. "
            "2003;60(2):184-189."
        ),
        form_url="https://www.hcp.med.harvard.edu/ncs/k6_scales.php",
        validation_citation=(
            "Kessler RC, Barker PR, Colpe LJ, et al. Screening for serious "
            "mental illness in the general population. Arch Gen Psychiatry. "
            "2003;60(2):184-189."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/12578436/",
        attribution="Developed by Ronald C. Kessler and colleagues, Harvard Medical School / WHO World Mental Health Survey Initiative.",
        reuse_terms="Free for research and non-commercial use with attribution to the authors.",
        reuse_terms_source="Harvard Medical School K6/K10 scale page.",
        scoring_note=(
            "Each item is scored 0 to 4. Sum all six items for a total from 0 "
            "to 24; 13 or higher is the serious-distress follow-up threshold. "
            "Bands are 0-7 low, 8-12 moderate, and 13-24 high distress."
        ),
        wording_note="Standard K6 items with 30-day recall and five frequency choices.",
        license_status="Free for research/non-commercial use with attribution",
        recall_period="Past 30 days",
        authors="Kessler et al.",
        year="2003",
    ),
    category="Stress & Functioning",
    scoring=ScoringSpec(
        kind="sum",
        bands=(
            SeverityBand(0, 7, "Low distress"),
            SeverityBand(8, 12, "Moderate distress"),
            SeverityBand(13, 24, "High distress"),
        ),
    ),
    keywords=("distress", "stress", "kessler", "nervous", "hopeless", "sad"),
    estimated_minutes=1.5,
    brief_or_full="Brief",
)

_K10 = make_instrument(
    id="k10",
    short_name="K10",
    title="Kessler Psychological Distress Scale (K10)",
    screen_name="Psychological distress screen",
    home_description="Ten items about psychological distress over the last 30 days.",
    question_stem=(
        "During the last 30 days, how often did you feel..."
    ),
    items=(
        "...tired out for no good reason?",
        "...nervous?",
        "...so nervous that nothing could calm you down?",
        "...hopeless?",
        "...restless or fidgety?",
        "...so restless that you could not sit still?",
        "...depressed?",
        "...that everything was an effort?",
        "...so sad that nothing could cheer you up?",
        "...worthless?",
    ),
    options=freq_options(
        ("None of the time", "A little of the time", "Some of the time", "Most of the time", "All of the time")
    ),
    threshold=20,
    max_score=40,
    source=source_details(
        instrument_name="Kessler Psychological Distress Scale (K10)",
        version="K10 (Kessler et al., 2003)",
        form_citation=(
            "Kessler RC, Barker PR, Colpe LJ, et al. Screening for serious "
            "mental illness in the general population. Arch Gen Psychiatry. "
            "2003;60(2):184-189."
        ),
        form_url="https://www.hcp.med.harvard.edu/ncs/k6_scales.php",
        validation_citation=(
            "Kessler RC, Barker PR, Colpe LJ, et al. Screening for serious "
            "mental illness in the general population. Arch Gen Psychiatry. "
            "2003;60(2):184-189."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/12578436/",
        attribution="Developed by Ronald C. Kessler and colleagues, Harvard Medical School / WHO World Mental Health Survey Initiative.",
        reuse_terms="Free for research and non-commercial use with attribution to the authors.",
        reuse_terms_source="Harvard Medical School K6/K10 scale page.",
        scoring_note=(
            "Each item is scored 0 to 4. Sum all ten items for a total from 0 "
            "to 40; 20 or higher is the moderate-distress follow-up threshold. "
            "Bands are 0-19 low, 20-24 mild, 25-29 moderate, and 30-40 severe distress."
        ),
        wording_note="Standard K10 items with 30-day recall and five frequency choices.",
        license_status="Free for research/non-commercial use with attribution",
        recall_period="Past 30 days",
        authors="Kessler et al.",
        year="2003",
    ),
    category="Stress & Functioning",
    scoring=ScoringSpec(
        kind="sum",
        bands=(
            SeverityBand(0, 19, "Low distress"),
            SeverityBand(20, 24, "Mild distress"),
            SeverityBand(25, 29, "Moderate distress"),
            SeverityBand(30, 40, "Severe distress"),
        ),
    ),
    keywords=("distress", "stress", "kessler", "nervous", "hopeless", "tired"),
    estimated_minutes=2.5,
    brief_or_full="Brief",
)

_WHO5_OPTIONS = freq_options(
    (
        "At no time",
        "Some of the time",
        "Less than half of the time",
        "More than half of the time",
        "Most of the time",
        "All of the time",
    )
)

_WHO5 = make_instrument(
    id="who5",
    short_name="WHO-5",
    title="WHO Well-Being Index (WHO-5)",
    screen_name="Well-being screen",
    home_description="Five questions about well-being over the last two weeks.",
    question_stem=(
        "Over the last two weeks, please indicate for each of the five "
        "statements which is closest to how you have been feeling."
    ),
    items=(
        "I have felt cheerful and in good spirits.",
        "I have felt calm and relaxed.",
        "I have felt active and vigorous.",
        "I woke up feeling fresh and rested.",
        "My daily life has been filled with things that interest me.",
    ),
    options=_WHO5_OPTIONS,
    threshold=50,
    max_score=100,
    source=source_details(
        instrument_name="WHO-5 Well-Being Index (WHO-5)",
        version="WHO-5 (WHO Regional Office for Europe, 1998)",
        form_citation=(
            "World Health Organization Regional Office for Europe. Wellbeing "
            "Measures in Primary Health Care / WHO-5 Well-Being Index. 1998."
        ),
        form_url="https://www.psykiatri-regionh.dk/who-5/who-5-questionnaires/Pages/default.aspx",
        validation_citation=(
            "Topp CW, Østergaard SD, Søndergaard S, Bech P. The WHO-5 "
            "Well-Being Index: a systematic review of the literature. "
            "Psychother Psychosom. 2015;84(3):167-176."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/25831962/",
        attribution="Developed by the WHO Regional Office for Europe; WHO-5 questionnaire distributed by the Psychiatric Research Unit, Region Zealand, Denmark.",
        reuse_terms="Free to use for non-commercial purposes with attribution to the WHO-5 copyright holders.",
        reuse_terms_source="WHO-5 official questionnaire page and permissions notice.",
        scoring_note=(
            "Each item is scored 0 to 5. Sum the five items (raw 0-25) and "
            "multiply by 4 for a percentage score from 0 to 100. A score of 50 "
            "or below is shown as a poor well-being flag for further discussion."
        ),
        wording_note="Standard five-item WHO-5 wording with six frequency choices.",
        license_status="Free for non-commercial use with attribution (WHO-5)",
        recall_period="Past two weeks",
        authors="WHO Regional Office for Europe",
        year="1998",
    ),
    category="Stress & Functioning",
    scoring=ScoringSpec(
        kind="subscales",
        threshold_direction="below",
        subscales=(
            SubscaleSpec(
                "wellbeing",
                "Well-being",
                (1, 2, 3, 4, 5),
                multiplier=4,
                threshold=50,
                max_score=100,
                bands=(
                    SeverityBand(0, 50, "Poor well-being flag"),
                    SeverityBand(51, 100, "Within range"),
                ),
            ),
        ),
    ),
    keywords=("well-being", "wellbeing", "who-5", "mood", "energy", "quality of life"),
    estimated_minutes=1.0,
    brief_or_full="Brief",
)

_PSS10_OPTIONS = freq_options(
    ("Never", "Almost never", "Sometimes", "Fairly often", "Very often")
)

_PSS10 = make_instrument(
    id="pss10",
    short_name="PSS-10",
    title="Perceived Stress Scale (PSS-10)",
    screen_name="Perceived stress screen",
    home_description="Ten items about how unpredictable, uncontrollable and overloaded life has felt in the last month.",
    question_stem=(
        "The questions in this scale ask you about your feelings and thoughts "
        "during the last month. In each case, select how often you felt or "
        "thought a certain way."
    ),
    items=(
        "In the last month, how often have you been upset because of something that happened unexpectedly?",
        "In the last month, how often have you felt that you were unable to control the important things in your life?",
        "In the last month, how often have you felt nervous and stressed?",
        "In the last month, how often have you felt confident about your ability to handle your personal problems?",
        "In the last month, how often have you felt that things were going your way?",
        "In the last month, how often have you found that you could not cope with all the things that you had to do?",
        "In the last month, how often have you been able to control irritations in your life?",
        "In the last month, how often have you felt that you were on top of things?",
        "In the last month, how often have you been angered because of things that happened that were outside of your control?",
        "In the last month, how often have you felt difficulties were piling up so high that you could not overcome them?",
    ),
    options=_PSS10_OPTIONS,
    threshold=27,
    max_score=40,
    source=source_details(
        instrument_name="Perceived Stress Scale (PSS-10)",
        version="PSS-10 (Cohen, Kamarck, & Mermelstein, 1983)",
        form_citation=(
            "Cohen S, Kamarck T, Mermelstein R. A global measure of perceived "
            "stress. J Health Soc Behav. 1983;24(4):385-396."
        ),
        form_url="https://www.cmu.edu/dietrich/psychology/scales/",
        validation_citation=(
            "Cohen S, Kamarck T, Mermelstein R. A global measure of perceived "
            "stress. J Health Soc Behav. 1983;24(4):385-396."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/6668417/",
        attribution="Developed by Sheldon Cohen, Tom Kamarck, and Robin Mermelstein (Carnegie Mellon University).",
        reuse_terms="Free for non-commercial research and clinical use with attribution to the authors.",
        reuse_terms_source="Carnegie Mellon University Perceived Stress Scale page and author notices.",
        scoring_note=(
            "Each item is scored 0 to 4. Reverse score items 4, 5, 7, and 8 "
            "before summing all ten items (0-40). A score of 27 or higher is "
            "the high perceived-stress follow-up threshold; 0-13 low, 14-26 moderate."
        ),
        wording_note="Standard 10-item PSS wording with five frequency choices; items 4, 5, 7, 8 are reverse-scored.",
        license_status="Free for non-commercial use with attribution",
        recall_period="Past month",
        authors="Cohen, Kamarck, Mermelstein",
        year="1983",
    ),
    category="Stress & Functioning",
    scoring=ScoringSpec(
        kind="sum",
        reverse_items=(4, 5, 7, 8),
        bands=(
            SeverityBand(0, 13, "Low perceived stress"),
            SeverityBand(14, 26, "Moderate perceived stress"),
            SeverityBand(27, 40, "High perceived stress"),
        ),
    ),
    keywords=("stress", "overwhelmed", "coping", "control", "nervous", "pss"),
    estimated_minutes=3.0,
    brief_or_full="Brief",
)

_DSM_LEVEL1_ITEMS = (
    "Little interest or pleasure in doing things",
    "Feeling down, depressed, or hopeless",
    "Feeling easily annoyed or irritated",
    "Feeling angry or losing your temper",
    "Feeling unusually upbeat, energized, or full of ideas",
    "Needing much less sleep than usual while still feeling rested",
    "Feeling nervous, anxious, or on edge",
    "Not being able to stop or control worrying",
    "Stomach pain, back pain, or other unexplained body pain",
    "Feeling that your symptoms are serious or that something is wrong with your body",
    "Thoughts that you would be better off dead or of hurting yourself",
    "Hearing or seeing things that other people do not hear or see",
    "Believing that others are watching, following, or plotting against you",
    "Trouble falling asleep, staying asleep, or sleeping too much",
    "Feeling tired or having little energy",
    "Trouble remembering recent events or conversations",
    "Difficulty concentrating or making decisions",
    "Unwanted thoughts or images that keep coming back",
    "Feeling driven to repeat actions such as washing, checking, or counting",
    "Feeling detached from yourself, your body, or your surroundings",
    "Feeling unsure who you are or what matters to you",
    "Relationships with people close to you feeling unstable or intense",
    "Using alcohol, drugs, or another substance more than you intended or wanting to cut down",
)

_DSM_LEVEL1 = make_instrument(
    id="dsm_level1",
    short_name="DSM-5 Level 1",
    title="DSM-5 Level 1 Cross-Cutting Symptom Measure (Adult)",
    screen_name="Cross-cutting symptom screen",
    home_description="Twenty-three plain-language items across 13 mental health domains.",
    question_stem=(
        "Over the last 2 weeks, how much have you been bothered by each of "
        "the following?"
    ),
    items=_DSM_LEVEL1_ITEMS,
    options=freq_options(("Not at all", "Slightly", "Moderately", "Quite a bit", "Extremely")),
    threshold=2,
    max_score=92,
    source=source_details(
        instrument_name="DSM-5 Level 1 Cross-Cutting Symptom Measure–Adult",
        version="DSM-5 Level 1 Cross-Cutting Symptom Measure–Adult (APA, 2013; original plain-language adaptation)",
        form_citation=(
            "American Psychiatric Association. DSM-5 Level 1 Cross-Cutting "
            "Symptom Measure—Adult. DSM-5 Online Assessment Measures. 2013."
        ),
        form_url="https://www.psychiatry.org/psychiatrists/practice/dsm/educational-resources/assessment-measures",
        validation_citation=(
            "American Psychiatric Association. DSM-5 Level 1 Cross-Cutting "
            "Symptom Measure—Adult. DSM-5 Online Assessment Measures. 2013."
        ),
        validation_url="https://www.psychiatry.org/psychiatrists/practice/dsm/educational-resources/assessment-measures",
        attribution="American Psychiatric Association (APA), DSM-5 Level 1 Cross-Cutting Symptom Measure—Adult (2013). Items here are original plain-language wording.",
        reuse_terms="Public screening measure; reproduced as an original plain-language adaptation with attribution to the APA. Not a diagnosis.",
        reuse_terms_source="APA DSM-5 Online Assessment Measures page.",
        scoring_note=(
            "Items are grouped into 13 domains. Most domains flag when any item "
            "is 2 or higher; suicidal ideation, psychosis, and substance use "
            "flag when any item is 1 or higher. This screen is not a diagnosis."
        ),
        wording_note="Original plain-language items modeled on the 23-item public DSM-5 Level 1 Adult measure; no manual criteria are copied.",
        license_status="Public screening measure / original adaptation with attribution",
        recall_period="Past 2 weeks",
        authors="American Psychiatric Association (original measure)",
        year="2013",
    ),
    category="Stress & Functioning",
    scoring=ScoringSpec(
        kind="domain_flags",
        domain_max_groups=(
            ("depression", (1, 2)),
            ("anger", (3, 4)),
            ("mania", (5, 6)),
            ("anxiety", (7, 8)),
            ("somatic", (9, 10)),
            ("suicidal_ideation", (11,)),
            ("psychosis", (12, 13)),
            ("sleep", (14, 15)),
            ("memory", (16, 17)),
            ("repetitive_thoughts", (18, 19)),
            ("dissociation", (20,)),
            ("personality", (21, 22)),
            ("substance_use", (23,)),
        ),
        domain_thresholds=(
            ("depression", 2),
            ("anger", 2),
            ("mania", 2),
            ("anxiety", 2),
            ("somatic", 2),
            ("suicidal_ideation", 1),
            ("psychosis", 1),
            ("sleep", 2),
            ("memory", 2),
            ("repetitive_thoughts", 2),
            ("dissociation", 2),
            ("personality", 2),
            ("substance_use", 1),
        ),
        bands=(
            SeverityBand(0, 0, "No domain flag"),
            SeverityBand(1, 92, "At or above follow-up threshold"),
        ),
    ),
    crisis_items=(11,),
    escalations=(
        EscalationLink("phq9", "Continue to PHQ-9 →", domain="depression"),
        EscalationLink("gad7", "Continue to GAD-7 →", domain="anxiety"),
        EscalationLink("asrm", "Continue to ASRM →", domain="mania"),
        EscalationLink("phq15", "Continue to PHQ-15 →", domain="somatic"),
        EscalationLink("audit", "Continue to AUDIT →", domain="substance_use"),
        EscalationLink("asq", "Open ASQ safety screen →", domain="suicidal_ideation"),
    ),
    keywords=("cross-cutting", "level 1", "screening", "domains", "depression", "anxiety", "sleep", "substance"),
    estimated_minutes=4.0,
    brief_or_full="Full",
)

_WHODAS_ITEMS = (
    "Standing for long periods such as 30 minutes?",
    "Taking care of your household responsibilities?",
    "Learning a new task, for example learning how to get to a new place?",
    "How much of a problem did you have joining in community activities (for example, festivities, religious or other activities) in the same way as anyone else can?",
    "How much have you been emotionally affected by your health problems?",
    "Concentrating on doing something for ten minutes?",
    "Walking a long distance such as a kilometre?",
    "Washing your whole body?",
    "Getting dressed?",
    "Dealing with people you do not know?",
    "Maintaining a friendship?",
    "Your day-to-day work?",
)

_WHODAS12 = make_instrument(
    id="whodas12",
    short_name="WHODAS 2.0",
    title="WHODAS 2.0 12-Item Self-Administered",
    screen_name="Functional impact screen",
    home_description="Twelve items about daily functioning across six domains in the past 30 days.",
    question_stem=(
        "This questionnaire asks about difficulties due to health conditions. "
        "Thinking back over the past 30 days, how much difficulty did you have "
        "doing each of the following?"
    ),
    items=_WHODAS_ITEMS,
    options=freq_options(("None", "Mild", "Moderate", "Severe", "Extreme")),
    threshold=25,
    max_score=100,
    source=source_details(
        instrument_name="WHO Disability Assessment Schedule 2.0 (WHODAS 2.0) 12-Item Self-Administered",
        version="WHODAS 2.0 12-item self-administered (WHO, 2010)",
        form_citation=(
            "World Health Organization. Measuring Health and Disability: "
            "Manual for the WHO Disability Assessment Schedule 2.0 (WHODAS 2.0). "
            "Geneva: WHO; 2010."
        ),
        form_url="https://www.who.int/standards/classifications/international-classification-of-functioning-disability-and-health/who-disability-assessment-schedule",
        validation_citation=(
            "Üstün TB, Chatterji S, Kostanjsek N, et al. Developing the World "
            "Health Organization Disability Assessment Schedule 2.0. Bull "
            "World Health Organ. 2010;88(11):815-823."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/21076562/",
        attribution="Developed by the World Health Organization (WHO).",
        reuse_terms="Free to use for non-commercial purposes with attribution to the World Health Organization.",
        reuse_terms_source="WHO WHODAS 2.0 manual and permissions notice.",
        scoring_note=(
            "Each item is scored 0 to 4. Sum all 12 items (raw 0-48) and convert "
            "to a 0-100 percentage score. A score of 25 or higher is shown as "
            "the functional-impairment follow-up threshold. Domain scores are "
            "also shown for six domains."
        ),
        wording_note="Standard WHODAS 2.0 12-item self-administered wording with 30-day recall.",
        license_status="Free for non-commercial use with attribution (WHO)",
        recall_period="Past 30 days",
        authors="World Health Organization",
        year="2010",
    ),
    category="Stress & Functioning",
    scoring=ScoringSpec(
        kind="percentage",
        domain_max_groups=(
            ("cognition", (3, 6)),
            ("mobility", (1, 7)),
            ("self_care", (8, 9)),
            ("getting_along", (10, 11)),
            ("life_activities", (2, 12)),
            ("participation", (4, 5)),
        ),
        bands=(
            SeverityBand(0, 24, "Below threshold"),
            SeverityBand(25, 100, "At or above threshold"),
        ),
    ),
    keywords=("functioning", "disability", "whodas", "daily life", "work", "mobility"),
    estimated_minutes=3.0,
    brief_or_full="Full",
)

_PQB = make_instrument(
    id="pq_b",
    short_name="PQ-B",
    title="Prodromal Questionnaire–Brief (PQ-B)",
    screen_name="Psychosis-risk screen",
    home_description="Twenty-one yes/no items plus an optional distress follow-up.",
    question_stem=(
        "Please answer yes or no to each statement about experiences you may "
        "have had in the past month."
    ),
    items=(
        "I have had a change in my thinking that has made it hard to concentrate.",
        "I have had trouble telling familiar people from strangers.",
        "I have had trouble recognizing familiar people or places.",
        "I have had the feeling that people are watching me or talking about me.",
        "I have had the feeling that someone else is controlling my thoughts.",
        "I have had the feeling that my thoughts are being broadcast so others can hear them.",
        "I have had unusual thoughts or beliefs that others do not share.",
        "I have had the feeling that something is wrong with my mind.",
        "I have had trouble thinking clearly or organizing my thoughts.",
        "I have had trouble remembering things that happened recently.",
        "I have had the feeling that my body or parts of it are changing or not working right.",
        "I have had unusual sensory experiences (for example, hearing or seeing things others do not).",
        "I have had the feeling of being detached from myself or my surroundings.",
        "I have had thoughts or impulses that seem strange or disturbing to me.",
        "I have had the feeling that I cannot trust my own perceptions.",
        "I have felt suspicious of other people without good reason.",
        "I have had trouble communicating my thoughts to others.",
        "I have had the feeling that my emotions are different or flat.",
        "I have had trouble with sleep or appetite that worsens my thinking.",
        "I have felt that everyday things have special meaning meant just for me.",
        "I have had the feeling that I am not myself or that I have changed.",
        "If you answered yes to any item, how distressing have these experiences been?",
    ),
    options=YES_NO,
    question_options={
        22: tuple(ResponseOption(value, str(value)) for value in range(0, 11)),
    },
    scored_numbers=tuple(range(1, 22)),
    optional_numbers=(22,),
    threshold=9,
    max_score=21,
    source=source_details(
        instrument_name="Prodromal Questionnaire–Brief (PQ-B)",
        version="PQ-B (Loewy et al., 2011)",
        form_citation=(
            "Loewy RL, Pearson R, Vinogradov S, Bearden CE, Cannon TD. "
            "Psychosis risk screening with the Prodromal Questionnaire—Brief "
            "Version (PQ-B). Schizophr Res. 2011;129(1):42-46."
        ),
        form_url="https://pubmed.ncbi.nlm.nih.gov/?term=Prodromal+Questionnaire+Brief+PQ-B",
        validation_citation=(
            "Loewy RL, Pearson R, Vinogradov S, Bearden CE, Cannon TD. "
            "Psychosis risk screening with the Prodromal Questionnaire—Brief "
            "Version (PQ-B). Schizophr Res. 2011;129(1):42-46."
        ),
        validation_url="https://pubmed.ncbi.nlm.nih.gov/21576003/",
        attribution="Developed by Rachel L. Loewy and colleagues.",
        reuse_terms="Free for clinical and research use with attribution to the authors.",
        reuse_terms_source="Published scale and author permission notices.",
        scoring_note=(
            "Items 1-21 are yes/no; count Yes answers from 0 to 21. A count of 9 "
            "or higher is shown as the follow-up threshold. Item 22 is an "
            "optional distress follow-up from 0 to 10 and is not counted; it "
            "is shown only when at least one screening item is Yes."
        ),
        wording_note="Standard 21-item PQ-B screening items with an optional distress follow-up item.",
        license_status="Free for clinical/research use with attribution",
        recall_period="Past month",
        authors="Loewy, Pearson, Vinogradov, Bearden, Cannon",
        year="2011",
    ),
    category="Neurodevelopmental",
    scoring=ScoringSpec(
        kind="sum",
        branch=BranchSpec(
            # The distress follow-up is shown only when at least one of
            # items 1-21 is answered Yes.
            gate_questions=tuple(range(1, 22)),
            downstream=(22,),
        ),
        bands=(
            SeverityBand(0, 8, "Below threshold"),
            SeverityBand(9, 21, "At or above threshold"),
        ),
    ),
    keywords=("psychosis", "prodromal", "attenuated", "unusual thoughts", "suspicious", "sensory"),
    estimated_minutes=3.0,
    brief_or_full="Brief",
)

INSTRUMENTS: tuple[Instrument, ...] = (
    _PC_PTSD5,
    _PCL5,
    _IESR,
    _ASRM,
    _DES2,
    _DASS21,
    _K6,
    _K10,
    _WHO5,
    _PSS10,
    _DSM_LEVEL1,
    _WHODAS12,
    _PQB,
)

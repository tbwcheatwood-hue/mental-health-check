"""Substance use, neurodevelopmental, and gambling screening definitions."""

from __future__ import annotations

from .builders import (
    YES_NO,
    freq_options,
    make_instrument,
    options_with_scores,
    source_details,
)
from .schema import (
    DemographicCutoff,
    EscalationLink,
    Instrument,
    ResponseOption,
    ScoringSpec,
    SeverityBand,
)

# ---------------------------------------------------------------- AUDIT-C
_AUDIT_C_ITEMS = (
    "How often do you have a drink containing alcohol?",
    "How many drinks containing alcohol do you have on a typical day when you are drinking?",
    "How often do you have six or more drinks on one occasion?",
)
_AUDIT_C_Q1 = freq_options(
    (
        "Never",
        "Monthly or less",
        "2-4 times a month",
        "2-3 times a week",
        "4 or more times a week",
    )
)
_AUDIT_C_Q2 = freq_options(("1 or 2", "3 or 4", "5 or 6", "7 to 9", "10 or more"))
_AUDIT_C_Q3 = freq_options(
    ("Never", "Less than monthly", "Monthly", "Weekly", "Daily or almost daily")
)
_AUDIT_C_SOURCE = source_details(
    instrument_name="Alcohol Use Disorders Identification Test – Consumption (AUDIT-C)",
    version="WHO AUDIT-C, 3 items",
    form_citation="World Health Organization, AUDIT-C brief alcohol screen (first three AUDIT consumption items).",
    form_url="https://www.who.int/publications/i/item/9789241547222",
    validation_citation="Bush K, Kivlahan DR, McDonell MB, Fihn SD, Bradley KA. The AUDIT alcohol consumption questions (AUDIT-C): an effective brief screening test for problem drinking. Arch Intern Med. 1998;158(16):1789-1795.",
    validation_url="https://pubmed.ncbi.nlm.nih.gov/11139839/",
    attribution="AUDIT-C was developed from the WHO AUDIT by Bush, Kivlahan, McDonell, Fihn, and Bradley.",
    reuse_terms="WHO AUDIT is free to reproduce for screening with attribution; AUDIT-C is published for free clinical and research use with attribution.",
    reuse_terms_source="WHO AUDIT manual and Bush et al. 1998.",
    scoring_note="Items are scored 0-4 and added for a total from 0 to 12. A score of 3 or more in women or 4 or more in men is commonly used as a positive screening cutoff; when sex is not entered, both cutoffs are shown.",
    wording_note="Three published AUDIT consumption items with their standard response choices.",
    license_status="Free to reproduce with attribution (WHO / Bush et al.)",
    recall_period="Past year",
    authors="Bush, Kivlahan, McDonell, Fihn, Bradley",
    year="1998",
)
_AUDIT_C = make_instrument(
    id="audit_c",
    short_name="AUDIT-C",
    title="Alcohol screen (AUDIT-C)",
    screen_name="Alcohol screen",
    home_description="Three questions about alcohol use over the past year.",
    question_stem="Please answer the following questions about your alcohol use in the past year.",
    items=_AUDIT_C_ITEMS,
    options=_AUDIT_C_Q1,
    question_options={1: _AUDIT_C_Q1, 2: _AUDIT_C_Q2, 3: _AUDIT_C_Q3},
    threshold=3,
    max_score=12,
    source=_AUDIT_C_SOURCE,
    category="Quick Triage",
    scoring=ScoringSpec(
        kind="sum",
        demographic_cutoffs=(
            DemographicCutoff("female", "women", 3),
            DemographicCutoff("male", "men", 4),
        ),
    ),
    escalations=(
        EscalationLink(
            "audit",
            "Continue to AUDIT →",
            prefill=((1, 1), (2, 2), (3, 3)),
        ),
    ),
    keywords=("alcohol", "drinking", "substance", "brief", "triage", "who"),
    estimated_minutes=1.0,
    brief_or_full="Brief",
    threshold_explainer="Each answer is scored from 0 to 4 and added for a total from 0 to 12. A score of 3 or more (women) or 4 or more (men) is at or above the follow-up threshold. This screen does not diagnose alcohol use disorder.",
)

# ---------------------------------------------------------------- AUDIT
_AUDIT_TOP_Q = freq_options(
    (
        "Never",
        "Monthly or less",
        "2-4 times a month",
        "2-3 times a week",
        "4 or more times a week",
    )
)
_AUDIT_Q2 = freq_options(("1 or 2", "3 or 4", "5 or 6", "7 to 9", "10 or more"))
_AUDIT_Q3 = freq_options(
    ("Never", "Less than monthly", "Monthly", "Weekly", "Daily or almost daily")
)
_AUDIT_Q4 = freq_options(
    ("Never", "Less than monthly", "Monthly", "Weekly", "Daily or almost daily")
)
_AUDIT_Q5 = freq_options(
    ("Never", "Less than monthly", "Monthly", "Weekly", "Daily or almost daily")
)
_AUDIT_Q6 = freq_options(
    ("Never", "Less than monthly", "Monthly", "Weekly", "Daily or almost daily")
)
_AUDIT_Q7 = freq_options(
    ("Never", "Less than monthly", "Monthly", "Weekly", "Daily or almost daily")
)
_AUDIT_Q8 = freq_options(
    ("Never", "Less than monthly", "Monthly", "Weekly", "Daily or almost daily")
)
_AUDIT_Q9 = options_with_scores(
    (
        (0, "No", 0),
        (1, "Yes, but not in the past year", 2),
        (2, "Yes, during the past year", 4),
    )
)
_AUDIT_Q10 = options_with_scores(
    (
        (0, "No", 0),
        (1, "Yes, but not in the past year", 2),
        (2, "Yes, during the past year", 4),
    )
)
_AUDIT_ITEMS = (
    "How often do you have a drink containing alcohol?",
    "How many drinks containing alcohol do you have on a typical day when you are drinking?",
    "How often do you have six or more drinks on one occasion?",
    "How often during the last year have you found that you were not able to stop drinking once you had started?",
    "How often during the last year have you failed to do what was normally expected of you because of drinking?",
    "How often during the last year have you needed a first drink in the morning to get yourself going after a heavy drinking session?",
    "How often during the last year have you had a feeling of guilt or remorse after drinking?",
    "How often during the last year have you been unable to remember what happened the night before because of your drinking?",
    "Have you or someone else been injured because of your drinking?",
    "Has a relative, friend, doctor, or other health care worker been concerned about your drinking or suggested you cut down?",
)
_AUDIT_SOURCE = source_details(
    instrument_name="Alcohol Use Disorders Identification Test (AUDIT)",
    version="WHO AUDIT, 10 items",
    form_citation="World Health Organization, The Alcohol Use Disorders Identification Test: Guidelines for Use in Primary Care (2nd ed., 2001).",
    form_url="https://www.who.int/publications/i/item/9789241547222",
    validation_citation="Saunders JB, Aasland OG, Babor TF, de la Fuente JR, Grant M. Development of the Alcohol Use Disorders Identification Test (AUDIT): WHO Collaborative Project on Early Detection of Persons with Harmful Alcohol Consumption—II. Addiction. 1993;88(6):791-804.",
    validation_url="https://pubmed.ncbi.nlm.nih.gov/8329970/",
    attribution="Developed by the World Health Organization; validated by Saunders, Aasland, Babor, de la Fuente, and Grant.",
    reuse_terms="WHO AUDIT is free to reproduce and use with attribution to WHO and the original authors.",
    reuse_terms_source="WHO AUDIT guidelines and Saunders et al. 1993.",
    scoring_note="Items 1-8 are scored 0-4; items 9-10 are scored 0, 2, or 4. The total is 0-40. Zones: 0-7, 8-15, 16-19, and 20-40.",
    wording_note="Ten standard WHO AUDIT items with the original response anchors; items 9 and 10 use the 0/2/4 weighted scoring.",
    license_status="Free to reproduce with attribution (WHO)",
    recall_period="Past year",
    authors="Saunders, Aasland, Babor, de la Fuente, Grant / WHO",
    year="1993",
)
_AUDIT = make_instrument(
    id="audit",
    short_name="AUDIT",
    title="Alcohol screen (AUDIT)",
    screen_name="Alcohol screen",
    home_description="Ten questions about alcohol use, consequences, and concern from others.",
    question_stem="Please answer the following questions about your alcohol use in the past year.",
    items=_AUDIT_ITEMS,
    options=_AUDIT_TOP_Q,
    question_options={
        1: _AUDIT_TOP_Q,
        2: _AUDIT_Q2,
        3: _AUDIT_Q3,
        4: _AUDIT_Q4,
        5: _AUDIT_Q5,
        6: _AUDIT_Q6,
        7: _AUDIT_Q7,
        8: _AUDIT_Q8,
        9: _AUDIT_Q9,
        10: _AUDIT_Q10,
    },
    threshold=8,
    max_score=40,
    source=_AUDIT_SOURCE,
    category="Substance Use",
    scoring=ScoringSpec(
        kind="sum",
        bands=(
            SeverityBand(0, 7, "Zone 1"),
            SeverityBand(8, 15, "Zone 2"),
            SeverityBand(16, 19, "Zone 3"),
            SeverityBand(20, 40, "Zone 4"),
        ),
    ),
    keywords=("alcohol", "drinking", "audit", "who", "substance"),
    estimated_minutes=2.0,
    brief_or_full="Full",
    threshold_explainer="Items 1-8 are scored 0 to 4 and items 9-10 are scored 0, 2, or 4. The total is 0 to 40. A score of 8 or higher is at or above the follow-up threshold. This screen does not diagnose alcohol use disorder.",
)

# ---------------------------------------------------------------- CAGE
_CAGE_ITEMS = (
    "Have you ever felt you should cut down on your drinking?",
    "Have people annoyed you by criticizing your drinking?",
    "Have you ever felt bad or guilty about your drinking?",
    "Have you ever had a drink first thing in the morning to steady your nerves or to get rid of a hangover (eye-opener)?",
)
_CAGE_SOURCE = source_details(
    instrument_name="CAGE Questionnaire",
    version="CAGE, 4 items (Ewing, 1984)",
    form_citation="Ewing JA. Detecting alcoholism: the CAGE questionnaire. JAMA. 1984;252(14):1905-1907.",
    form_url="https://pubmed.ncbi.nlm.nih.gov/6471323/",
    validation_citation="Ewing JA. Detecting alcoholism: the CAGE questionnaire. JAMA. 1984;252(14):1905-1907.",
    validation_url="https://pubmed.ncbi.nlm.nih.gov/6471323/",
    attribution="Developed by John A. Ewing; CAGE is a widely reproduced public screening questionnaire.",
    reuse_terms="Free to reproduce for clinical screening and research with attribution to Ewing (1984).",
    reuse_terms_source="Ewing 1984 and common public-domain clinical forms.",
    scoring_note="Each yes answer is scored 1 and each no answer is scored 0. The total is 0-4; a score of 2 or higher is commonly used as a positive screen.",
    wording_note="Four standard CAGE yes/no questions.",
    license_status="Free to reproduce with attribution",
    recall_period="Lifetime",
    authors="John A. Ewing",
    year="1984",
)
_CAGE = make_instrument(
    id="cage",
    short_name="CAGE",
    title="Alcohol screen (CAGE)",
    screen_name="Alcohol screen",
    home_description="Four yes/no questions about drinking and concern from others.",
    question_stem="Please answer yes or no to each question about your drinking.",
    items=_CAGE_ITEMS,
    options=YES_NO,
    threshold=2,
    max_score=4,
    source=_CAGE_SOURCE,
    category="Substance Use",
    scoring=ScoringSpec(kind="sum"),
    keywords=("alcohol", "drinking", "cage", "substance", "brief"),
    estimated_minutes=1.0,
    brief_or_full="Brief",
    threshold_explainer="Each yes answer scores 1 and each no answer scores 0. The total is 0 to 4. A score of 2 or higher is at or above the follow-up threshold. This screen does not diagnose alcohol use disorder.",
)

# ---------------------------------------------------------------- CAGE-AID
_CAGE_AID_ITEMS = (
    "Have you ever felt you should cut down on your drinking or drug use?",
    "Have people annoyed you by criticizing your drinking or drug use?",
    "Have you ever felt bad or guilty about your drinking or drug use?",
    "Have you ever had a drink or used a drug first thing in the morning to steady your nerves or to get rid of a hangover?",
)
_CAGE_AID_SOURCE = source_details(
    instrument_name="CAGE Adapted to Include Drugs (CAGE-AID)",
    version="CAGE-AID, 4 items (Brown & Rounds, 1995)",
    form_citation="Brown RL, Rounds LA. Conjoint screening questionnaires for alcohol and other drug abuse: criterion validity in a primary care practice. Wis Med J. 1995;94(3):135-140.",
    form_url="https://pubmed.ncbi.nlm.nih.gov/7719785/",
    validation_citation="Brown RL, Rounds LA. Conjoint screening questionnaires for alcohol and other drug abuse: criterion validity in a primary care practice. Wis Med J. 1995;94(3):135-140.",
    validation_url="https://pubmed.ncbi.nlm.nih.gov/7719785/",
    attribution="Adapted from the CAGE questionnaire by Brown and Rounds to include alcohol and other drugs.",
    reuse_terms="Free to reproduce for clinical screening and research with attribution to Brown and Rounds (1995).",
    reuse_terms_source="Brown and Rounds 1995.",
    scoring_note="Each yes answer is scored 1 and each no answer is scored 0. The total is 0-4; a score of 2 or higher is commonly used as a positive screen.",
    wording_note="Four CAGE-AID yes/no questions that include alcohol and other drug use.",
    license_status="Free to reproduce with attribution",
    recall_period="Lifetime",
    authors="Brown, Rounds",
    year="1995",
)
_CAGE_AID = make_instrument(
    id="cage_aid",
    short_name="CAGE-AID",
    title="Alcohol and drug screen (CAGE-AID)",
    screen_name="Alcohol and drug screen",
    home_description="Four yes/no questions about drinking or drug use.",
    question_stem="Please answer yes or no to each question about your drinking or drug use.",
    items=_CAGE_AID_ITEMS,
    options=YES_NO,
    threshold=2,
    max_score=4,
    source=_CAGE_AID_SOURCE,
    category="Substance Use",
    scoring=ScoringSpec(kind="sum"),
    keywords=("alcohol", "drugs", "substance", "cage", "brief"),
    estimated_minutes=1.0,
    brief_or_full="Brief",
    threshold_explainer="Each yes answer scores 1 and each no answer scores 0. The total is 0 to 4. A score of 2 or higher is at or above the follow-up threshold. This screen does not diagnose a substance use disorder.",
)

# ---------------------------------------------------------------- TAPS-1
_TAPS1_FREQ = options_with_scores(
    (
        (0, "Never", 0),
        (1, "Less than monthly", 1),
        (2, "Monthly", 1),
        (3, "Weekly", 1),
        (4, "Daily or almost daily", 1),
    )
)
_TAPS1_ITEMS = (
    "In the past 12 months, how often have you used any tobacco product (for example, cigarettes, e-cigarettes, cigars, pipes, or smokeless tobacco)?",
    "In the past 12 months, how often have you had 4 or more drinks containing alcohol in one day? (5 or more for men; one standard drink is about one small glass of wine, one beer, or one single shot of liquor.)",
    "In the past 12 months, how often have you used a prescription drug in a way other than prescribed or because of how it made you feel?",
    "In the past 12 months, how often have you used an illegal drug (for example, marijuana, cocaine or crack, heroin, methamphetamine, hallucinogens, or ecstasy/MDMA)?",
)
_TAPS1_SOURCE = source_details(
    instrument_name="Tobacco, Alcohol, Prescription medication, and other Substance use screener – 1 (TAPS-1)",
    version="TAPS-1, 4 items (NIDA / WHO ASSIST-derived)",
    form_citation="National Institute on Drug Abuse (NIDA). TAPS Tool: Tobacco, Alcohol, Prescription medication, and other Substance use screening instrument.",
    form_url="https://nida.nih.gov/nidamed-medical-health-professionals/screening-tools-resources/chart-screening-tools",
    validation_citation="McNeely J, Wu LT, Subramaniam G, et al. Performance of the Tobacco, Alcohol, Prescription medication, and other Substance use (TAPS) tool for substance use screening in primary care patients. Ann Intern Med. 2016;165(10):690-699.",
    validation_url="https://pubmed.ncbi.nlm.nih.gov/27595276/",
    attribution="Developed by the National Institute on Drug Abuse (NIDA) and collaborators; TAPS-1 is a public-domain brief screen.",
    reuse_terms="Public domain U.S. Government instrument; free to reproduce and use without permission.",
    reuse_terms_source="NIDA TAPS Tool materials.",
    scoring_note="Each item has five past-12-month frequency choices: Never, Less than monthly, Monthly, Weekly, or Daily or almost daily. Never scores 0 and any use response scores 1. The total counts substance categories used, from 0 to 4; any use (1 or higher) is a positive brief screen.",
    wording_note="Four past-12-month TAPS-1 frequency questions covering tobacco, alcohol, prescription drugs, and illegal drugs, with the official five frequency response choices.",
    license_status="Public domain (U.S. Government / NIDA)",
    recall_period="Past 12 months",
    authors="NIDA / McNeely et al.",
    year="2013",
)
_TAPS1 = make_instrument(
    id="taps1",
    short_name="TAPS-1",
    title="Substance use screen (TAPS-1)",
    screen_name="Substance use screen",
    home_description="Four questions about past-year tobacco, alcohol, prescription drug, and illegal drug use.",
    question_stem="In the past 12 months, how often have you used each of the following substances?",
    items=_TAPS1_ITEMS,
    options=_TAPS1_FREQ,
    threshold=1,
    max_score=4,
    source=_TAPS1_SOURCE,
    category="Substance Use",
    scoring=ScoringSpec(kind="sum"),
    keywords=("tobacco", "alcohol", "drugs", "substance", "taps", "nida", "brief"),
    estimated_minutes=1.0,
    brief_or_full="Brief",
    threshold_explainer="Never scores 0 and any use response (Less than monthly through Daily or almost daily) scores 1. The total is 0 to 4. Any use (1 or higher) is at or above the follow-up threshold. This screen does not diagnose a substance use disorder.",
)

# ---------------------------------------------------------------- FTND
_FTND_Q1 = options_with_scores(
    (
        (0, "After 60 minutes", 0),
        (1, "31-60 minutes", 1),
        (2, "6-30 minutes", 2),
        (3, "Within 5 minutes", 3),
    )
)
_FTND_Q2 = options_with_scores(((0, "No", 0), (1, "Yes", 1)))
_FTND_Q3 = options_with_scores(
    (
        (0, "The first one in the morning", 1),
        (1, "All others", 0),
    )
)
_FTND_Q4 = options_with_scores(
    (
        (0, "10 or fewer", 0),
        (1, "11-20", 1),
        (2, "21-30", 2),
        (3, "31 or more", 3),
    )
)
_FTND_Q5 = options_with_scores(((0, "No", 0), (1, "Yes", 1)))
_FTND_Q6 = options_with_scores(((0, "No", 0), (1, "Yes", 1)))
_FTND_ITEMS = (
    "How soon after you wake up do you smoke your first cigarette?",
    "Do you find it difficult to refrain from smoking in places where it is forbidden?",
    "Which cigarette would you hate most to give up?",
    "How many cigarettes per day do you smoke?",
    "Do you smoke more frequently during the first hours after waking than during the rest of the day?",
    "Do you smoke when you are so ill that you are in bed most of the day?",
)
_FTND_SOURCE = source_details(
    instrument_name="Fagerström Test for Nicotine Dependence (FTND)",
    version="FTND, 6 items (Heatherton et al., 1991)",
    form_citation="Heatherton TF, Kozlowski LT, Frecker RC, Fagerström KO. The Fagerström Test for Nicotine Dependence: a revision of the Fagerström Tolerance Questionnaire. Br J Addict. 1991;86(9):1119-1127.",
    form_url="https://pubmed.ncbi.nlm.nih.gov/1932883/",
    validation_citation="Heatherton TF, Kozlowski LT, Frecker RC, Fagerström KO. The Fagerström Test for Nicotine Dependence: a revision of the Fagerström Tolerance Questionnaire. Br J Addict. 1991;86(9):1119-1127.",
    validation_url="https://pubmed.ncbi.nlm.nih.gov/1932883/",
    attribution="Developed by Heatherton, Kozlowski, Frecker, and Fagerström (1991).",
    reuse_terms="Free to reproduce for clinical and research use with attribution to the original authors.",
    reuse_terms_source="Heatherton et al. 1991.",
    scoring_note="Six weighted items are added for a total from 0 to 10. Bands: 0-2 very low, 3-4 low, 5-7 moderate, and 8-10 high dependence.",
    wording_note="Six standard FTND questions with item-specific weighted response options.",
    license_status="Free to reproduce with attribution",
    recall_period="Current smoking",
    authors="Heatherton, Kozlowski, Frecker, Fagerström",
    year="1991",
)
_FTND = make_instrument(
    id="ftnd",
    short_name="FTND",
    title="Nicotine dependence screen (FTND)",
    screen_name="Nicotine dependence screen",
    home_description="Six weighted questions about smoking and nicotine dependence.",
    question_stem="Please answer the following questions about your smoking.",
    items=_FTND_ITEMS,
    options=_FTND_Q1,
    question_options={
        1: _FTND_Q1,
        2: _FTND_Q2,
        3: _FTND_Q3,
        4: _FTND_Q4,
        5: _FTND_Q5,
        6: _FTND_Q6,
    },
    threshold=4,
    max_score=10,
    source=_FTND_SOURCE,
    category="Substance Use",
    scoring=ScoringSpec(
        kind="sum",
        bands=(
            SeverityBand(0, 2, "Very low"),
            SeverityBand(3, 4, "Low"),
            SeverityBand(5, 7, "Moderate"),
            SeverityBand(8, 10, "High"),
        ),
    ),
    keywords=("smoking", "tobacco", "nicotine", "substance", "ftnd"),
    estimated_minutes=1.5,
    brief_or_full="Brief",
    threshold_explainer="Each item has weighted response scores. The total is 0 to 10. A score of 4 or higher is at or above the follow-up threshold. This screen does not diagnose nicotine dependence.",
)

# ---------------------------------------------------------------- DAST-10
_DAST10_ITEMS = (
    "Have you used drugs other than those required for medical reasons?",
    "Do you abuse more than one drug at a time?",
    "Are you always able to stop using drugs when you want to?",
    "Have you had 'blackouts' or 'flashbacks' as a result of drug use?",
    "Do you ever feel bad or guilty about your drug use?",
    "Does your spouse (or parents) ever complain about your involvement with drugs?",
    "Have you neglected your family because of your use of drugs?",
    "Have you engaged in illegal activities in order to obtain drugs?",
    "Have you ever experienced withdrawal symptoms (felt sick) when you stopped taking drugs?",
    "Have you had medical problems as a result of your drug use (e.g., memory loss, hepatitis, convulsions, bleeding)?",
)
_DAST10_SOURCE = source_details(
    instrument_name="Drug Abuse Screening Test – 10 item (DAST-10)",
    version="DAST-10, 10 items (Skinner, 1982)",
    form_citation="Skinner HA. The Drug Abuse Screening Test. Addict Behav. 1982;7(4):363-371.",
    form_url="https://pubmed.ncbi.nlm.nih.gov/7183189/",
    validation_citation="Yudko E, Lozhkina O, Fouts A. A comprehensive review of the psychometric properties of the Drug Abuse Screening Test. J Subst Abuse Treat. 2007;32(2):189-198.",
    validation_url="https://pubmed.ncbi.nlm.nih.gov/17306727/",
    attribution="Developed by Harvey A. Skinner (1982); DAST-10 is reproduced for screening with attribution.",
    reuse_terms="Free to reproduce for clinical and research purposes with attribution to Skinner (1982).",
    reuse_terms_source="Skinner 1982 and public DAST-10 forms.",
    scoring_note="Each yes answer is scored 1 except item 3, which is reverse-scored. The total is 0-10. A score of 3 or higher is commonly used as a positive screen; bands are 0-2, 3-5, 6-8, and 9-10.",
    wording_note="Ten standard DAST-10 yes/no questions with item 3 worded in the reverse direction.",
    license_status="Free to reproduce with attribution",
    recall_period="Past 12 months",
    authors="Harvey A. Skinner",
    year="1982",
)
_DAST10 = make_instrument(
    id="dast10",
    short_name="DAST-10",
    title="Drug use screen (DAST-10)",
    screen_name="Drug use screen",
    home_description="Ten yes/no questions about drug use and its consequences.",
    question_stem="Please answer yes or no to the following questions about your drug use in the past 12 months.",
    items=_DAST10_ITEMS,
    options=YES_NO,
    threshold=3,
    max_score=10,
    source=_DAST10_SOURCE,
    category="Substance Use",
    scoring=ScoringSpec(
        kind="sum",
        reverse_items=(3,),
        bands=(
            SeverityBand(0, 2, "No problems reported"),
            SeverityBand(3, 5, "Mild problems"),
            SeverityBand(6, 8, "Moderate problems"),
            SeverityBand(9, 10, "Substantial problems"),
        ),
    ),
    keywords=("drugs", "substance", "dast", "brief"),
    estimated_minutes=1.5,
    brief_or_full="Brief",
    threshold_explainer="Items are scored 0 or 1, with item 3 reverse-scored. The total is 0 to 10. A score of 3 or higher is at or above the follow-up threshold. This screen does not diagnose a substance use disorder.",
)

# ---------------------------------------------------------------- CUDIT-R
_CUDIT_R_Q1 = freq_options(("Never", "Monthly or less", "2-4 times a month", "2-3 times a week", "4 or more times a week"))
_CUDIT_R_Q2 = freq_options(("Less than 1", "1 or 2", "3 or 4", "5 or 6", "7 or more"))
_CUDIT_R_LIKERT = freq_options(("Never", "Less than monthly", "Monthly", "Weekly", "Daily or almost daily"))
_CUDIT_R_Q8 = options_with_scores(
    (
        (0, "Never", 0),
        (2, "Yes, but not in the past 6 months", 2),
        (4, "Yes, during the past 6 months", 4),
    )
)
_CUDIT_R_ITEMS = (
    "How often do you use cannabis?",
    "How many hours were you 'stoned' on a typical day when you had been using cannabis?",
    "How often during the past 6 months did you find that you were not able to stop using cannabis once you had started?",
    "How often during the past 6 months did you fail to do what was normally expected from you because of using cannabis?",
    "How often in the past 6 months have you devoted a great deal of your time to getting, using, or recovering from cannabis?",
    "How often in the past 6 months have you had a problem with your memory or concentration after using cannabis?",
    "How often do you use cannabis in situations that could be physically hazardous, such as driving, operating machinery, or caring for children?",
    "Have you ever thought about cutting down, or stopping, your use of cannabis?",
)
_CUDIT_R_SOURCE = source_details(
    instrument_name="Cannabis Use Disorders Identification Test – Revised (CUDIT-R)",
    version="CUDIT-R, 8 items (Adamson et al., 2010)",
    form_citation="Adamson SJ, Kay-Lambkin FJ, Baker AL, et al. An improved brief measure of cannabis misuse: the Cannabis Use Disorders Identification Test-Revised (CUDIT-R). Drug Alcohol Depend. 2010;110(1-2):137-143.",
    form_url="https://pubmed.ncbi.nlm.nih.gov/20406522/",
    validation_citation="Adamson SJ, Kay-Lambkin FJ, Baker AL, et al. An improved brief measure of cannabis misuse: the Cannabis Use Disorders Identification Test-Revised (CUDIT-R). Drug Alcohol Depend. 2010;110(1-2):137-143.",
    validation_url="https://pubmed.ncbi.nlm.nih.gov/20406522/",
    attribution="Developed by Adamson, Kay-Lambkin, Baker, and colleagues (2010).",
    reuse_terms="Free to reproduce for clinical and research use with attribution to the original authors.",
    reuse_terms_source="Adamson et al. 2010.",
    scoring_note="Items 1-7 are scored 0-4 with their published item-specific anchors; item 8 is scored 0, 2, or 4. The total is 0-32. Scores of 8 or higher indicate hazardous use and 12 or higher indicate possible cannabis use disorder range.",
    wording_note="Eight standard CUDIT-R questions with item-specific response anchors (frequency, hours, and the 0/2/4 cut-down item).",
    license_status="Free to reproduce with attribution",
    recall_period="Past 6 months (item 1 current use; item 8 lifetime with 6-month recency)",
    authors="Adamson, Kay-Lambkin, Baker, et al.",
    year="2010",
)
_CUDIT_R = make_instrument(
    id="cudit_r",
    short_name="CUDIT-R",
    title="Cannabis screen (CUDIT-R)",
    screen_name="Cannabis screen",
    home_description="Eight questions about cannabis use and its effects over the past 6 months.",
    question_stem="Please answer the following questions about your cannabis use over the past 6 months.",
    items=_CUDIT_R_ITEMS,
    options=_CUDIT_R_Q1,
    question_options={
        1: _CUDIT_R_Q1,
        2: _CUDIT_R_Q2,
        3: _CUDIT_R_LIKERT,
        4: _CUDIT_R_LIKERT,
        5: _CUDIT_R_LIKERT,
        6: _CUDIT_R_LIKERT,
        7: _CUDIT_R_LIKERT,
        8: _CUDIT_R_Q8,
    },
    threshold=8,
    max_score=32,
    source=_CUDIT_R_SOURCE,
    category="Substance Use",
    scoring=ScoringSpec(
        kind="sum",
        bands=(
            SeverityBand(0, 7, "Low risk"),
            SeverityBand(8, 11, "Hazardous use"),
            SeverityBand(12, 32, "Possible cannabis use disorder range"),
        ),
    ),
    keywords=("cannabis", "marijuana", "substance", "cudit", "brief"),
    estimated_minutes=1.5,
    brief_or_full="Brief",
    threshold_explainer="Items 1-7 are scored 0 to 4 and item 8 is scored 0, 2, or 4. The total is 0 to 32. A score of 8 or higher is at or above the follow-up threshold. This screen does not diagnose a cannabis use disorder.",
)

# ---------------------------------------------------------------- BBGS
_BBGS_ITEMS = (
    "During the past 12 months, have you become restless, irritable or anxious when trying to stop or cut down on gambling?",
    "During the past 12 months, have you tried to keep your family or friends from knowing how much you gambled?",
    "During the past 12 months did you have such financial trouble as a result of your gambling that you had to get help with living expenses from family, friends or welfare?",
)
_BBGS_SOURCE = source_details(
    instrument_name="Brief Biosocial Gambling Screen (BBGS)",
    version="BBGS, 3 items (Gebauer et al., 2010)",
    form_citation="Gebauer L, LaBrie RA, Shaffer HJ. Optimizing DSM-IV-TR classification accuracy: a brief biosocial screen for detecting current gambling disorders among gamblers in the general household population. Can J Psychiatry. 2010;55(2):82-90.",
    form_url="https://pubmed.ncbi.nlm.nih.gov/20181303/",
    validation_citation="Gebauer L, LaBrie RA, Shaffer HJ. Optimizing DSM-IV-TR classification accuracy: a brief biosocial screen for detecting current gambling disorders among gamblers in the general household population. Can J Psychiatry. 2010;55(2):82-90.",
    validation_url="https://pubmed.ncbi.nlm.nih.gov/20181303/",
    attribution="Developed by Gebauer, LaBrie, and Shaffer (2010).",
    reuse_terms="Free to reproduce for clinical and research use with attribution to the original authors.",
    reuse_terms_source="Gebauer et al. 2010.",
    scoring_note="Each yes answer is scored 1 and each no answer is scored 0. The total is 0-3; any yes answer (1 or higher) is a positive screen.",
    wording_note="Three standard BBGS yes/no questions about gambling behavior and consequences.",
    license_status="Free to reproduce with attribution",
    recall_period="Past 12 months",
    authors="Gebauer, LaBrie, Shaffer",
    year="2010",
)
_BBGS = make_instrument(
    id="bbgs",
    short_name="BBGS",
    title="Gambling screen (BBGS)",
    screen_name="Gambling screen",
    home_description="Three yes/no questions about gambling behavior and consequences.",
    question_stem="Please answer yes or no to each question about your gambling in the past 12 months.",
    items=_BBGS_ITEMS,
    options=YES_NO,
    threshold=1,
    max_score=3,
    source=_BBGS_SOURCE,
    category="Substance Use",
    scoring=ScoringSpec(kind="sum"),
    keywords=("gambling", "betting", "substance", "bbgs", "brief"),
    estimated_minutes=1.0,
    brief_or_full="Brief",
    threshold_explainer="Each yes answer scores 1 and each no answer scores 0. The total is 0 to 3. Any yes answer (1 or higher) is at or above the follow-up threshold. This screen does not diagnose a gambling disorder.",
)

# ---------------------------------------------------------------- AQ-10
_AQ10_BASE = (
    ResponseOption(0, "Definitely agree"),
    ResponseOption(1, "Slightly agree"),
    ResponseOption(2, "Slightly disagree"),
    ResponseOption(3, "Definitely disagree"),
)
_AQ10_AGREE_ITEMS = (1, 7, 8, 9, 10)

def _aq10_question_options(number: int) -> tuple[ResponseOption, ...]:
    agree = number in _AQ10_AGREE_ITEMS
    return tuple(
        ResponseOption(
            option.value,
            option.label,
            score=1 if (option.value <= 1) == agree else 0,
        )
        for option in _AQ10_BASE
    )

_AQ10_ITEMS = (
    "I often notice small sounds when others do not.",
    "I usually concentrate more on the whole picture rather than the small details.",
    "I find it easy to do more than one thing at once.",
    "If there is an interruption, I can switch back to what I was doing very quickly.",
    "I find it easy to work out what someone is thinking or feeling just by looking at their face.",
    "I know how to tell if someone listening to me is getting bored.",
    "When I am reading a story, I find it difficult to work out the characters' intentions.",
    "I like to collect information about categories of things (e.g., car types, bird types, train types, plant types).",
    "I find it difficult to work out people's intentions.",
    "I find it difficult to imagine what it would be like to be someone else.",
)
_AQ10_SOURCE = source_details(
    instrument_name="Autism-Spectrum Quotient – 10 item adult version (AQ-10)",
    version="AQ-10, 10 items (Allison, Auyeung & Baron-Cohen, 2012)",
    form_citation="Allison C, Auyeung B, Baron-Cohen S. Toward brief 'red flags' for autism screening: the Short Autism Spectrum Quotient and the Short Quantitative Checklist in 1,000 cases and 3,000 controls. J Am Acad Child Adolesc Psychiatry. 2012;51(2):202-212.",
    form_url="https://www.autismresearchcentre.com/tests/aq10/",
    validation_citation="Allison C, Auyeung B, Baron-Cohen S. Toward brief 'red flags' for autism screening: the Short Autism Spectrum Quotient and the Short Quantitative Checklist in 1,000 cases and 3,000 controls. J Am Acad Child Adolesc Psychiatry. 2012;51(2):202-212.",
    validation_url="https://pubmed.ncbi.nlm.nih.gov/22265366/",
    attribution="Developed by Allison, Auyeung, and Baron-Cohen at the Autism Research Centre, University of Cambridge; adapted from the Autism-Spectrum Quotient by Baron-Cohen et al.",
    reuse_terms="Free to use for research and clinical screening with attribution to the Autism Research Centre and original authors.",
    reuse_terms_source="Autism Research Centre AQ-10 information.",
    scoring_note="Each item is scored 1 when the response reflects the autism-trait direction and 0 otherwise. The total is 0-10; a score of 6 or higher is a positive screening result.",
    wording_note="Ten AQ-10 adult questions with agree/disagree polarity scoring.",
    license_status="Free to reproduce with attribution (Autism Research Centre)",
    recall_period="Current",
    authors="Allison, Auyeung, Baron-Cohen",
    year="2012",
)
_AQ10 = make_instrument(
    id="aq10",
    short_name="AQ-10",
    title="Autism spectrum screen (AQ-10, adult)",
    screen_name="Autism spectrum screen",
    home_description="Ten agree/disagree questions used as a brief adult autism spectrum screen.",
    question_stem="Please choose the response that best describes how much you agree or disagree with each statement.",
    items=_AQ10_ITEMS,
    options=_AQ10_BASE,
    question_options={number: _aq10_question_options(number) for number in range(1, 11)},
    threshold=6,
    max_score=10,
    source=_AQ10_SOURCE,
    category="Neurodevelopmental",
    scoring=ScoringSpec(kind="sum"),
    keywords=("autism", "aq10", "social", "neurodevelopmental", "brief"),
    estimated_minutes=2.0,
    brief_or_full="Brief",
    threshold_explainer="Each answer is scored 1 when it matches the autism-trait direction and 0 otherwise. The total is 0 to 10. A score of 6 or higher is at or above the follow-up threshold. This screen does not diagnose autism.",
)

# ---------------------------------------------------------------- ASRS-v1.1 Part A
_ASRS_OPTIONS = freq_options(("Never", "Rarely", "Sometimes", "Often", "Very often"))
_ASRS_ITEMS = (
    "How often do you have trouble wrapping up the final details of a project, once the challenging parts have been done?",
    "How often do you have difficulty getting things in order when you have to do a task that requires organization?",
    "How often do you have problems remembering appointments or obligations?",
    "When you have a task that requires a lot of thought, how often do you avoid or delay getting started?",
    "How often do you fidget or squirm with your hands or feet when you have to sit down for a long time?",
    "How often do you feel overly active and compelled to do things, like you were driven by a motor?",
)
_ASRS_SOURCE = source_details(
    instrument_name="Adult ADHD Self-Report Scale symptom checklist v1.1 – Part A (ASRS-v1.1 Part A)",
    version="ASRS-v1.1 Part A, 6 items",
    form_citation="World Health Organization (WHO), Harvard Medical School, and New York University. Adult ADHD Self-Report Scale symptom checklist v1.1 (ASRS-v1.1).",
    form_url="https://www.hcp.med.harvard.edu/ncs/asrs.php",
    validation_citation="Kessler RC, Adler L, Ames M, et al. The World Health Organization Adult ADHD Self-Report Scale (ASRS): a short screening scale for use in the general population. Psychol Med. 2005;35(2):245-256.",
    validation_url="https://pubmed.ncbi.nlm.nih.gov/15841682/",
    attribution="ASRS-v1.1 was developed by the World Health Organization, Harvard Medical School, and New York University. Used with the required attribution notice.",
    reuse_terms="Free to use with the mandatory WHO / Harvard Medical School / New York University attribution notice and without modification of item wording.",
    reuse_terms_source="ASRS-v1.1 official form attribution notice.",
    scoring_note="Six items are scored 0-4. Items 1-3 meet the threshold at Sometimes (2), and items 4-6 meet the threshold at Often (3). Four or more threshold items is a positive screening result.",
    wording_note="Six ASRS-v1.1 Part A questions with 0-4 frequency anchors and item-specific shaded-box thresholds.",
    license_status="Free to use with mandatory WHO / Harvard / NYU attribution notice",
    recall_period="Past 6 months",
    authors="World Health Organization, Harvard Medical School, New York University",
    year="2005",
)
_ASRS_A = make_instrument(
    id="asrs_a",
    short_name="ASRS-v1.1 Part A",
    title="Adult ADHD screen (ASRS-v1.1 Part A)",
    screen_name="Adult ADHD screen",
    home_description="Six questions about attention, organization, and activity over the past 6 months.",
    question_stem="Please answer the following questions about how often you experience each symptom over the past 6 months.",
    items=_ASRS_ITEMS,
    options=_ASRS_OPTIONS,
    threshold=4,
    max_score=6,
    source=_ASRS_SOURCE,
    category="Neurodevelopmental",
    scoring=ScoringSpec(
        kind="cutoff_count",
        item_cutoffs=((1, 2), (2, 2), (3, 2), (4, 3), (5, 3), (6, 3)),
    ),
    keywords=("adhd", "attention", "focus", "asrs", "neurodevelopmental", "brief"),
    estimated_minutes=1.5,
    brief_or_full="Brief",
    threshold_explainer="Each item is checked against its shaded-box threshold: items 1-3 at Sometimes or higher, items 4-6 at Often or higher. Four or more items meeting threshold is at or above the follow-up threshold. This screen does not diagnose ADHD.",
)

INSTRUMENTS: tuple[Instrument, ...] = (
    _AUDIT_C,
    _AUDIT,
    _CAGE,
    _CAGE_AID,
    _TAPS1,
    _FTND,
    _DAST10,
    _CUDIT_R,
    _BBGS,
    _AQ10,
    _ASRS_A,
)

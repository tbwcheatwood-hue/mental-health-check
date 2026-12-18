# Sources and reuse terms

Mental Health Check uses two short, published screening instruments. It
reproduces only their two questions, the two-week question stem, and the four
response choices. It does not reproduce the PHQ-9, GAD-7, or any diagnostic
manual.

Checked against the sources below on 2026-12-18.

| Screen | Instrument and source | Version | Scoring | Attribution and reuse terms |
| --- | --- | --- | --- | --- |
| Depression | **PHQ-2**. NIH National Library of Medicine, Common Data Elements, [Patient Health Questionnaire-2 (PHQ-2)](https://cde.nlm.nih.gov/formView?tinyId=XJzVz1TZDe). Validation: Kroenke K, Spitzer RL, Williams JB. *The Patient Health Questionnaire-2: validity of a two-item depression screener.* Med Care. 2003;41(11):1284-1292. [PubMed 14583691](https://pubmed.ncbi.nlm.nih.gov/14583691/). | NLM record v1.0 2014Jul2 (NIDA) | Each item 0-3; sum 0-6; cut-off 3 is the optimal screening cut-point. This app calls 3 the follow-up threshold. | Developed by Drs. R.L. Spitzer, J.B.W. Williams, K. Kroenke and colleagues, with an educational grant from Pfizer, Inc. NLM record: "No permission required to reproduce, translate, display or distribute." It also says: "Form is copyrighted, but can be freely used." |
| Anxiety | **GAD-2**. NCCMH, *IAPT Manual – Appendices and Helpful Resources*, section 3.1, p. 33 ([PDF](https://www.rcpsych.ac.uk/docs/default-source/improving-care/nccmh/iapt/nccmh-iapt-manual-appendices-helpful-resources-v2.pdf#page=33)). Validation: Kroenke K, Spitzer RL, Williams JB, Monahan PO, Löwe B. *Anxiety disorders in primary care: prevalence, impairment, comorbidity, and detection.* Ann Intern Med. 2007;146(5):317-325. [PubMed 17339617](https://pubmed.ncbi.nlm.nih.gov/17339617/). | GAD-2 as published in 2007; reproduced in the NCCMH appendix PDF created December 2019 | Each item 0-3; sum 0-6; source cut-off is 3 or higher. This app calls 3 the follow-up threshold. | GAD-2 is based on the GAD-7, developed by Drs. Robert L. Spitzer, Janet B.W. Williams, Kurt Kroenke and colleagues, with an educational grant from Pfizer Inc. GAD-7 form (CAMH) and the GAD-2 acknowledgement (University of Washington National HIV Curriculum): "No permission required to reproduce, translate, display or distribute." |

## Exact wording notes

- **PHQ-2** uses the NLM form preview: stem "Over the last 2 weeks, how often
  have you been bothered by any of the following problems?"; items "Little
  interest or pleasure in doing things" and "Feeling down, depressed, or
  hopeless"; responses "Not at all", "Several days", "More than 1/2 the days",
  and "Nearly every day". The "1/2" form is kept verbatim from that preview.
- **GAD-2** uses the rendered page 33 of the NCCMH appendix: stem "Over the last
  2 weeks, how often have you been bothered by the following problems?"; items
  "Feeling nervous, anxious, or on edge" and "Not being able to stop or control
  worrying"; responses "Not at all", "Several days", "More than half the days",
  and "Nearly every day". The page says: "The cut-off score for a positive
  screening response is ≥3." The app says "at or above the follow-up
  threshold" and does not use the word "positive" in results.
- The GAD-7 form from CAMH is
  <https://www.camh.ca/-/media/files/gad-7_english-pdf.pdf>. The GAD-2
  acknowledgement is at
  <https://www.hiv.uw.edu/page/mental-health-screening/gad-2>. The AHRQ
  GAD-2 form (<https://integrationacademy.ahrq.gov/sites/default/files/2020-07/GAD-2.pdf>)
  was also checked for the item and response wording.
- URLs are printed inside the app's "View source" panel. The app does not open
  a browser, fetch a page, or send answers anywhere.

## Original structured reference material

The files `mental_health_check/data/dsm_schemas.json` and
`mental_health_check/data/cross_cutting.json` are original preparation aids
written for this app. They contain plain-language summaries, checkbox and count
rules, status gates, differential discussion prompts, context notes, and
plain-language Stage 1/functioning items. They are not copied from a manual and
are not a diagnostic authority. The schema carries a non-diagnostic notice, and
the evaluator never presents output as a diagnosis. ICD-10-CM codes are shown
for recording format only; verify codes against current official code sources
for billing or records.

## What the app does not use

- **DSM-5-TR:** background context only. The attached PDF and its attachment
  folder are not copied, read by the app, shipped in the repository or
  installed app, or used as a scoring engine or content bundle. No diagnostic
  criteria are copied from it. The app does not imply endorsement by the
  American Psychiatric Association. A user may optionally link a path to their
  own local PDF for personal page references, and the app writes only a small
  local JSON index after an explicit save action.
- **No invented questionnaire:** diagnostic rules are not turned into a
  self-administered yes/no diagnostic interview; the structured workbench is an
  explicit reference and evaluation prep aid, checked item by item with
  missing answers never counted as met, and PHQ-9/GAD-7 items are not added.
- **No severity, percentage, diagnosis, or ranking in screener results:** the
  PHQ-2 and GAD-2 results are the sum (0-6) and whether it is at or above the
  follow-up threshold. The workbench's mild/moderate/severe-style specifier
  labels are reference vocabulary for clinician discussion, not a diagnosis
  issued by the app.
- **No AI or model:** scoring and evaluation are fixed local logic.

## Release requirement

A qualified clinician must review the wording, score interpretation, reference
checklists, and urgent-help flow before this app is released to the public.

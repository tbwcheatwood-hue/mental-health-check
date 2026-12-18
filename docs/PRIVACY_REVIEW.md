# Privacy and Safety Review

Review date: 2026-12-18

## Scope

This is an independent code and privacy review of `mental_health_check/` and
its tests. It covers the v1 desktop app only: local storage, network use,
logging, clipboard behavior, in-memory answer clearing, urgent-help content,
result wording, and shipped content.

It is **not** a clinical review and **not** a clean-Linux-install
certification. It does not review the launcher, packaging, README, legal
compliance, or the Android port. A qualified clinician must still review the
wording, score interpretation, and urgent-help flow before public release.

## Verified checks

Command run from `mental-health-check/`:

```sh
python3 -m unittest discover -s tests -p 'test_privacy_safety.py' -v
```

Final result after fix: **14 passed (14 tests)**. The reviewer initially found
one defect; it is recorded as resolved below. All privacy and safety checks
pass.

| Area | Test(s) | Result |
| --- | --- | --- |
| No network, persistence, logging, process-launch, or AI-client imports; import allowlist | `StaticPackageSafetyTests.test_package_imports_are_allowlisted_and_exclude_network_persistence` | Pass |
| No AST calls to file-write, network, logging, or process APIs; no AI/telemetry/health-advice terms; no percentage strings; diagnosis language only in negations | `StaticPackageSafetyTests.test_package_has_no_file_write_network_logging_or_process_calls`, `test_package_has_no_ai_telemetry_or_health_advice_literals` | Pass |
| No uploaded PDF or `.cloud-attachments`, no diagnostic-manual content in package, and only negated/non-endorsement mentions in docs | `StaticPackageSafetyTests.test_no_uploaded_pdf_dsm_content_or_apa_endorsement_is_shipped` | Pass (no DSM-5-TR content, diagnostic criteria, APA endorsement, or uploaded PDF is shipped or used for scoring) |
| Real Tk flow writes no Python files, opens no network socket, launches no browser/process, and emits no logging or printed output when guards are active | `RealDesktopPrivacyTests.test_runtime_flow_makes_no_python_file_write_network_or_logging_calls` | Pass |
| Child process launched with fresh temp HOME, cache, config, data, state, tmp, and cwd leaves no new files and prints nothing | `RealDesktopPrivacyTests.test_child_process_leaves_no_files_in_fresh_home_or_cwd` | Pass |
| Copy needs an exact preview and a second explicit confirmation; opening the result/preview leaves the clipboard untouched; cancel leaves the clipboard untouched | `RealDesktopPrivacyTests.test_copy_preview_requires_explicit_confirmation_and_copies_only_preview`, `test_copy_action_is_unavailable_without_a_complete_result` | Pass |
| Answers clear on Retake, Reset, Back, new-screen start, and close from result | `RealDesktopPrivacyTests.test_answers_clear_on_retake_reset_back_and_new_screen_start`, `test_close_from_result_clears_result_and_preview` | Pass |
| Answers clear on close from a partly answered questionnaire | `RealDesktopPrivacyTests.test_close_from_questionnaire_clears_answers_everywhere` | Pass (after fix; see resolved finding) |
| Urgent help is present on home, each questionnaire, both result states for both screens, and with calculation/source/copy panels open | `RealDesktopPrivacyTests.test_urgent_help_is_visible_on_every_screen_and_both_result_states` | Pass |
| U.S. 988/911 wording, local-service guidance, no phone/URL launch controls in urgent help or source/calculation panels | `RealDesktopPrivacyTests.test_urgent_help_and_source_panels_have_no_launch_or_phone_hooks` | Pass |
| Both instruments and both result states show an exact threshold sentence first, use no diagnosis/severity/percentage/ranking language, and expose keyboard-focusable required actions | `RealDesktopPrivacyTests.test_both_result_states_are_text_first_threshold_only_and_keyboard_ready` | Pass |

## Findings

### Pass: data handling and network isolation

- The package imports only `__future__`, `collections`, `dataclasses`,
  `tkinter`, `types`, and `typing` at top level, plus its own modules. It does
  not import networking, persistence, logging, browser, or process modules.
- Answers live in `screening.Session` and Tk variables. There is no account,
  telemetry, model, database, file save, recent-answer list, or settings store.
- The runtime guard test fails on any write-mode `open`/`os.open`, filesystem
  mutation, Python socket, URL open, browser/process launch, logging call, or
  `print` during a full two-screen flow, including an explicit copy.
- A child process with fresh temporary HOME/XDG/cwd directories created no
  files and produced no stdout or stderr. No answer or result text reached disk.
- Clipboard writes happen only in `App.copy_result` after `Copy result` opens
  the preview and the user then presses `Copy to clipboard`. The copied string
  equals the preview and the on-screen result sentence exactly.
- Reset, Back, Retake, new-screen start, and close from the result view clear
  the session, displayed result, preview, and status. No submit or copy occurs
  with an incomplete screen. Close from a partly answered questionnaire now
  also drops the Tk answer variables, option groups, calculation lines, and
  panel references.

### Resolved finding: close from questionnaire left UI answer variables alive

At the first review, `App.close()` called `self.session.reset()` and cleared
the result/copy strings, but did not drop `self.question_vars` or
`self.option_buttons`. When the window closed from a partly answered
questionnaire, the `tk.IntVar` objects in `question_vars` still returned the
selected values (for example `3` and `2`) after `close()` returned. The scoring
session was empty, but the UI layer still held the answers in memory until the
`App` object was collected. That fell short of the requirement to clear answers
on exit.

The lead fixed `App.close()` in `mental_health_check/ui.py` to clear
`question_vars`, `option_buttons`, `source_lines`, and `calculation_lines`, and
to drop the result, calculation, source, and copy panel references before
destroying the root. The strict test
`test_close_from_questionnaire_clears_answers_everywhere` now passes, along
with the other 13 privacy and safety tests.

### Pass: urgent help and limits

- A persistent panel is built once in the shell and grid-packed outside the
  changing page. It stayed present and unchanged through home, both
  questionnaires, both result states, inline panels, Retake, and Reset.
- The panel states that neither questionnaire assesses immediate safety and
  says not to wait for a score. It labels the numbers as U.S. numbers, gives
  call/text 988 for crisis support and 911 for immediate physical danger, and
  directs people outside the United States to local emergency or crisis
  services.
- The panel contains only labels and frames. It has no button, dial link, URL,
  or automatic action. Source panel URLs are plain text labels; the app does
  not open a browser.
- Result text uses explicit threshold words for both states, not color alone.
  The result sentence comes before the action row and action buttons are
  focusable with visible focus styling.

### Pass: content limits

- Package source has no DSM/APA content, no diagnostic criteria, and no
  uploaded PDF is present anywhere in the project. No diagnostic-manual file is
  attached to or copied by the app. Documentation mentions it only as
  background context that is not shipped, not copied, and not endorsed as
  scoring or by the American Psychiatric Association.
- No medication, prescribing, dosage, severity, percentage, or AI/telemetry
  terms appear in package literals. Diagnosis terms in the package appear only
  in negations or disclaimers.

## Residual risks and limitations

- **Clipboard is OS-managed.** After an explicit copy, the result stays on the
  system clipboard and may remain after the app closes. The app does not clear
  or monitor the clipboard. This is user-initiated sharing, not automatic
  saving.
- **In-memory data can be observed locally.** Someone with access to the same
  user account, debugging tools, process memory, or screen capture could see
  answers while the app is open. Nothing is stored at rest, so at-rest
  encryption does not apply.
- **Tk and OS behavior are outside this review.** The tests confirm the app's
  Python code creates no files, sockets, logs, or process launches under the
  tested Linux display. They do not audit Tk, X11/Wayland, fontconfig, clipboard
  managers, or OS-level crash dumps/core dumps.
- **No custom crash reporter or logging exists.** Standard Python uncaught
  exceptions do not include local variable values in normal tracebacks, but the
  app adds no exception hook, redaction, or crash-report filter. OS-level core
  dumps, if enabled by the host, are outside app control.
- **No clean-install or launcher verification.** This review ran on the current
  Linux host with Python 3.14.4 and Tk 8.6. It did not test `run.sh`, a clean
  machine, another desktop environment, X11 versus Wayland specifics, or
  Android.
- **No clinical or legal review.** The threshold text and urgent-help flow are
  implemented as specified, but their clinical adequacy, local crisis numbers
  outside the U.S., regulatory status, and privacy-law compliance still need
  qualified human review before any public release.

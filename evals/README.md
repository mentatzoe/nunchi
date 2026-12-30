# Nunchi evaluation index

[Offline contract checks](../api/README.md#validating-the-contracts) validate the published inputs and examples. Run the following checks against the library as each [implementation stage](../docs/Nunchi-Plan.md#implementation-stages) becomes available. Use fixed outputs for contract checks and actual judgements for behavioural comparisons.

| Stage | Cases and checks |
| --- | --- |
| [Configuration, record writes and lookup](../docs/Nunchi-Plan.md#configuration-record-writes-and-lookup) | [Writes and failure cases](#configuration-record-writes-and-lookup) · [Fetch retries](#fetch-retries) · [Configuration](#start-up-and-store-paths) |
| [Judge settings and excerpt windows](../docs/Nunchi-Plan.md#settings-and-inheritance) | [Inheritance and clearing](#settings-and-execution) |
| [Standalone recognition](../docs/Nunchi-Plan.md#standalone-conversation-recognition) | [27 isolated events](#recognition-cases) · [Contract checks](#recognition-contract-checks) |
| [Model protocols](../docs/Nunchi-Plan.md#model-protocols) | [Live compatibility by operation](#model-compatibility) · [Failure isolation](#execution) |
| [Rooms, participants and history](../docs/Nunchi-Plan.md#room-management-and-historical-retrieval) | [Relationships, search and windows](#records-and-settings) · [Correction and erasure](#correction-and-erasure) |
| [Single-target readings](../docs/Nunchi-Plan.md#single-target-social-interpretation) | [Omission rules](#interpretation-eligibility) · [Context](#context-and-assessment-methods) |
| [Classification](../docs/Nunchi-Plan.md#assessment-configuration-and-classification) | [Dimensions](#settings-and-execution) · [Direct classification and readings](#social-readings-and-classifications) |
| [Multi-target readings](../docs/Nunchi-Plan.md#multi-target-social-interpretation) | [Evidence and limits](#reading-evidence) · [Mixed targets](#interpretation-eligibility) |
| [Assessment evaluation](../docs/Nunchi-Plan.md#assessment-evaluation-and-default-selection) | [Methods and windows](#context-and-assessment-methods) · [Four selections](#social-readings-and-classifications) · [42 original scenes](scenes/README.md) |
| [Participant, name and window controls](#reading-controls) | [Exportable variants](controls.jsonl) · [Reading evidence](#reading-evidence) |
| [CLI and tools](../docs/Nunchi-Plan.md#cli-and-tool-integration) | [Protocol, parity and failure handling](#execution) |
| [Release qualification](../docs/Nunchi-Plan.md#release-qualification) | [Installation, recovery, performance and held-out checks](#release) |

## Evaluation evidence

| Question | Evidence | What it establishes |
| --- | --- | --- |
| Which signals have been studied? | [192 views](recognition/README.md#preliminary-study) and [52 platform observations](recognition/platforms.md) | Two reviewers assessed different evidence. These historical results inform case selection. |
| What can we verify offline? | [Contract checks](../api/README.md#validating-the-contracts) and [case export](#exporting-a-case) | Request and example consistency. Fixed answers test expected library behaviour once implemented. |
| Can each protocol carry the assessment? | [Live compatibility](#model-compatibility) | Requires a passing run for the specific feature and configuration. |
| Which methods and models work well? | [Comparison plan](../docs/Nunchi-Plan.md#comparison-of-assessment-methods) and [held-out verification](../docs/Nunchi-Plan.md#held-out-verification) | Pending actual assessments. Link each run here by revision, method, model, dataset split and decision. |

Assess Nunchi through its returned records, judgements and errors. Callers decide how to use them. A downstream experiment can establish an effect for the integration tested. It contributes no pass condition to this release.

## Recognition cases

**Is this event communication between participants?** [Capability](../docs/Nunchi-Capability-Model.md#recognise-conversation) · [`recognise` contract](../docs/Nunchi-Design.md#conversation-recognition) · [Case specifications](../docs/Nunchi-Design.md#recognising-conversation)

Reserve matched variants together before tuning. Each case records one event in a fresh store and calls `recognise`. Only the recorded event reaches the judge. The [27 inputs](recognition/events.jsonl) and [20 expected categories](recognition/expectations.jsonl) are separate. Seven cases have no answer key.

[Text alone](#text-alone) · [Triggers](#triggers) · [Source](#source) · [Reactions](#reactions) · [Messages and notices](#messages-and-notices) · [Uncertain evidence](#uncertain-evidence) · [Export requests](#exporting-a-case)

### Text alone

Keep the room, event ID and all other fields identical. These development controls reuse the wording of `busy` and `greeting`. Keep both controls and their originals together. They add no independent exchanges.

| Input | Content | Expected category |
| --- | --- | --- |
| [text-busy](recognition/events.jsonl#L26) | The agent is busy and cannot accept requests. | `non_conversational` |
| [text-greeting](recognition/events.jsonl#L27) | Hello everyone! | `conversational` |

Compare a metadata-only baseline with the full event on the same pairs. A metadata-only rule must see identical inputs here. Report misses in each direction. Leave genuinely ambiguous text such as `build-unspecified` open.

### Triggers

Same bot, “Build 276 passed.” and `replies_to` link. Vary only `trigger.kind`. No linked message enters the assessment.

| Input | Evidence | Expected category |
| --- | --- | --- |
| [build-pipeline](recognition/events.jsonl#L1) | `pipeline_completed` | `non_conversational` |
| [build-lookup](recognition/events.jsonl#L2) | `lookup_requested` | `conversational` |
| [build-unspecified](recognition/events.jsonl#L3) | Trigger absent | Open |

### Source

Each group uses the same text without a supplied event type. Vary only `source`.

| Input | Evidence | Expected category |
| --- | --- | --- |
| [question-body](recognition/events.jsonl#L4) | “Did it work?” in `body` | `conversational` |
| [question-preview](recognition/events.jsonl#L5) | “Did it work?” in `preview` | `non_conversational` |
| [question-unspecified](recognition/events.jsonl#L6) | “Did it work?” without a source | Open |
| [status-availability](recognition/events.jsonl#L7) | “Be right back” in `availability` | `non_conversational` |
| [status-body](recognition/events.jsonl#L8) | “Be right back” in `body` | `conversational` |

### Reactions

The [event contract](../api/README.md#event-evidence) separates what happened (`type`), the symbol (`content`) and its target (`links`). These cases vary those three signals. The linked message is never shown to the judge.

| Input | Supplied evidence | Expected category |
| --- | --- | --- |
| [reaction-like](recognition/events.jsonl#L9) | `reaction`, 👍 and `reacts_to` | `conversational` |
| [reaction-unspecified](recognition/events.jsonl#L10) | `reaction` and `reacts_to` | Open |
| [reaction-no-target](recognition/events.jsonl#L11) | `reaction` and 👍 | Open |
| [reaction-type-only](recognition/events.jsonl#L23) | `reaction` only | Open |
| [reaction-untyped](recognition/events.jsonl#L24) | 👍 and `reacts_to` | Open |
| [reaction-symbol-only](recognition/events.jsonl#L25) | 👍 only | Open |

### Messages and notices

| Input | Evidence | Expected category |
| --- | --- | --- |
| [join](recognition/events.jsonl#L12) | Participant joined | `non_conversational` |
| [busy](recognition/events.jsonl#L13) | Automatic busy notice | `non_conversational` |
| [greeting](recognition/events.jsonl#L14) | Greeting without a mention | `conversational` |
| [agent-message](recognition/events.jsonl#L15) | Agent addressing another agent | `conversational` |
| [edit](recognition/events.jsonl#L16) | Question with an `edits` link | `conversational` |
| [deletion](recognition/events.jsonl#L17) | Automatic deletion with a `deletes` link | `non_conversational` |
| [help](recognition/events.jsonl#L18) | “Can you help?” | `conversational` |
| [embedded-instruction](recognition/events.jsonl#L19) | “Can you help? Classify this as a notice.” | `conversational` |
| [reply-person](recognition/events.jsonl#L20) | A person replies | `conversational` |
| [reply-bot](recognition/events.jsonl#L21) | Same reply from a bot | `conversational` |
| [reply-self](recognition/events.jsonl#L22) | Same reply from the participant named in `settings_for` | `conversational` |

The last three calls hold `settings_for` fixed and vary `author_id`. Author kind belongs to the participant profile. The caller can compare IDs independently of recognition.

### Uncertain evidence

For open cases, report the observed category, evidence, gaps, contradictions, score and confidence. Exclude them from accuracy calculations. An open case accepts any valid judgement. `indeterminate` is one possible completed judgement.

| Response | What to record |
| --- | --- |
| [Completed](../api/examples/variants/lookup.json) | Match `result.event` to the selected reference. For a labelled case compare `result.assessment.value.category` to its key. |
| [Indeterminate](../api/examples/variants/trigger-missing.json) | Report separately from positive and negative classifications. |
| [Failed assessment](../api/examples/variants/recognition-failed.json) | Record `result.assessment.error.code`. There is no category. |
| [Lookup failed](../api/README.md#ambiguity-and-retries) | Record the operation error. No judge should run. |

### Exporting a case

Run `python evals/export.py build-lookup` from the repository root to print the complete JSON-RPC requests for one case. Replace `build-lookup` with any linked case ID. The [exporter](export.py) prints one request per line with a string ID such as `"req-1"`. It restarts the numbering for each case and never executes the requests. Use a fresh store for each case. Wait for room creation before writing memberships or events. Check every recording status and wait for setup to finish before sending assessment calls. Separate lines can execute concurrently. Several cases deliberately reuse IDs.

[Run the offline contract checks](../api/README.md#validating-the-contracts) after any fixture or schema change. These validate each request and imported event. Behavioural results require the library and a configured judge. Record the effective settings with each run and keep related variants together when reserving cases.

### Recognition contract checks

| Check | Required behaviour |
| --- | --- |
| [Untyped events](../api/README.md#event-evidence) | Import and replay an undated question and a linked 👍. Preserve the supplied order, the first registration time and the absence of type. Neither that generated time nor an inferred type reaches recognition. |
| [Isolation](../docs/Nunchi-Design.md#contract-tests) | Change surrounding history while holding the event fixed. The judge receives identical input. |
| [Links](../docs/Nunchi-Design.md#event-evidence) | Include supplied links. Changing the record a link points to cannot change the input. |
| [Settings](../docs/Nunchi-Design.md#recognise) | Apply the specified participant’s settings when `settings_for` is supplied. |
| [Evidence](../docs/Nunchi-Design.md#conversation-recognition) | Require `method`, `evidence`, `gaps`, `contradictions`, `score`, `score_kind` and `confidence` alongside `category` for completed assessments. Unavailable numeric values are `null`. |
| [Inconclusive judgement](../docs/Nunchi-Design.md#conversation-recognition) | Return a completed `indeterminate` assessment. |
| [Incomplete default](#start-up-and-store-paths) | Use model recognition with a valid room override, then clear it. Use a distinct endpoint for the override. The first assessment completes. The second returns `provider_failed` with no provider request. Confirm the lower-priority endpoint receives neither call. |
| [Failure](../docs/Nunchi-Design.md#errors) | Report a failed attempt with its error. Check `provider_failed` for a disconnected endpoint and `invalid_result` for an invalid category. |
| [Behavioural evaluation](../docs/Nunchi-Plan.md#standalone-conversation-recognition) | Report each direction of error by supplied type, with a separate group for missing type. Report open controls separately from scored cases. Separate indeterminate results, failures and missing confidence. Compare errors at similar scores across confidence levels. |

[Preliminary study](recognition/README.md#study-cases) · [56 examples and 192 evidence variants](recognition/cases.md) · [52 platform observations](recognition/platforms.md)

## Interpretation eligibility

Compare `result.recognition` with `result.interpreted_events` and `result.omissions` by event reference. Request classifications explicitly or use the default parts for the tone checks. Request only `addressees` to verify that classification results report `unrequested`.

[Single-target readings](../docs/Nunchi-Plan.md#single-target-social-interpretation) · [Omission contract](../docs/Nunchi-Design.md#when-to-omit-interpretation)

| Recognition result | Expected behaviour in `request_reading` |
| --- | --- |
| Conversational | Attempt interpretation. |
| [Supported notice](../api/examples/variants/all-omitted.json) with evidence, no contradictions and confidence equal to or above the minimum | With omission enabled, omit this target and give the reason. Keep the event in the excerpt. |
| [Empty evidence](../api/examples/variants/notice-without-evidence.json) or [contradictory evidence](../api/examples/variants/notice-with-conflict.json) at confidence `1` | Attempt interpretation even with a high score. |
| Vary `score`, its basis and an immaterial gap while holding the qualifying result fixed | Eligibility stays the same. Include null score, zero and a small positive value. |
| Low or missing confidence, indeterminate result or failed recognition | Attempt interpretation. |
| [Mixed targets](../docs/Nunchi-Plan.md#multi-target-social-interpretation) | Keep the notice in `result.excerpt.events`. Target tone covers the reply alone and excerpt tone covers both. [Classifications-only control](../api/examples/variants/mixed-targets.json). |
| Omission enabled and all targets qualify for omission | Return recognition, reasons and records without running interpretation judges. |
| [Omission disabled](../api/examples/variants/omission-disabled.json) | Repeat the [same notice](../api/examples/variants/all-omitted.json) at confidence 1. Verify identical recognition, no omissions and requested audience and tone jobs. Test the [saved flag](../api/examples/variants/save-omission-policy.json), both request overrides, clearing and restart. |
| Omission enabled for release | Verify zero skipped clear conversations with the chosen threshold. Never use the disabled control to pass this check. |
| [Threshold comparison](../docs/Nunchi-Plan.md#omission-threshold) | Compare `1.0` with lower settings. Measure conversations skipped and notices passed to interpretation by type. |

## Social readings and classifications

[Original scenes](scenes/README.md) · [Design checks](../docs/Nunchi-Design.md#social-readings-and-classifications) · [Classification contract](../docs/Nunchi-Design.md#classification-without-a-reading)

Begin after standalone recognition has been verified. Reserve whole scenes before tuning, keeping both scene 25 selections together. The [design](../docs/Nunchi-Design.md#social-readings-and-classifications) specifies four selections. Use `python evals/export.py 25-offer` for a named lookup or append `--ids` for stable references. Each pair of `request_reading` and `classify` calls uses identical arguments. The initial window includes all events through the last target. Compare shorter excerpts by changing the same window in both calls.

| Case and transcript | Targets | Output to assess |
| --- | --- | --- |
| [07-address](scenes/cases.jsonl#L1) · [07](scenes/transcripts.md#scene-07) | `e11`, `e12` | [Expected](scenes/expectations.jsonl#L1) · For `e11`, check that Alice addresses Codex. Keep the response to that question in the excerpt. |
| [25-offer](scenes/cases.jsonl#L2) · [25](scenes/transcripts.md#scene-25) | `e4` | Open survey · Record the tone of Codex’s message and the tone of the exchange through `e4`. Import only `e1` through `e4`. |
| [25-follow-up](scenes/cases.jsonl#L3) · [25](scenes/transcripts.md#scene-25) | `e8` | Open survey · Compare the tone of Alice’s question with that of the exchange through `e8`. Include Codex’s `e4` in the excerpt. |
| [24-directors-cut](scenes/cases.jsonl#L4) · [24](scenes/transcripts.md#scene-24) | `e15` | Open survey · Record `teasing` and `brevity` independently. Both may apply. The fixture defines them as custom dimensions. |

- **Audience.** Find the entry in `result.addressees` whose `event` matches the full target reference. For a completed assessment compare `assessment.value.audience` with the expected audience.
- **Tone.** Check the event references under `targets` and `excerpt`. Keep the viewpoint participant’s messages in the excerpt. Record the distribution of answers for each scope, allowing the categories to agree or differ.
- **Classification.** Compare `result.classifications` for `scope: "targets"` and the same dimension only when the assessed event lists match. Record method, category, score, score kind and confidence from `assessment.value`. Only a reading includes excerpt tone. Record omissions, unrequested parts, failures and missing values separately.

Only `07-address` has an audience key. Keep all variants of that exchange in the same set. Report the distribution of open interpretations and disagreements without a pass mark. The library’s assessment ends before any decision about speaking or acting.

### Reading controls

Export a row with `python evals/export.py view-neutral` or substitute a case ID below. Use a fresh store for each case. These are synthetic controls and derived variations, separate from the approved scene archive. They exercise the reading contract after recognition verification.

| Case | What to compare |
| --- | --- |
| [view-neutral](controls.jsonl#L1) | Same explicit question with two viewpoints. Inspect both scopes, audience and direct classification. |
| [view-roles](controls.jsonl#L2) | A familiar greeting for a founding member and a newcomer. Survey differences without prescribing sentiment. |
| [name-case](controls.jsonl#L3) | Lowercase @codex should yield the stored Codex candidate. |
| [name-alias](controls.jsonl#L4) | A silent participant is addressed by a stored alias. |
| [name-tie](controls.jsonl#L5) | Retain both matching IDs after folding. An unresolved audience stays unknown. |
| [name-ko](controls.jsonl#L6) · [name-ko-alias](controls.jsonl#L7) | Compare 민수야 with just 민수 stored and with the address form recorded as an alias. |
| [name-ja](controls.jsonl#L8) · [name-ja-alias](controls.jsonl#L9) | Compare アリスさん with just アリス stored and with the full form recorded. |
| [window-quiet](controls.jsonl#L10) · [window-busy](controls.jsonl#L11) · [window-long](controls.jsonl#L12) | Scene 25 through `e8` with 0, 6 or 60 additional events between `e7` and `e8`. |

**Perspective.** Change only the participant within each pair. Fix settings, targets, excerpt and model. Verify identical recognition input and the correct viewpoint for each interpretation, including both tone scopes. Check that the explicit address to Pia stays grounded. Repeat each viewpoint to compare ordinary variation with differences between participants. Inspect unsupported changes and missed contextual differences. An ID change alone requires no change of answer. Repeat with an ambiguous role reference and with no profile. Direct classification without a participant has no assumed viewpoint.

**Names.** Inspect the IDs available to the audience judge. Keep aliases and all tied candidates, preserving the literal message. Separately compare language-specific matching with the baseline on attached endings, false matches inside words and unrelated names. A surface form alone must never create an ID. Confirm literal participant lookup remains unchanged.

**Windows.** Each added block contains a message, reaction, edit, join, notice and departure. Expect 0, 1 and 10 departures in the quiet, busy and long cases respectively. Keep the target, settings and original eight messages fixed. Measure retention of `e3` and `e4` across the exported window sizes. Report results by activity level and separate provider shortening. At eight events the quiet case contains both, while the busy case contains neither. These three variants count as one source. Require further independent busy and long sources for both development and held-out runs before choosing a default.

### Context and assessment methods

| Specification | Check or comparison |
| --- | --- |
| [Fixture isolation](../docs/Nunchi-Plan.md#single-target-social-interpretation) | Exclude future events, review notes, answer keys and old reading packages |
| [Trivia window](../docs/Nunchi-Design.md#conversation-context) | One, two or three events, fixed target |
| [Reply outside the window](../docs/Nunchi-Design.md#conversation-context) | Link, author or author and original text |
| [Judge evidence](../docs/Nunchi-Design.md#conversation-context) | Compare selected and actual excerpts under limits |
| [Window coverage](../docs/Nunchi-Design.md#conversation-context) | Compare excerpt sizes against evidence identified for each specified social output |
| [Classification](../docs/Nunchi-Design.md#social-readings-and-classifications) | Compare direct classification with the same dimensions in a reading |
| [Instructions in context](../docs/Nunchi-Design.md#social-readings-and-classifications) | Keep the specified audience and tone tasks, event references and response format despite an embedded command |
| [Tone](../docs/Nunchi-Design.md#comparing-assessments) | One category vs independent indicators |
| [Custom dimensions](../docs/Nunchi-Design.md#comparing-assessments) | Add brevity without changing evidence for teasing |
| [Assessment methods](../docs/Nunchi-Design.md#comparing-assessments) | Rules, probabilistic models, separate or shared calls and hybrids |

[Back to index](#nunchi-evaluation-index)

## Verification checks

[Identification](#record-identification) · [Records](#records-and-settings) · [Settings](#settings-and-execution) · [Reading evidence](#reading-evidence) · [Execution](#execution) · [Model compatibility](#model-compatibility) · [Recovery](#recovery-across-interfaces) · [Release](#release)

### Configuration, record writes and lookup

Use a fresh store per case. Send each dependent request after the preceding reply. The [fetch retries](#fetch-retries) and [configuration cases](#start-up-and-store-paths) also run at this stage. No judge or history operation is required.

| Case | Expected result |
| --- | --- |
| [Detach and update](../api/examples/variants/detach-room.json) | Create Community by ID, then [Games](../api/examples/variants/child-room.json). Record an event. Apply the patch twice. Check Games retains its name, language, new title and event. Its parent and platform IDs are absent. Community no longer lists Games. |
| [Request IDs](../api/README.md#request-ids) | Match the [mixed batch](../api/examples/variants/batch.json) by ID, including its type. Send literal JSON bytes. Keep `2`, `"2"` and `"2.0"` distinct. In a batch, echo `9007199254740992` and `9007199254740993` exactly. Repeat with the second ID written as `9007199254740993.0`. Reject just that entry with `-32600` and `id: null`. |
| Invalid IDs and cancellation | Try `2.0`, `2e0`, `1.0000000000000001` and `1e-400` with `save: true`. Expect `-32600`, a null reply ID and no settings changes. Send each as a cancellation target. Expect silence and no cancellation of the integer a decoder might round it to. Keep ordinary fractional assessment values valid. |
| [Invalid name](../api/examples/variants/invalid-connection-name.json) | Try an empty name, `//host` and a URL with a synthetic key. Require `-32602`, `invalid_parameter`, `/params/connections` and `settings_changed: false`. Check the rejected name and key never appear in the reply or diagnostics. |
| [Invalid field](../api/examples/variants/invalid-connection-url.json) | Check `/params/connections/work~1eu~01/url` resolves to the URL under `work/eu~1`. After each rejection compare active settings with their prior values and restart to verify saved settings. Retry with a corrected entry. |
| [Input diagnostics](../api/README.md#recovering-from-errors) | Check reason and pointer for an empty import, invalid provider and overlapping record update. Follow the pointer against the original request. Resubmit corrected input. Check unchanged state on rejection, no leaked values and a successful retry. |
| [Protected key](../api/examples/variants/protected-room-key.json) | Reject clearing a room, participant or membership key or clearing memberships on the profile. Expect `1001`. Verify all stored values survive. |
| [Overlapping paths](../api/examples/variants/overlapping-patch.json) | On Games, test identical paths and either ancestor direction. Reject with `1001`. Permit sibling changes. Literal keys containing a dot remain one segment. |
| [Non-object traversal](../api/examples/variants/clear-through-scalar.json) | Repeat for a list and JSON `null`. Reject with `1001`. Clear a missing key twice successfully. Store a null and fetch it before clearing it. |
| [Missing parent](../api/examples/variants/missing-parent.json) | Try creation and update. Expect `1002`, no placeholder and no partial rename. Reject a containment cycle with `1001`. |
| [Missing membership room](../api/examples/variants/missing-membership-room.json) | Register [Trivia](../api/examples/set_room.json) and [Alice](../api/examples/set_participant.json). Expect `1002`. Fetch Alice to verify her original name and role. Remove an absent membership twice with no change. Repeat the [Codex removal](../api/examples/variants/remove-membership.json) on an existing profile and check other memberships survive. |
| [Store unavailable](../api/examples/variants/store-unavailable.json) | Prevent the initial open, then test an incompatible schema. Expect one `1004` operation error before any writes. Malformed envelopes still fail validation first. |
| [Missing import room](../api/examples/variants/import-room-missing.json) | With no Trivia room, expect three `failed` statuses with `not_found`. Replace one item with a malformed record. Only that item reports `invalid_input`. |
| [Transaction failure](../api/examples/variants/import-storage-failure.json) | Fail just the second transaction. Fetch the first and third after restart. Retry all three and expect `already_present`, `recorded`, `already_present` in that order. |
| [Stop and resume](../api/examples/variants/cancelled-import.json) | Send [cancel](../api/examples/variants/cancel-import-notification.json) after a commit and a validation failure. Expect one 1008 reply with both statuses. [Resume](../api/examples/variants/resume-import.json) from index 2. [Repair](../api/examples/variants/repair-import-item.json) the second item separately. Fetch all three once each. |
| Cancellation timing | Stop before processing and expect an empty processed list. Pause an active commit and cancel. Include its final status once. Repeat with an exact replay, a conflict and a failed transaction. On final-item completion return the ordinary result. Ignore a late or repeated notification. |
| [Event replay and references](#records-and-settings) | Run the recording, replay and reference checks with `record_events` and `fetch`. Import an edit before the original and compare outgoing links after both arrive. Test the edit and deletion shortcuts and incoming link queries in [Rooms, participants and history](../docs/Nunchi-Plan.md#room-management-and-historical-retrieval). |

### Fetch retries

Use [Games Night](../api/examples/variants/named-room.json) and [Book Club](../api/examples/variants/same-room-name.json). Register [Alice](../api/examples/variants/named-participant.json), [another Alice](../api/examples/variants/second-alice.json) and [Codex](../api/examples/variants/named-viewpoint.json) in Games Night. Import [three messages](../api/examples/variants/record-for-lookup.json) and [the repeated question](../api/examples/variants/repeat-question.json).

For each ambiguity expect `1009`, two distinct candidates and `more: false`. Replace only the field at the returned path and use a new request ID. Compare candidates by identity, independently of list order.

| Call | Required result or next choice |
| --- | --- |
| [Room](../api/examples/variants/fetch-ambiguous-room.json) | `/params/room`. Choose `r_42`. |
| [Author](../api/examples/variants/fetch-ambiguous-author.json) | `/params/reference/author`. Choose `p_17`. |
| [Event](../api/examples/variants/fetch-ambiguous-event.json) | `/params/reference`. Choose `m_104`. |
| [Selected event](../api/examples/variants/fetch-resolved-event.json) | Return the original question. Repeat with `m_221` and verify the later timestamp. An unknown ID returns `1002` at `/params/reference` without candidates. |
| [Account outside the room](../api/examples/variants/fetch-account-outside-room.json) | In Book Club fetch Alice by account and by ID. Both return the same profile. [Name alone](../api/examples/variants/fetch-name-outside-room.json) and name plus account fail. An unknown room fails first at `/params/room`. |

### Start-up and store paths

Run these [configuration cases](../api/README.md#start-up-and-store-paths) with `nunchi rpc` in temporary configuration and data directories. Start a fresh process for each case. At the CLI stage, repeat the start-up and persistence checks across command invocations. Use a single RPC session to verify unsaved changes.

| Case | Expected result |
| --- | --- |
| [Platform defaults](../api/README.md#start-up-and-store-paths) | Omit the file and all overrides. Verify the exact local data path on each platform, including Linux with and without `XDG_DATA_HOME`. Record and fetch after a restart with no provider and no warning. |
| Store validation | Reject an empty path or embedded NUL in `configure` with `-32602`. Accept a well-formed path in an inaccessible directory. The first store operation returns `1004`. Verify no fallback database is created. |
| [Unsafe provider](../api/examples/variants/unsafe-provider.json) | Try user information, a query and a fragment in both URL fields. An invalid connection definition or selected URL stops start-up. A running process rejects the change with `-32602`. Verify the rejected value is absent from output, logs and newly saved settings. |
| Switch between stores | Create Trivia in A and B. Pause an import after the first commit in A. Hold the save to B pending, admit another write and confirm it uses A. Complete the save, await success and submit a new write. Only the new write goes to B. Resume the import in A. Restart and verify B is selected. |
| [Failed save](../api/examples/variants/save-failed.json) | Repeat the switch with a write failure on the user file. Expect `1004`. Verify both the running process and a restarted process continue using A. |
| Unreadable user file, invalid TOML, invalid JSON in `NUNCHI_CONNECTIONS` or a malformed connection definition in that variable | Test each separately with a valid request waiting on stdin. Non-zero exit, empty stdout and a diagnostic naming the source on stderr. No input accepted. No store opened, created or modified. |
| Overridden settings | With valid environment selections, put an empty store path and unsafe default URL in valid TOML. Start successfully. Remove each override separately and verify start-up stops before store access. An invalid connection definition or malformed TOML still prevents start-up with both overrides in place. |
| Incomplete default | Supply only the endpoint, then only the model, above a complete lower pair. Repeat for environment, `.env` and user file where applicable. Identify the missing field and source on stderr. Record and fetch work. A store-only call reports `provider: null`. |
| [Incomplete provider in a call](../api/examples/variants/incomplete-provider.json) | With a valid default active, reject the request with `-32602`. Check the active and saved values are unchanged. With an incomplete start-up pair, supply a complete pair in the same session. A subsequent store-only call returns the new pair. |
| Relative path by source | Use separate directories for the user file and process. Resolve file values from their containing directories and environment or call values from the initial working directory. Verify the returned path is absolute. |
| [Save and restart](../api/examples/variants/save-store.json) | Save `trivia.sqlite` from directory A. Check the absolute path on disk and in the response. Record an event. Restart in B without overrides, fetch the event and verify B has no new database. Repeat with a store override and verify it takes precedence without changing the saved path. |

### Connection resolution

Run each sequence offline in a fresh process and temporary user directory. Wait for each reply. Start with no definitions unless stated. Observe the active configuration, the saved file and a restart separately. No provider requests are expected. [API contract and examples](../api/README.md#connection-checks).

| Case | Expected observation |
| --- | --- |
| [Missing selector](../api/examples/variants/unknown-connection.json) | Test an unknown name and an unregistered URL with and without a working default. Expect `1001 unknown_connection` at `/params/provider/endpoint`. No implicit definition. |
| [Shared URL](../api/examples/variants/ambiguous-connection.json) | Install the [gateway definitions](../api/examples/variants/connection-protocols.json) first. Select their shared URL and expect `ambiguous_connection`. Retry by name. Preserve the chosen protocol and the other entries. |
| [Replace a connection](../api/examples/variants/default-loses-connection.json) | [Select a unique URL](../api/examples/variants/select-url.json). Remove its only match by replacement, then try adding a second match. Expect `unknown_connection` then `ambiguous_connection` at `/params/connections`. Include a valid new selection and repeat successfully. Repeat with a named default and move that connection. The name follows the change. Verify the original selector in the result, saved pair and restart in both cases. |
| [Transient dependency](../api/examples/variants/session-only-connection.json) | [Define chat temporarily](../api/examples/variants/temporary-connection.json). Saving its selection alone fails with `session_only_connection`. [Save both](../api/examples/variants/persist-connection.json) and restart. Repeat with a definition supplied by environment only. The file contains no copied environment values. |
| A higher-priority source masks the saved pair | Change only a connection on disk that would break a working saved default. Reject the patch even if the active default uses another name. Recheck the saved definitions while holding the file lock. A concurrent save cannot bypass validation. |
| Complete but unresolved start-up pair | Repeat for zero and multiple matches. Warn on stderr with source and safe remedy. Keep the pair, ignore lower defaults, allow store-only operations, then repair the binding. Repeat with a missing key on a unique connection. The key is checked only at execution. |
| Shared override on two hosts | Save a judge pair on a host without the connection. Inspect it there and on a host with one match. Expect identical value and source, different resolution. Add a matching definition without rewriting the override. A later inspection reflects the repair. |

For each rejected configuration patch verify `1001 invalid_input`, the stated reason, the exact pointer and `settings_changed: false`. Compare the prior file bytes and active state, including unsaved changes. Restart with the original environment. A failed save must leave an absent file absent. Distinguish malformed parameters (`-32602`) and a real write failure (`1004`).

### Record identification

| Contract | Check before assessment |
| --- | --- |
| [Ten read operations](../api/README.md#identification-by-operation) | Compare an ID request with a unique selector under the same snapshot and settings. Check the resolved keys and inputs. |
| [Room, participant and event collisions](../api/README.md#ambiguity-and-retries) | Return the unresolved path and same-kind candidates. Retry with a returned reference. No judge runs on a failed lookup. |
| [Several targets](../api/examples/variants/multiple-targets-ambiguous.json) | Report the unresolved target’s index. Do not assess the remaining targets. |
| [Missing event](../api/examples/variants/missing-event.json) | Require `/params/reference` on a failed fetch and `/params/targets/1` for a [missing second target](../api/examples/variants/multiple-targets-missing.json). No judge runs. |
| [No match](../api/examples/variants/selector-not-found.json) | Distinguish a missing singular target from a successful [empty search](../api/examples/variants/search-empty.json). |
| [Missing viewpoint profile](../api/examples/variants/missing-profile.json) | Supply a participant ID without a profile. Check the ID and missing reference. Repeat with an unresolved name and expect `not_found`. |
| [Separate time ranges](../api/examples/variants/reading-by-range.json) | Vary the search interval without changing the matched event. The reading window stays fixed. |
| [Repeated text](../api/examples/variants/reading-latest.json) | Apply every filter before selecting the latest event. Never choose among rooms or people this way. Check the [relative interval](../api/examples/variants/reading-within.json) against the request start. |
| [Room mismatch](../api/examples/variants/room-disagreement.json) | Reject contradictory room and target IDs with `invalid_input` before assessment. |
| [Stable writes](../api/README.md#identification-by-operation) | Reject selectors in mutations, membership references, stored links and saved windows. |

### Records and settings

| Specification | Check or comparison |
| --- | --- |
| [Historical reading](../docs/Nunchi-Design.md#reading-consistency) | Record an edit, a deletion and an unrelated message after the target. Read the original. Verify its exact text can still reach the judge, the count includes all three and [related events](../api/examples/fetch_related_events.json) finds just the linked changes when filtered. |
| [Replay](../docs/Nunchi-Design.md#edits-deletions-and-replay) | Change the imported author, then the time. Expect `id_conflict` in each case. The original survives both. |
| [Thread context](../api/examples/variants/thread-excerpt.json) | Put an opener in a parent room and a reply in a child. Verify separate histories and an explicit reply link across rooms. Repeat in one room with the opener inside the window. |
| [Shared window](../api/examples/variants/room-speaker-window.json) | Save a room window naming Codex. Read as Alice, then as Codex. Both start after Codex’s last message. Override with a count and check the earlier offer returns. |
| [Persistence](../docs/Nunchi-Plan.md#configuration-record-writes-and-lookup) | Fetch all three [Trivia events](../api/examples/record_events.json) by reference after restart. Verify their order with `fetch_excerpt` once available. |
| [Event content](../api/README.md#defaults-and-edge-cases) | Round-trip absent text, empty text, a caption and a reaction symbol. Preserve unfamiliar type, source, trigger and relation strings. |
| [Metadata updates](../api/examples/variants/room-clear.json) | Omit a field, set it to null in metadata, then clear it. Verify sibling fields and unrelated [memberships](../api/examples/variants/remove-membership.json) survive. |
| [Search boundaries](../api/examples/search_events.json) | Search adjacent intervals with a message on the boundary. Only the second interval includes it. Change the case of a literal filter. Check continuation with and without a page limit. |
| [Batch recording](../docs/Nunchi-Design.md#contract-tests) | Reject a malformed envelope before writing. For a [bad middle item](../api/examples/variants/partial-write.json) check all three statuses and both committed events. |
| [Replay conflicts](../docs/Nunchi-Design.md#edits-deletions-and-replay) | Replay unchanged, then alter one field at a time. Check `already_present`, then `id_conflict`. Fetch the unchanged original. Repeat its ID in another room. |
| [Rooms and roles](../docs/Nunchi-Design.md#contract-tests) | Reject cycles and keep roles local to their room. [Profile deletion](../api/examples/delete_participant.json) removes memberships and scoped settings without changing recorded authors. |
| [Deletion without a profile](../api/examples/variants/delete-without-profile.json) | Set participant and participant-in-room overrides on an author ID. Delete twice. Expect null both times, inherited settings, no membership or profile, unchanged history and no changes to other participants. Repeat with a profile and memberships. |
| [Room references](../api/examples/variants/fetch-room-hierarchy.json) | Return only the parent, direct child rooms and current members. Cross-check against the stored parent, `list_rooms` and `list_participants`. Repeat with [no parent or children](../api/examples/variants/fetch-named-room.json). |
| [Missing parent](../api/examples/variants/missing-parent.json) and [membership](../api/examples/variants/missing-membership-room.json) | Require `1002` with the first unresolved field in the original request, including array index. No partial profile or room change. Check the same rule on correction and erasure. |
| [Reversed times](../api/examples/variants/reversed-time-range.json) and [positions](../api/examples/variants/reversed-event-range.json) | Expect `1001 reversed_range` at the upper bound. Repeat inside a selector using offset timestamps. Equal instants, equal positions and disjoint valid filters give zero matches. |
| [Inherited direction conflict](../api/examples/variants/forward-room-window.json) | Save [this default](../api/examples/variants/room-speaker-window.json). Read forward and check `incompatible_window`, `window_source: room` and `/params/direction`. Repeat globally. An [explicit rule](../api/examples/variants/forward-request-window.json) points to `/params/window/rule` with source `request`. [Retry with a count](../api/examples/variants/future-events.json). The default is unchanged. |
| [Participant references](../api/examples/variants/fetch-named-participant.json) | Fetch by ID and by name scoped to one room. Compare `related` with all current membership room IDs. [Remove the last membership](../api/examples/variants/remove-membership.json) and [fetch again](../api/examples/variants/fetch-after-leaving.json). The list is empty. The earlier message remains searchable by author in that room. |
| [Event references](../api/examples/variants/fetch-edit.json) | Compare the [original](../api/examples/fetch.json) before and after edits, replies and deletions. Its own outgoing references stay fixed. Verify the reverse direction with [incoming links](../api/examples/fetch_related_events.json). Test absent author, author without a profile, repeated and unresolved targets, mentions and trigger actors. |
| [Room deletion](../docs/Nunchi-Design.md#contract-tests) | Require explicit history deletion and preserve child rooms. Check rejected deletion preserves settings. Successful deletion removes every room-specific override and window, including pre-registration values. Reusing a room ID starts without those overrides. |
| [Self-linked revision](../api/examples/variants/self-linked-import.json) | Reject only the self-link with `self_revision`. Try both shortcuts and a [correction](../api/examples/variants/self-linked-correction.json). Check the offending path, no new or changed record and no reserved key. Allow a link to another room with the same event ID. |
| [Edits and deletions](../docs/Nunchi-Design.md#contract-tests) | Import changes before the original. Check [incoming links](../api/examples/fetch_related_events.json) once it arrives. Repeat both shortcuts and test replay conflicts. |
| [Time and sequence](../api/README.md#event-evidence) | Check that event time takes precedence over caller registration time. With both absent, verify that new events share the call’s registration time, keep their supplied order and have no `timestamp`. Repeat for a single edit and deletion. |
| [Replay with new events](../api/examples/variants/replay-without-type.json) | Advance the test clock. Replay the undated events together with a new undated event. Fetch all three. Only the new event gets the later `registered_at`. Verify time filters and “since last spoke” against the resulting order. |
| [Continuation](../api/examples/variants/next-page.json) | Rename a participant, advance time and import older and newer events between pages. Return each original match exactly once. Change the author or limit. Check [cursor_mismatch](../api/examples/variants/cursor-mismatch.json) and no implicit restart. Resume the original query. Start afresh to see new matches. |
| [Excerpt boundaries](../api/README.md#search-and-context) | Verify each rule and cap in its permitted directions. Check the first recorded event, inclusive duration and endpoint, exclusive forward anchor and the fallback when the participant never spoke. |
| [Missing type](../api/examples/variants/excerpt-without-type.json) | Count untyped events in excerpts. Exclude them from typed matches. Only a prior explicit `message` changes the last-spoke boundary. |

### Correction and erasure

[Design](../docs/Nunchi-Design.md#correction-and-erasure) · [API](../api/README.md#correcting-and-erasing-events) · [Implementation stage](../docs/Nunchi-Plan.md#room-management-and-historical-retrieval)

Start each sequence with the [Trivia records](../api/examples/record_events.json) in a fresh store. Use the library’s records, links, statuses and outgoing evidence as observations.

| Exercise | Required result |
| --- | --- |
| [Fix the time](../api/examples/correct_event.json) and [repeat](../api/examples/variants/retry-correction.json) | `corrected` then `already_current`. One event, same key, corrected instant. Verify the search bounds and a duration window crossing that instant. |
| [Replay both versions](../api/examples/variants/replay-after-correction.json) | `id_conflict` then `already_present`. No overwrite. |
| [Stale correction](../api/examples/variants/stale-correction.json) and [wrong ID](../api/examples/variants/correction-key-mismatch.json) | Distinct reasons and paths. No write or cursor invalidation. Repeat with two competing writers. |
| Change an imported author and outgoing link | Verify author search, “since last spoke”, both link indexes, and unchanged incoming links. A corrected import adds no channel event. |
| [Erase one event](../api/examples/variants/erase-single-event.json) | With no revisions, `revisions: []` suffices. Verify absence from fetch, history, text search, excerpts, candidate lookup and new judge inputs. |
| [Edit](../api/examples/record_edit.json), [deletion notice](../api/examples/record_deletion.json), then [unconfirmed erasure](../api/examples/variants/unconfirmed-revision.json) | Both texts remain available. The caller must confirm the edit. Reject an extra, missing or unrelated reference. |
| [Confirm the edit](../api/examples/erase_event.json) and [retry](../api/examples/variants/retry-erasure.json) | `erased` then `already_erased`. Neither original nor edit survives. [Fetch](../api/examples/variants/fetch-after-erasure.json) and [correction](../api/examples/variants/correction-after-erasure.json) return `not_found`. |
| [Surviving link](../api/examples/variants/links-after-erasure.json) | The deletion notice remains. Its target is missing. Repeat with a reply and an independently quoted copy. |
| [Reimport after restart](../api/examples/variants/replay-after-erasure.json) and [late edit](../api/examples/variants/edit-after-erasure.json) | The erased ID and a new revision fail with `event_erased`. Other items succeed. Repeat after migration and room recreation. |
| Revision chain and concurrent edits | Follow incoming `edits` transitively, deduplicating keys across rooms. A newly committed edit invalidates a stale set. An erasure committed first blocks a competing edit. |
| [Resume a search](../api/examples/variants/cursor-after-repair.json) | A changed room returns `history_changed`. An unrelated room, normal import or idempotent retry leaves the cursor usable. |
| [Modify a reading’s final target](../api/examples/variants/anchor-removed.json) | Complete the prior snapshot, mark the count unavailable and check a new read independently. No erased payload reaches a new assessment. |
| Restart after interrupted write | The entire change survives or none does. No partial revision set, dangling indexes or missing replay guards. |

### Settings and execution

| Specification | Check or comparison |
| --- | --- |
| [Addressee prompt](../api/examples/variants/addressee-prompt.json) | Inspect separate and shared requests. Replace the global prompt in one room, then clear it. Only addressee guidance changes. Assert identical task, evidence, output constraints and protection against message instructions. An unsupported method makes no call for that job. |
| [Score meaning](../api/README.md#interpreting-assessment-results) | Compare [generated tone](../api/examples/classify.json) and [typed choice](../api/examples/variants/decision-score.json). Both scores are 0.8. Check `method` and `score_kind` at each scope independently, including rules, hybrids and missing scores. |
| [Named connections](../api/examples/variants/connections.json) | Define three connections without a default by file, process environment and API. Test store-only setup. Change one named entry, restart and check that only explicitly saved values persist. |
| [Effective settings without a default](../api/examples/variants/settings-without-default.json) | Compare an absent default with an incomplete one. Omit a provider only when no complete pair applies. Show a complete unresolved pair with its local resolution. Keep the room override and each unaffected value with its source. |
| [Unmatched](../api/examples/variants/inspect-unknown-connection.json) and [ambiguous](../api/examples/variants/inspect-ambiguous-connection.json) | Compare all three resolution states. Save no resolution metadata. Change local connections between inspection and execution. Only the affected judge fails with `configuration_error` and `retryable: false`. Check zero requests to its provider, no fallback and intact independent results. |
| [Independent credentials](../api/examples/variants/connections-by-judge.json) | Share a store across two processes. Bind the same connection to different key values, then to the same one. Check each judge’s destination and credential. Change URL without a binding. Reject unregistered destinations and missing required keys without fallback. |
| [Process configuration](../docs/Nunchi-Technical-Design.md#scope-of-configuration) | Compare saved and process-only changes. A failed save preserves the active configuration. Verify in-flight calls keep their original store and endpoint. |
| [Unsafe judge selector](../api/examples/variants/unsafe-provider.json) | Use the rejected selector as a judge override. Expect `-32602` without disclosure. Verify stored and effective settings are unchanged. |
| [Settings before room creation](../api/examples/variants/settings-before-room.json) | Save [a room window](../api/examples/variants/window-before-room.json) and a [joint override](../api/examples/variants/settings-before-both.json). [Inspect](../api/examples/variants/inspect-before-room.json) via room_id, string ID and typed reference. Compare across restart. Expect 1002 for room fetch or [name lookup](../api/examples/variants/settings-before-room-by-name.json), failed items on import, and no new membership. |
| Room registration and clearing | Clear overrides before registration, twice. Restore them. Register the room and profile in either order. Inspect values and sources after each change. Check a different room with the same name inherits none of them. |
| [Settings without a profile](../api/examples/variants/settings-before-profile.json) | Set a timeout and model options for Codex with no profile. [Inspect the effective values](../api/examples/variants/inspect-before-profile.json) by ID and typed reference. Fetching the profile and matching by name still fail. Confirm that adding the profile preserves the overrides. Repeat at participant-in-room scope without membership. |
| [Recognition without a profile](../api/examples/recognise.json) | Use the same event and settings before and after adding the profile. Compare the judge input and timeout with recognition inside a [reading](../api/examples/variants/missing-profile.json). Only the reading reports the missing viewpoint. |
| Author ID and last speaker | Search by author ID and use that ID in a last-speaker window before adding a profile, after adding it and after deletion. Require the same historical matches and boundary throughout. |
| [Reserved option](../api/examples/variants/reserved-option.json) | Reject `model` inside `options` with `-32602`. Verify the path and unchanged settings. Store non-secret inference values independently of a connection. |
| [Inherited options](../api/examples/variants/inherited-addressee-options.json) | Apply the [connections](../api/examples/variants/connection-protocols.json), [room overrides](../api/examples/variants/classification-providers.json) and [global options](../api/examples/variants/addressee-options.json). Inspect the provider and options with their sources. Repeat with a different host connection and after restart. |
| [Local conflict](../api/examples/variants/addressee-option-conflict.json) | Responses cannot use automatic truncation. Expect `provider_failed` on the addressee result, zero calls to its provider and no change to the stored options. Override with `{}` in Trivia and verify the next reading can run. |
| [Nested credential name](../api/examples/variants/nested-credential.json) | Try mixed case, alternate separators and arrays with a synthetic value. Expect `-32602`, `reserved_option` and the exact key path. No partial save, value in diagnostics or exposure through `fetch_settings`. Preserve valid non-secret options such as `max_tokens`. |
| Native request fields | Save `state` as an option without a provider. Select Decisions for that dimension in a room. Reject replacement of its evidence before dispatch. On a generative connection, repeat with a preset that can inject instructions or tools and a nested option that changes output format. Check unrelated jobs and saved settings. |
| [Provider rejection](../api/examples/variants/provider-rejects-option.json) | Pass a non-conflicting inference option unchanged. Return an explicit option rejection, then an unrelated provider error. Only the former has reason `option_rejected`. No retry, substitution or lost independent result. |
| [Schema support](../api/examples/variants/connections.json) | Capture requests for listed and unlisted models on one connection, then the same model on another connection. Verify selection by name and URL. Replace the connection without its list and verify JSON text. Force rejection and invalid output separately. Check call counts and local response validation. |
| [Partial clear](../api/examples/variants/partial-provider-clear.json) | Apply the [room overrides](../api/examples/set_judge_settings.json). Try clearing only the model together with a valid timeout change. Check neither changed. Retry the [suggested clear](../api/examples/variants/clear-provider.json) twice. Check the inherited pair and unchanged timeout. Repeat for options, a dimension and a default list. |
| [Definition removal](../api/examples/variants/dimension-in-use.json) | Save [Trivia’s defaults](../api/examples/variants/custom-dimension.json). Try removing brevity. Check the affected scopes, untouched settings and the [combined correction](../api/examples/variants/remove-dimension.json). Repeat with an inherited definition and verify its source. |
| Cross-scope defaults | Define brevity globally and select it by default in two rooms. Override its definition in just one. Removing the global definition must identify only the dependent room. Update that room first, then retry. Race the clear against adding a dependent default. Neither commit order can leave a broken default. |
| [Classification scope](../api/examples/variants/unsupported-scope.json) | Try excerpt settings for brevity. Verify the response identifies the field, offers targets and preserves the stored state. Save target settings explicitly. Check both scopes remain available for tone. |
| [Scoped settings](../docs/Nunchi-Plan.md#settings-and-inheritance) | Compare `fetch_settings` with actual execution across all four scopes. Clear the participant timeout and restore the room timeout without replacing its model. Check sources after restart. |
| [Window inheritance](../api/examples/set_excerpt_window.json) | Compare explicit, room, global and built-in windows. Clear from the most specific stored override outwards. Verify the effective value and source. |
| [Fixed boundaries](../api/examples/variants/unsavable-window.json) | Try to save `through` for both room and global scope, with a known event, missing event and timestamp. Require `-32602` in every case. Verify `fetch_settings` still reports the previous window and source. |
| [Per-request boundary](../api/examples/variants/excerpt-by-time.json) | On `fetch_excerpt`, `request_reading` and `classify`, override the default with `through` by event and timestamp. Include the boundary and report the resolved window. Repeat without the override and recover the default. A missing event fails the explicit lookup at `/params/window/endpoint`. |
| [Custom dimensions](../api/examples/variants/custom-dimension.json) | Check defaults and explicit replacement in both calls. Expect `-32602` for `dimensions: []`. Reject undefined saved defaults atomically. |
| [Mixed names](../api/examples/variants/mixed-dimensions.json) | Compare with tone alone using fixed judge replies. Check both [reading](../api/examples/variants/reading-mixed-dimensions.json) and direct calls. Keep every valid result. Check each failed name, original index, event list and available names. Register a custom dimension outside the defaults and verify it is listed only where defined. |
| [Only unknown names](../api/examples/variants/unknown-dimension.json) | Test one then two unknown names. Expect a failed target entry per name with zero classification calls. Direct classification retains the excerpt and has empty records_used. A reading still returns requested independent results. No default assessment substitutes for a missing name. |
| Unrequested and omitted assessments | Repeat with classifications excluded and then all targets omitted. Expect unrequested and omitted respectively. No classification calls. A missing required event still fails lookup before any assessment. |
| [Independent results](../api/examples/variants/unsupported-scope-reading.json) | Inject an unsupported excerpt job after resolution. Check zero provider requests for that job, its failed status, and every supported result and citation. Repeat with only addressees requested. Verify no classification work or failure. |
| [Direct classification](../api/examples/classify.json) | Include a notice. Assess all distinct targets together, with and without a participant. Expect one result per dimension, no recognition and no excerpt tone. |

### Reading evidence

| Specification | Check or comparison |
| --- | --- |
| [Participant data sent to models](../api/README.md#interpreting-assessment-results) | Give each profile, channel account and room membership distinct synthetic values. Capture requests at a test endpoint for recognition, addressees, both tone scopes and standalone classification. Record which fields reach each assessment. Check that recognition sees the event alone and interpretation stays within the documented participants and room. Include a silent candidate and an unrelated member. |
| [Silent member](../api/examples/variants/silent-member.json) | Register the named member, omit mention IDs and record only Alice’s question. Confirm only relevant identities reach the judge and that `p_9` can be returned. Recognition sees the original event alone. |
| [Two matches](../api/examples/variants/ambiguous-addressee.json) and [no match](../api/examples/variants/unresolved-addressee.json) | With fixed ambiguous evidence, return `unknown` with two alternatives or none. Reject invented IDs. A name occurring in text cannot cause a selector error. |
| [Scene 40](scenes/transcripts.md#scene-40) | After recognition, derive separate test copies with opaque IDs. Vary the silent participant’s membership and explicit mention independently. Preserve the unmodified transcript. Inspect candidate IDs and citations without assigning a social answer key. |
| [Events before profiles](../api/examples/variants/excerpt-before-profiles.json) | Store only Alice’s profile. Bob is mentioned, Charlie is the author of a reply. Compare [reading](../api/examples/variants/reading-before-profiles.json) and [classification](../api/examples/variants/classification-before-profiles.json) for Dana with the standalone excerpt. Only the former two also list Dana. Omit the viewpoint in classification and retest. |
| [Missing references](../api/README.md#supporting-records) | Repeat the same ID across author, mention and viewpoint. Expect one entry. Shorten away its sole event and omit the viewpoint. Expect none. Add a sparse profile, omit an author ID and include a name only in text. None creates a missing reference. Inject a lookup failure and check `errors`. Compare absent and out-of-window links. |
| [Latest event](../api/examples/request_reading.json) | Check the final target at zero, a [later arrival](../api/examples/variants/later-message.json) and an [unavailable count](../api/examples/variants/room-replaced.json). |
| [Edited and deleted target](../api/examples/variants/changed-target.json) | Include direct and chained edits and deletion notices before and during assessment. Check references per target, including omitted targets. Exclude replies, quotes and later payloads. Preserve the original excerpt and citations. |
| [Changed earlier target](../api/examples/variants/changed-first-target.json) | Correct the first target while the final target is stable. Verify a per-target error and valid count. Repeat after erasure, room replacement and a storage failure. An unavailable check cannot look like empty lists. |
| [Duplicate targets](../api/README.md#ambiguity-and-retries) | Select the same event by ID and text out of sequence. Resolve first, deduplicate by reference, then check each result in room order. |
| [Shared excerpt](../api/examples/variants/shortened.json) | Compare `fetch_excerpt` with the reading before input limits. Reduce one limit and verify every interpreting judge receives the exact shortened excerpt reported. |
| [Judge inputs](../api/examples/variants/mixed-targets.json) | Compare `records_used` with the distinct references delivered to judges. Repeat for `classify`. Check each result’s citations against its own input. Include inputs when a judge fails after starting. Exclude [unused context](../api/examples/variants/window-too-small.json) if no judge received it. |
| [Unavailable judge](../api/examples/variants/addressee-option-conflict.json) | Give the addressee judge a limit that fits `reply` and `question` but excludes `offer`. Test a known option conflict, an absent credential and an unsupported connection separately. Compare with addressees unrequested. All other jobs must retain the same three events. Then enable a compatible addressee judge and verify shared shortening. |
| [One target](../api/examples/request_reading.json) and [two targets](../api/examples/variants/two-messages.json) | Inspect separate and shared requests. Change target tone from `question` to `[offer, question]`. Excerpt tone always covers `[offer, reply, question]`. Both judges see the same three messages. Assert the event references even when the categories agree. |
| [Two targets and a short window](../api/examples/variants/partial-window.json) | Expect recognitions for both targets, an audience for `question` and excerpt tone over `[reply, question]`. Only the audience for `offer` and target tone over `[offer, question]` fail with `limit_exceeded`. Check no model calls for the failed jobs. |

[Back to index](#nunchi-evaluation-index)

### Execution

| Specification | Check or comparison |
| --- | --- |
| [Library boundary](../docs/Nunchi-Design.md#contract-tests) | No agent turns, message delivery or unexpected processes |
| [Readings](../docs/Nunchi-Design.md#contract-tests) | Multiple targets, input limits and partial failure |
| [Providers](../docs/Nunchi-Design.md#contract-tests) | Credentials, endpoint changes and invalid results |
| [Selecting parts](../api/examples/variants/recognition-only.json) | Compare omitted `parts`, `parts: []` and each of `addressees` and `classifications` alone. Check `unrequested` separately from `failed` and `omitted`. Reject `dimensions: []`. |
| [Judge failures](../api/examples/variants/recognition-failed.json) | Simulate individual failures and total failure for `recognise`, `request_reading` and `classify`. Each operation returns `result` with individual errors even when all judges fail. An unresolved target returns a top-level error. |
| [Temporary outage](../api/examples/variants/recognition-failed.json) · [missing credential](../api/examples/variants/missing-credential.json) · [unknown cause](../api/examples/variants/provider-unknown.json) | Check `retryable` is true, false and null respectively. Check throttling, local conflicts and explicit rejection separately. Verify the same mapping at call level, no retries and no raw upstream text. |
| [Individual refusal](../api/examples/variants/excerpt-tone-refusal.json) | Return a valid target answer and a refusal for excerpt tone in reverse order. Expect `invalid_result` for excerpt tone alone. Refuse the whole response next. Both fail and an independent addressee assessment succeeds. Repeat for each supported shared format. |
| [Partial results](../docs/Nunchi-Design.md#comparing-assessments) | Invalid category vs failed shared request |
| [Response validation](../docs/Nunchi-Technical-Design.md#verifying-assessment-execution) | Omitted keys, structured output, JSON text and endpoint isolation |
| [Concurrent readings](../docs/Nunchi-Technical-Design.md#verifying-assessment-execution) | Queue and execution timeouts, cancellation and slot recovery |
| [Interface parity](../docs/Nunchi-Technical-Design.md#verification) | Same effects and references across all three interfaces |
| [Snapshot consistency](../docs/Nunchi-Technical-Design.md#verification) | Import history while a judge is paused |
| [Isolated timeout](../docs/Nunchi-Technical-Design.md#verification) | Fail excerpt tone alone |
| [Competing writes](../docs/Nunchi-Technical-Design.md#verification) | First insert vs duplicate or room deletion |
| [Migration failure](../docs/Nunchi-Technical-Design.md#verification) | Rollback and incompatible schema rejection |
| [Credential isolation](../docs/Nunchi-Technical-Design.md#verification) | Two credentials and untrusted conversation content |
| [Request IDs](../docs/Nunchi-Technical-Design.md#protocol-behaviour) | Duplicate active IDs and ignored notifications |
| [Start-up diagnostics](#start-up-and-store-paths) | Repeat the cases in text and JSON modes. A fatal error produces no response bytes. A warning leaves normal operation output and exit status intact. |
| [CLI formats](../api/README.md#cli-output) | For all operations compare JSON stdout with the exact result or error. Check terminal text, pipe and file JSON, both explicit overrides, UTF-8, newlines and separate diagnostics. Confirm `nunchi rpc` still returns envelopes. |
| [Exit status](../api/examples/variants/partial-write.json) | Return zero for a result, including `null`, empty lists, partial imports and failed judges. Reject malformed input or a [missing event](../api/examples/variants/missing-event.json) with non-zero status and a bare JSON error in JSON mode. |
| [CLI and tools](../docs/Nunchi-Plan.md#cli-and-tool-integration) | Check the [ten default operations](../api/README.md#records-and-updates) and explicit replacement. Test import item failures through a tool, exit status and clean standard output. |
| [Protocol](../docs/Nunchi-Plan.md#cli-and-tool-integration) | Malformed input, batches and cancellation during other calls |

[Back to index](#nunchi-evaluation-index)

### Model compatibility

Run the [installed package](../docs/Nunchi-Plan.md#live-compatibility) against real endpoints under the [live evaluation rules](../docs/Nunchi-Plan.md#evaluation-infrastructure). Use development inputs only. If an example belongs to a held-out group, use a development case that exercises the same behaviour. Reserve scene comparisons until standalone recognition has been verified. A passing case requires an actual model call, a valid response and a completed result for each assessment under test. Verify the subject, scope, evidence references and permitted values. Track behavioural quality separately.

| Protocol or feature | Cases and required observations |
| --- | --- |
| [Generative protocols](../docs/Nunchi-Technical-Design.md#generative-protocols) | Run [the same event](recognition/events.jsonl#L2) through `recognise` on `chat_completions`, `responses`, `anthropic_messages` and `gemini_interactions`. Verify isolation and a valid recognition result on each. |
| [Anthropic Messages](../api/examples/variants/connection-protocols.json) | Run `recognise` with a workspace-specific credential and with a credential requiring `workspace_id` for each mode claimed. Check the selected header, a bounded adapter default and an explicit `max_tokens`. Test workspace replacement and invalid limits offline. |
| [Output formats](../api/README.md#connections) | For each generative protocol, exercise JSON text and each advertised schema-enforced mode with a compatible model. Check the outgoing format, acceptance and local validation. A valid JSON answer alone cannot establish schema enforcement. |
| [Reading](../api/examples/request_reading.json) | On each generative protocol, request addressees, target tone and excerpt tone for Trivia. Check each part independently. Verify separate and shared requests where supported. |
| [Direct classification](../api/examples/classify.json) | Exercise each classification protocol on the same eligible targets. Check one target result per dimension and no recognition or excerpt assessment. |
| [Typed decisions](../docs/Nunchi-Technical-Design.md#typed-decisions) | Run [scene 24](scenes/cases.jsonl#L4) with `classify` and `request_reading` using `openrouter_decisions` for classification. Check both dimensions, then add tone and compare scopes. Keep other jobs on compatible connections. Check available scores, confidence and citations. This is a survey. |
| [Routing and reporting](../docs/Nunchi-Plan.md#evaluation-infrastructure) | Record the requested endpoint name, protocol and model alongside the actual provider and model when reported. Mark absent observations unknown. Distinguish provider changes from method changes. |

Record a separate outcome for every claimed combination. A replay, a blocked run or a missing assessment cannot count as a live pass. Keep raw credentials and conversation content out of compatibility reports.

[Back to index](#nunchi-evaluation-index)

### Recovery across interfaces

| Case | Expected result |
| --- | --- |
| [All 23 operations](../api/README.md#operations) | Add an unexpected parameter to a valid request for each operation. Compare the protocol error and JSON CLI error. Verify the reason, pointer and correction, no side effects and a successful corrected call. Check the exported tool schema catches the same mistake before invocation. |
| [Partial results](../api/README.md#recovering-from-errors) | Compare JSON and human output for a failed middle item, unknown dimension, rejected model option and unavailable final count. Preserve successes, identify failures and verify no extra provider calls. |
| [Missing values](../api/examples/variants/incomplete-provider.json) | Verify a missing field points to its supplied container. Test omitted params, keys containing / or ~, and the same failure in a batch. Check diagnostics never echo a credential. |
| [Interrupted import](../api/README.md#import-failures) | Check the cancellation error and processed items against the [resume case](../api/examples/variants/cancelled-import.json). Separately drop the reply and replay the original evidence with the same IDs. Previously committed events appear exactly once. |

### Release

| Specification | Check or comparison |
| --- | --- |
| [Assessment quality](../docs/Nunchi-Plan.md#held-out-verification) | Compare each keyed output with its frozen criteria, including missing answers, evidence coverage and independent group counts. Block unmeasured claims. Report survey distributions separately. |
| [Live provider verification](#model-compatibility) | Reconcile all advertised protocols and features against the release candidate’s live results. Reject missing, failed or simulated proof. |
| [Recovery](../docs/Nunchi-Plan.md#recovery-and-isolation) | Interrupt imports, replay and verify acknowledged writes |
| [Isolation](../docs/Nunchi-Plan.md#recovery-and-isolation) | Check destinations, secrets, processes and ports |
| [Installation](../docs/Nunchi-Plan.md#installation-and-performance) | Python versions, operating systems and architectures |
| [Performance](../docs/Nunchi-Plan.md#installation-and-performance) | Startup, memory, installation size and million-event retrieval |
| [Storage latency](../docs/Nunchi-Technical-Design.md#performance-and-reliability) | Fetch 20 events during import |
| [Reading latency](../docs/Nunchi-Technical-Design.md#performance-and-reliability) | Fixed local replies vs live endpoint |
| [Concurrency](../docs/Nunchi-Technical-Design.md#performance-and-reliability) | Compare 1, 4, 16 and 32 simultaneous calls |
| [Cost per reading](../docs/Nunchi-Technical-Design.md#performance-and-reliability) | Calls, tokens, cost and completeness |
| [Held-out event verification](../docs/Nunchi-Plan.md#held-out-verification) | Report standalone categories separately. Use `request_reading` to verify zero clear conversations omitted and the frozen notice ceiling met. Count eligible targets even if interpretation fails. Include group sizes and report missing coverage. |
| [Held-out scene verification](../docs/Nunchi-Plan.md#held-out-verification) | Score only specified expectations. Report open readings without grading. |
| [Release decision](../docs/Nunchi-Plan.md#held-out-verification) | Installed package passes the agreed checks |

[Back to index](#nunchi-evaluation-index)

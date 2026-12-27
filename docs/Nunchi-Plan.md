# Nunchi implementation plan

The first behavioural milestone is verifying whether a single event is communication between participants. Once recognition is verified, the library can build on it to provide a social reading for one participant. The application decides how to act on it.

Nunchi provides the JSON-RPC API, CLI and tool definitions. Integrations with caller applications are **out of scope**. These include MCP bridges, agent plugins and agent runners.

## API design

Review the [JSON contracts and examples](../api/README.md#operations) alongside the operation descriptions in [Design]. Settle the [caller-visible choices](../api/README.md#decisions-for-review) before implementing handlers. The agreed schemas define the public format. The Pydantic registry described in [Technical design] must reproduce that contract.

**Verify.** Run the [contract checks](../api/README.md#validating-the-contracts) when the interface changes and alongside the implementation tests at each stage. For each method, check the request, result and error shapes against the examples. Verify the boundary between a rejected call, an individual write failure and an unavailable assessment. Check argument and return types independently of the JSON-RPC envelope for the CLI and tools. Verify [identification and retries](../api/README.md#ambiguity-and-retries) for each affected operation. Confirm that writes reject selectors and existing ID-based calls remain valid.

## Delivery milestones

Core API development and preparation of isolated recognition events can proceed in parallel. Room management can start as soon as the core API persists events.

| Milestone | Stages | Outcome |
| --- | --- | --- |
| [Foundation](#foundation) | Repository preparation, core API and recognition dataset | Persistent conversation records and reproducible evaluation inputs. |
| [Functional implementation](#functional-implementation) | Standalone recognition, single-target readings, room management, classification and multi-target readings | All seven capabilities are available through JSON-RPC. |
| [Empirical validation and integration](#empirical-validation-and-integration) | Assessment evaluation, default selection, CLI and tool integration | Documented defaults supported by measurements and consistent behaviour across all interfaces. |
| [Release qualification](#release-qualification) | Installation, reliability and independent verification | An installable package with verified behaviour and documented platform support. |

## Implementation stages

Test the interface from the first operation. Evaluate `recognise` independently before preparing social cases or implementing interpretation.

| Stage | Scope | Exit criteria |
| --- | --- | --- |
| [Repository and environment preparation](#repository-and-environment-preparation) | Repository reset, clean workspace and approved materials. | The reset commit has an empty tree and the expected parent. The build environment is independent of prior tooling. |
| [Core API and event persistence](#core-api-and-event-persistence) | Python package, JSON-RPC, operation registry and SQLite storage. | Records survive a restart. Replay, conflicts and invalid requests produce the specified results. |
| [Recognition dataset](#recognition-dataset) | Single events and matched variants from the design. | Inputs contain only available event evidence. Related variants stay together when reserving events. |
| [Standalone conversation recognition](#standalone-conversation-recognition) | `recognise`, including uncertainty and failure. | Contract checks pass. Labelled cases and inconclusive evidence have been evaluated separately. |
| [Single-target social interpretation](#single-target-social-interpretation) | `request_reading`, omission rules, addressees, tone and summary. | The reading preserves evidence and independent results. Changes to the excerpt leave recognition input unchanged. |
| [Room management and historical retrieval](#room-management-and-historical-retrieval) | Room hierarchy, membership, event links, search and excerpts. | Room changes preserve the required history. Ordering and pagination remain stable during imports. |
| [Assessment configuration and classification](#assessment-configuration-and-classification) | Scoped settings, custom dimensions and standalone classification. | Overrides persist and clear correctly. Each dimension works independently in classification and in a reading. |
| [Multi-target social interpretation](#multi-target-social-interpretation) | Target selection, shared evidence, input limits and concurrent updates. | Each target is recognised separately. Interpretation uses one snapshot and reports omissions and limits. |
| [Assessment evaluation and default selection](#assessment-evaluation-and-default-selection) | Methods, confidence thresholds, dimensions, windows and execution strategies. | Results justify the defaults. Methods, limits and release thresholds are fixed. |
| [CLI and tool integration](#cli-and-tool-integration) | One-shot commands and tool definitions from the API registry. | All 21 operations behave consistently across interfaces. Transport, cancellation and shutdown checks pass. |
| [Release qualification](#release-qualification) | Installation, recovery, isolation, performance and held-out evaluations. | The installed package passes the agreed checks on every supported platform. Limitations are documented. |

Repeat earlier checks at each stage. Use fixed judge outputs for contract tests and real assessments for behavioural evaluations. Keep evaluation code and data outside the distributed library.

## Foundation

### Repository and environment preparation

**Repository reset completed.** The reset commit removed every tracked path, including hidden files, and retained the previous commit as its parent. Git history preserves the earlier implementation.

**Environment.** Use a fresh checkout of the documentation baseline, an isolated development environment and a clean build cache. Build from the [Capability model], [Design] and [Technical design]. Exclude prior code, agent instructions, prompts, tests, frameworks and automation. Use new test stores and configuration.

**Exit criteria.** Verify the reset commit’s empty tree and parent. Check the workspace and build environment for inherited instructions, hooks, settings, generated files and dependencies on prior automation.

### Core API and event persistence

**Depends on** repository and environment preparation and the [API design](#api-design).

**Build.** Package `nunchi rpc` in Python. Implement line-delimited JSON-RPC 2.0, request IDs, errors and a shared Pydantic operation registry. Create a versioned SQLite store using APSW. Compare the schemas generated from the registry with the reviewed [API contracts](../api/README.md). Check the loaded SQLite build before shared writes. Commit each event independently.

**Record.** Implement `configure`, `set_room`, `set_participant` and `record_events`. In Trivia, Alice offers to host if nobody else wants to. Codex replies “Trivia night sounds great!” Alice asks “Codex, are you hosting the first round then? What time?”

**Exit criteria.** Implement `fetch` and `fetch_excerpt`. Record the messages as `offer`, `reply` and `question`. After three successful writes, restart. Each reference resolves and the excerpt contains all three messages in order. No model call occurs.

**Evaluate.** Register the two #memes rooms on different servers. Resolve one by server and channel. Omit the server, check the ambiguity and retry with the chosen reference. Replay an event unchanged, then with different content. Expect `already_present` and `id_conflict`. Put a malformed event between valid ones. Only that item fails. Repeat the [undated import](../api/README.md#event-evidence) after restart. Preserve both the original registration time and the supplied sequence. Fetch the symbol with its link, no type and no event timestamp. Adding a type on replay must conflict. A malformed request envelope writes nothing.

### Recognition dataset

**Depends on** repository and environment preparation.

**Prepare.** Use the [recognition cases](../evals/README.md#recognition-cases) to build a separate set of recorded events. Vary one signal at a time. Label each variant from what it actually discloses. Keep ambiguous cases separate from clear conversation and clear notices. The [preliminary study](../evals/recognition/README.md) guides case selection.

**Evaluate.** Inspect the event passed to the judge. It includes supplied source, trigger and link fields. Use the [reaction controls](../evals/README.md#reactions) to verify that absent fields stay absent. Exclude locally assigned registration times, linked records, surrounding history, case descriptions, labels and reviewer judgements.

**Exit criteria.** Each input can be replayed independently. Each expected result is supported by the visible fields. Reserve whole groups of related events for final verification before tuning.

## Functional implementation

### Standalone conversation recognition

**Depends on** the core API with persistent storage and the recognition dataset.

**Build.** Implement [`recognise`](Nunchi-Design.md#recognise) for one event, including optional `settings_for`. Close the read transaction before running the judge. For model assessments, start with sequential HTTPX calls to an authorised Chat Completions endpoint. Bind credentials to that endpoint. Validate both schema-enforced responses and JSON text locally.

**Verify the contract.** Hold the event fixed and vary the room history and contents of linked records. The judge must receive identical evidence. Repeat by ID, name and text. An ambiguous author or event must prevent the judge from running. Use fixed results to check categories, method, evidence, gaps, contradictions, score and confidence. Distinguish a completed `indeterminate` result from a failed attempt with an error.

**Evaluate behaviour.** Run the [matched cases and controls](../evals/README.md#recognition-cases) with actual assessments. Compare errors in each direction by supplied type, including a group with no type. Keep open cases out of accuracy figures. Report indeterminate results, failures and missing confidence separately. Compare error rates at similar scores across confidence levels.

**Exit criteria.** Pass the [recognition contract checks](../evals/README.md#recognition-contract-checks) and review the observed judgements against the visible evidence before beginning social interpretation. The design sets numerical limits for omissions in readings. It sets no separate accuracy threshold for standalone recognition.

### Single-target social interpretation

**Depends on** verified standalone conversation recognition.

**Prepare.** Use the original [scene archive](../evals/scenes/README.md) for social evaluations. Map each proposed check to a specified output of `request_reading` or `classify`. Record participant, targets, available events, dimensions and settings separately from the transcript. Distinguish expected results from open surveys. Reserve whole scenes and related exchanges before tuning. Keep the short Trivia example separate from scene 25.

**Verify inputs.** Replay only the events available at the point of assessment. Exclude review notes, expected outcomes, later messages and old reading packages. The caller decides whether and how to respond.

**Build.** Implement [`request_reading`](Nunchi-Design.md#request_reading) for one target. Reuse standalone recognition. Apply the [omission rule](Nunchi-Design.md#when-to-omit-interpretation) and retain the event in the excerpt. Run the requested interpretation judges for eligible targets.

**Exit criteria.** Read `question` for Codex with explicit test settings. Return recognition, addressee, target tone, excerpt tone, summary, evidence, later-event count and latest reference. Force excerpt tone to time out. Other results survive. Check the [omission boundaries](../evals/README.md#interpretation-eligibility), including missing confidence and failed recognition. A reading starts no agent and sends no message.

**Evaluate.** Compare windows of one, two and three events. Add the reply and then the offer while keeping `question` as the only target. Recognition input stays identical. Check that the judge identifies Codex as the addressee. Record changes in the summary.

### Room management and historical retrieval

**Depends on** core API and event persistence.

**Build.** Add nested rooms, memberships, roles, `list_rooms`, `list_participants`, `delete_room` and `delete_participant`. Index event order, imports and links. Implement `record_edit`, `record_deletion`, `fetch_related_events`, `search_events` and `set_excerpt_window`. Implement all window rules and both directions.

**Exit criteria.** Reject room cycles and keep roles local to each room. Deleting a profile preserves author IDs. Deleting a populated room requires explicit history deletion and preserves its children. Import a deletion before its original and edit. Once all three arrive, both texts and the deletion remain linked and retrievable.

**Evaluate.** Import timestamp ties in reverse order. Check that source time takes precedence over registration time. Repeat with caller registration alone and with an undated batch. Check time filters and duration windows at each boundary. An untyped event still occupies a window position. A type filter skips it and it cannot reset “since last spoke”. Page through “since last spoke” while another message and an earlier import arrive. Return the original matches exactly once. A fresh search sees matching new arrivals. Distinguish missing links from originals outside the window. Exercise selectors in search bounds, excerpt endpoints and last-speaker windows. Rename an author between pages and verify the cursor retains the original selection.

### Assessment configuration and classification

**Depends on** single-target social interpretation.

**Build.** Implement `set_judge_settings`, `fetch_settings` and `classify`. Resolve each field across global, room, participant and participant-in-room scopes. Include the source of each value. Support custom questions, categories and explicit dimension selection.

**Exit criteria.** Clear Codex’s three-second limit and recover Trivia’s five-second limit without changing its model. Save only non-secret defaults when explicitly requested. Direct classification includes notices and bypasses recognition. Two dimensions return two results with independent scores and confidence.

**Evaluate.** In scene 24, ask whether the “director’s cut” remark teases Hermes and whether it requests brevity. Both can apply. Compare the direct classifications with the same questions in a reading. Repeat with different windows.

### Multi-target social interpretation

**Depends on** room management, historical retrieval, configurable assessments and standalone classification.

**Build.** Deduplicate and order targets. Freeze the excerpt and settings in one snapshot. Recognise each target in isolation. Protect targets and intervening events when applying input limits. Flag any shortening. Refresh the later-event count before returning.

**Exit criteria.** Select `offer` and `question`. Keep `reply` as context. Return two audience assessments, combined target tone, excerpt tone and one summary. A two-event window cannot fit both targets. Preserve recognition and report `limit_exceeded` for affected parts.

**Evaluate.** Mix a confidently recognised notice with a question. Keep it in the excerpt and exclude it from target tone. With two such notices, return omission reasons and records without interpreting either. With no later events, verify zero and the final target reference. Pause a reading during a late import and a new message. Only the new message increases the count. Room deletion or replacement makes the count unavailable.

## Empirical validation and integration

### Assessment evaluation and default selection

[Recognition cases](../evals/README.md#recognition-cases) · [Social evaluations](../evals/README.md#social-readings-and-classifications) · [Scene archive](../evals/scenes/README.md) · [Verification checks](../evals/README.md#verification-checks)

**Depends on** multi-target social interpretation and results from the development evaluations.

Run the following comparisons as the relevant operations become available. Use development cases to select methods and defaults. Reserve the held-out cases for release qualification.

#### Omission threshold

Reuse the [recognition cases](../evals/README.md#recognition-cases) with identical event evidence in both operations. Measure how the recognition result affects interpretation.

Compare `recognise` with the omissions in `request_reading`. Sweep thresholds from 1.0 down. Measure missed conversation and notices passed to interpretation. Omit only a supported notice at or above the threshold. Missing confidence, indeterminate results and failures must allow interpretation. An omitted notice must remain available to explain a later “Finally!”

#### Social behaviour assessment

In scene 07 check that Alice addressed Codex and Claude-Code answered. In scene 25 check that enthusiasm in `e4` contains no explicit offer. Survey how readings of `e8` relate it to `e4`.

Compare a single tone category with independent indicators such as playfulness and irritation. Add the custom brevity question from scene 24. Record results, scores, confidence, omissions and failures. On labelled cases, measure errors and whether confidence adds information beyond the score. For open questions, report the spread of interpretations across repeated runs.

#### Comparison of assessment methods

Compare each method on tasks it can perform. Fix questions and evidence. Hold recognition outcomes constant when comparing interpretation. Compare separate sequential calls with one structured call for compatible jobs using the same model and settings. Test deterministic rules, probabilistic decision models and a hybrid that calls a model for ambiguous cases. Repeat complete readings to capture the effects of omissions and failures.

Measure coverage, abstentions, errors, calls avoided and results lost to failure. Corrupt one category, omit one key and fail the entire shared request separately. Only dependent results may fail.

#### Reading window and reply evidence

For each social check, identify which events supply evidence for the specified output before varying the window. Compare coverage against excerpt size using those events. Track truncation by model limits separately. When a reply points outside a fixed window, compare the link alone, adding the author, and adding author and text. Measure addressee accuracy on labelled cases, uncertainty, input size and lookup time as history grows. Keep recognition isolated.

#### Execution limits and default selection

**Build.** Implement bounded concurrency, cancellation by request ID, separate queue and execution deadlines and per-result validation. Keep each assessment independently configurable. Combine jobs only when settings, deadlines and evidence permit.

**Measure concurrency.** Compare limits of 1, 4, 16 and 32 simultaneous model calls per process. Test one reading, then several at once. Hold hardware, endpoint, model, inputs and workload fixed within each comparison. Record median and 95th percentile latency, queue and execution time, throttling, timeouts, calls, tokens and cost per reading. Include partial results.

**Check execution.** Separate incompatible jobs when only the summary’s endpoint changes. Confirm that a slow assessment still allows queries and cancellation. Force timeouts while queued and running. Verify the reported phase, release of all slots and preservation of other results.

**Select.** Compare quality and coverage per task. Reject contract violations. For comparable results prefer simpler methods with lower latency and cost. Record trade-offs. Integrate and retest only the selected methods in the library.

**Exit criteria.** Use development results to set a ceiling below 100% for the fraction of clear notices sent for interpretation. Freeze that ceiling, the recognition threshold, methods, standard indicators, window, reply evidence and concurrency limit before opening the held-out sets.

### CLI and tool integration

**Depends on** multi-target social interpretation.

**Build.** Generate one-shot commands and `tool_definitions` from the JSON-RPC registry. Use a test host to select definitions and invoke their methods. Handle batches, conflicting IDs, end of input and broken pipes.

**Exit criteria.** All 21 operations expose the same behaviour across the three interfaces. Default tools exclude writes and configuration. Explicit selection replaces that list. Diagnostics stay off standard output. One-shot commands return a non-zero exit status for rejected operations.

**Evaluate.** Run the same contract cases with fixed judge outputs through each interface. Resolve a tool result through the CLI. Compare statuses, effects, errors and evidence. Interleave bad input, a batch and valid calls. Cancel one reading while another completes. Expect one final reply per request ID and no reply to the cancellation notification.

## Release qualification

**Depends on** the selected defaults, frozen release thresholds and completed CLI and tool integration.

### Recovery and isolation

**Test storage.** Implement transactional upgrades and rollback. Race room deletion against a first write. Interrupt an import and replay it. Upgrade a populated store and force a migration failure. Reject incompatible schemas on open and inside existing transactions. Check that acknowledged writes survive and failed migrations roll back.

**Check isolation.** Test two credentials, a changed endpoint and instructions embedded in messages. No key or evidence reaches an unauthorised destination. No credential appears in storage, logs or results. A failed request returns `provider_failed` without fallback. Check for unexpected child processes or listening ports.

### Installation and performance

**Install.** Build a clean distribution with the `nunchi` command. Test it on Linux, macOS and Windows, on x86-64 and ARM64, with CPython 3.14 and 3.15. Check binary dependencies install without a compiler. Run Trivia across restarts and in a reused process. Record versions and advertise only passing combinations.

**Measure.** Separate startup from warm requests. Record peak memory and installed size. Fetch 20 events from a million-event room during an import. Report throughput, lock waits, median and 95th percentile fetch times. Compare readings using fixed replies and a live endpoint to isolate model latency.

### Held-out verification

**Recognition.** Run the frozen configuration on reserved events. Require zero clear conversations skipped and a fraction of clear notices sent for interpretation at or below the agreed ceiling. Report ambiguous events, missing confidence and failures separately.

**Social readings.** Run the reserved scenes with the chosen defaults. Check evidence coverage, addressees and other predetermined answers against the recorded expectations. Report changes in open interpretations without assigning a pass or fail.

**Release decision.** Require the installed package to pass the contract tests across all seven capabilities and the agreed installation, recovery, isolation, performance and behavioural checks. If a threshold fails, revise on development cases and verify on fresh held-out cases. Document supported environments, defaults, upgrade behaviour and measured limitations.

[capability model]: Nunchi-Capability-Model.md
[design]: Nunchi-Design.md
[technical design]: Nunchi-Technical-Design.md

# Nunchi implementation plan

**Agreed.** The first usable version lets an application record a conversation and request a social reading for one participant. The application decides how to act on it.

## Clean start

**Clear the repository.** After plan approval, make a normal commit that removes every tracked path from the existing Nunchi repository, including hidden files. Keep the previous commit as its parent. Git history is the recovery path.

**Start fresh.** Check out the reset commit in a new workspace. Use a fresh session, environment and build cache. Build from the [Capability model], [Design] and [Technical design]. Keep prior code, agent instructions, prompts, tests, frameworks and automation out of the new build. Treat pre-reset history as recovery material only. Use new test stores and configuration.

**Acceptance.** Verify the commit has an empty tree and the expected parent. Check the fresh checkout and build environment for inherited instructions, hooks, settings and generated files. Resolve any dependency on old automation before the first build.

## Delivery order

Prepare evaluation cases alongside storage work. Start interface tests with the first operation. The dependencies below apply to stage completion.

| Stage | Depends on | Result |
| --- | --- | --- |
| [Recorded exchange](#recorded-exchange) | Clean start | Three messages survive a restart. |
| [Evaluation cases](#evaluation-cases) | Clean start | Inputs and expected outcomes are separate. |
| [First reading](#first-reading) | Recorded exchange and evaluation cases | One message is read in context. |
| [Room history](#room-history) | Recorded exchange | Searches stay stable as events arrive. |
| [Configurable classification](#configurable-classification) | First reading | Custom questions work independently. |
| [Multiple targets](#multiple-targets) | Room history and configurable classification | Selected events share the same evidence. |
| [Choosing defaults](#choosing-defaults) | Multiple targets and evaluation results | Methods and limits are fixed for verification. |
| [Commands and tools](#commands-and-tools) | Multiple targets | All 21 operations work across interfaces. |
| [Release checks](#release-checks) | Frozen defaults, commands and tools | An installed package passes verification. |

Repeat earlier checks at each stage. Keep evaluation code and data outside the distributed library. Use fixed judge outputs for contract checks and real assessments for behaviour studies.

## First usable reading

### Recorded exchange

**Build.** Package `nunchi rpc` in Python. Implement line-delimited JSON-RPC 2.0, request IDs, errors and a shared Pydantic operation registry. Create a versioned SQLite store using APSW. Check the loaded SQLite build before shared writes. Commit each event independently.

**Record.** Implement `configure`, `set_room`, `set_participant` and `record_events`. In Trivia, Alice offers to host if nobody else wants to. Codex replies “Trivia night sounds great!” Alice asks “Codex, are you hosting the first round then? What time?”

**Acceptance.** Implement `fetch` and `fetch_excerpt`. Record the messages as `offer`, `reply` and `question`. After three successful writes, restart. Each reference resolves and the excerpt contains all three messages in order. No model call occurs.

**Evaluate.** Replay an event unchanged, then with different content. Expect `already_present` and `id_conflict`. Put a malformed event between valid ones. Only that item fails. A malformed request envelope writes nothing.

### Evaluation cases

**Prepare.** Build a test fixture loader. Label isolated events as conversation, notice or ambiguous. Rebuild the approved [conversation scenes](../evals/scenes/) from transcripts, participant data and event IDs using the current contracts. Keep the short Trivia example separate from scene 25.

**Acceptance.** Each case identifies its targets, available evidence and question. Mark known answers separately from open surveys. Reserve whole scenes and related event pairs for final verification before tuning.

**Evaluate.** Replay cases through the fixture loader and inspect the inputs. Exclude future messages, expected answers and old reading packages. Recognition sees one event. Only interpretation sees the excerpt.

### First reading

**Build.** Implement `recognise` and `request_reading` for one target. Close the read transaction before running judges. Start with sequential HTTPX calls to an authorised Chat Completions endpoint. Bind credentials to that endpoint. Validate both schema-enforced responses and JSON text locally.

**Acceptance.** Read `question` for Codex with explicit test settings. Return recognition, addressee, target tone, excerpt tone, summary, evidence, later-event count and latest reference. Force excerpt tone to time out. Other results survive. A reading starts no agent and sends no message.

**Evaluate.** Compare windows of one, two and three events. Add the reply and then the offer while keeping `question` as the only target. Recognition input stays identical. Check that the judge identifies Codex as the addressee. Record changes in the summary.

## Conversation history and classification

### Room history

**Build.** Add nested rooms, memberships, roles, `list_rooms`, `list_participants`, `delete_room` and `delete_participant`. Index event order, imports and links. Implement `record_edit`, `record_deletion`, `fetch_related_events`, `search_events` and `set_excerpt_window`. Implement all window rules and both directions.

**Acceptance.** Reject room cycles and keep roles local to each room. Deleting a profile preserves author IDs. Deleting a populated room requires explicit history deletion and preserves its children. Import a deletion before its original and edit. Once all three arrive, both texts and the deletion remain linked and retrievable.

**Evaluate.** Import timestamp ties in reverse order. Page through “since last spoke” while another message and an earlier import arrive. Return the original matches exactly once. A fresh search sees matching new arrivals. Distinguish missing links from originals outside the window.

### Configurable classification

**Build.** Implement `set_judge_settings`, `fetch_settings` and `classify`. Resolve each field across global, room, participant and participant-in-room scopes. Include the source of each value. Support custom questions, categories and explicit dimension selection.

**Acceptance.** Clear Codex’s three-second limit and recover Trivia’s five-second limit without changing its model. Save only non-secret defaults when explicitly requested. Direct classification includes notices and bypasses recognition. Two dimensions return two results with independent scores and confidence.

**Evaluate.** In scene 24, ask whether the “director’s cut” remark teases Hermes and whether it requests brevity. Both can apply. Compare the direct classifications with the same questions in a reading. Repeat with different windows.

### Multiple targets

**Build.** Deduplicate and order targets. Freeze the excerpt and settings in one snapshot. Recognise each target in isolation. Protect targets and intervening events when applying input limits. Flag any shortening. Refresh the later-event count before returning.

**Acceptance.** Select `offer` and `question`. Keep `reply` as context. Return two audience assessments, combined target tone, excerpt tone and one summary. A two-event window cannot fit both targets. Preserve recognition and report `limit_exceeded` for affected parts.

**Evaluate.** Mix a confidently recognised notice with a question. Keep it in the excerpt and exclude it from target tone. With two such notices, return omission reasons and records without interpreting either. Pause a reading during a late import and a new message. Only the new message increases the count. Room deletion or replacement makes the count unavailable.

## Evaluation plan

Start recognition checks with the first reading and add scenes as operations become available. Use development cases to choose methods and defaults. Keep the reserved cases untouched until release verification.

### Recognising conversation

Pair “Build 276 passed” as an automated notice and as a bot’s reply to a lookup. Change one signal at a time. Include previews, status updates, reactions, greetings without mentions, the participant’s own messages, agent exchanges, edits and deletions.

Compare `recognise` with the omissions in `request_reading`. Sweep thresholds from 1.0 down. Measure missed conversation and notices passed to interpretation. Omit only a supported notice at or above the threshold. Missing confidence, indeterminate results and failures must allow interpretation. An omitted notice must remain available to explain a later “Finally!”

### Assessing social behaviour

In scene 07 check that Alice addressed Codex and Claude-Code answered. In scene 25 check that enthusiasm in `e4` contains no explicit offer. Survey how readings of `e8` relate it to `e4`.

Compare a single tone category with independent indicators such as playfulness and irritation. Add the custom brevity question from scene 24. Record results, scores, confidence, omissions and failures. On labelled cases, measure errors and whether confidence adds information beyond the score. For open questions, report the spread of interpretations across repeated runs.

### Comparing assessment methods

Compare each method on tasks it can perform. Fix questions and evidence. Hold recognition outcomes constant when comparing interpretation. Compare separate sequential calls with one structured call for compatible jobs using the same model and settings. Test deterministic rules, probabilistic decision models and a hybrid that calls a model for ambiguous cases. Repeat complete readings to capture the effects of omissions and failures.

Measure coverage, abstentions, errors, calls avoided and results lost to failure. Corrupt one category, omit one key and fail the entire shared request separately. Only dependent results may fail.

### Selecting the reading window

Identify the relevant events in each scene. Compare their coverage against excerpt size for different reading windows. Track truncation by model limits separately. When a reply points outside a fixed window, compare the link alone, adding the author, and adding author and text. Measure addressee accuracy on labelled cases, uncertainty, input size and lookup time as history grows. Keep recognition isolated.

## Choosing defaults

**Build.** Implement bounded concurrency, cancellation by request ID, separate queue and execution deadlines and per-result validation. Keep each assessment independently configurable. Combine jobs only when settings, deadlines and evidence permit.

**Measure concurrency.** Compare limits of 1, 4, 16 and 32 simultaneous model calls per process. Test one reading, then several at once. Hold hardware, endpoint, model, inputs and workload fixed within each comparison. Record median and 95th percentile latency, queue and execution time, throttling, timeouts, calls, tokens and cost per reading. Include partial results.

**Check execution.** Separate incompatible jobs when only the summary’s endpoint changes. Confirm that a slow assessment still allows queries and cancellation. Force timeouts while queued and running. Verify the reported phase, release of all slots and preservation of other results.

**Select.** Compare quality and coverage per task. Reject contract violations. For comparable results prefer simpler methods with lower latency and cost. Record trade-offs. Integrate and retest only the selected methods in the library.

**Acceptance.** Use development results to set a ceiling below 100% for the fraction of clear notices sent for interpretation. Freeze that ceiling, the recognition threshold, methods, standard indicators, window, reply evidence and concurrency limit before opening the held-out sets.

## Commands and tools

**Build.** Generate one-shot commands and `tool_definitions` from the JSON-RPC registry. Use a test host to select definitions and invoke their methods. Handle batches, conflicting IDs, end of input and broken pipes.

**Acceptance.** All 21 operations expose the same behaviour across the three interfaces. Default tools exclude writes and configuration. Explicit selection replaces that list. Diagnostics stay off standard output. One-shot commands return a non-zero exit status for rejected operations.

**Evaluate.** Run the same contract cases with fixed judge outputs through each interface. Resolve a tool result through the CLI. Compare statuses, effects, errors and evidence. Interleave bad input, a batch and valid calls. Cancel one reading while another completes. Expect one final reply per request ID and no reply to the cancellation notification.

## Release checks

### Recovery and isolation

**Test storage.** Implement transactional upgrades and rollback. Race room deletion against a first write. Interrupt an import and replay it. Upgrade a populated store and force a migration failure. Reject incompatible schemas on open and inside existing transactions. Check that acknowledged writes survive and failed migrations roll back.

**Check isolation.** Test two credentials, a changed endpoint and instructions embedded in messages. No key or evidence reaches an unauthorised destination. No credential appears in storage, logs or results. A failed request returns `provider_failed` without fallback. Check for unexpected child processes or listening ports.

### Installation and performance

**Install.** Build a clean distribution with the `nunchi` command. Test it on Linux, macOS and Windows, on x86-64 and ARM64, with CPython 3.14 and 3.15. Check binary dependencies install without a compiler. Run Trivia across restarts and in a reused process. Record versions and advertise only passing combinations.

**Measure.** Separate startup from warm requests. Record peak memory and installed size. Fetch 20 events from a million-event room during an import. Report throughput, lock waits, median and 95th percentile fetch times. Compare readings using fixed replies and a live endpoint to isolate model latency.

### Held-out verification

**Recognition.** Run the frozen configuration on reserved events. Require zero clear conversations skipped and a fraction of clear notices sent for interpretation at or below the agreed ceiling. Report ambiguous events, missing confidence and failures separately.

**Social readings.** Run the reserved scenes with the chosen defaults. Check evidence coverage, addressees and other predetermined answers against the recorded expectations. Report changes in open interpretations without assigning a pass or fail.

**Release decision.** Require the installed package to pass the contract tests across all seven capabilities and the agreed evaluation checks. If a threshold fails, revise on development cases and verify on fresh held-out cases. Document supported environments, defaults, upgrade behaviour and measured limitations.

[capability model]: Nunchi-Capability-Model.md
[design]: Nunchi-Design.md
[technical design]: Nunchi-Technical-Design.md

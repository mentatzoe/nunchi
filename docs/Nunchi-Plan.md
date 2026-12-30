# Nunchi implementation plan

The first behavioural milestone is to recognise whether one recorded event is communication between participants. Verify that judgement on isolated events before developing social readings or classification.

“Hello everyone!” is conversational. A reading can identify the room as its audience. A participant who was never addressed can request that reading. The caller decides whether to respond. Nunchi makes no judgement about who should speak or whether a reply would be useful.

Verification ends at the public interface. Assess the records, evidence and social judgements Nunchi returns. An experiment on a caller’s behaviour measures that particular integration. It is outside the build and release criteria. The [evaluation index](../evals/README.md#evaluation-evidence) separates exploratory evidence, contract checks, live compatibility and behavioural results.

Nunchi delivers a library with JSON-RPC, a CLI and tool definitions. Integrations with caller applications are **out of scope**, including MCP bridges, agent plugins and agent runners.

## Implementation stages

**Release scope.** Nunchi must implement all [23 public operations](../api/README.md#operations) and pass verification for all [seven capabilities](Nunchi-Capability-Model.md#capability-map). The stages below describe the order of work.

After preparing the environment, start work on configuration and records, the evaluation infrastructure and the [recognition dataset](../evals/README.md#recognition-cases) in parallel. The first live model run is part of standalone recognition.

| Stage | Depends on | Exit criteria |
| --- | --- | --- |
| [Environment](#repository-and-environment-preparation) | Agreed specifications | Offline checks pass in an isolated checkout. |
| [Configuration, record writes and lookup](#configuration-record-writes-and-lookup) | Environment | `configure`, `set_room`, `set_participant`, `record_events` and `fetch` pass configuration, persistence, replay and lookup checks. |
| [Evaluation infrastructure](#evaluation-infrastructure) | Environment | Replay cases offline, verify failure handling and reconcile reports with the case list. Verify live access at recognition. |
| [Recognition dataset](#recognition-dataset) | Environment | Independent groups cover conversations and notices in both sets. Inputs and answer keys are separate. |
| [Judge settings and excerpt windows](#settings-and-inheritance) | Store configuration and record lookup | Overrides can precede registration. Stored and effective values agree across processes. |
| [Standalone recognition](#standalone-conversation-recognition) | Recorded events, participant settings, evaluation infrastructure and recognition dataset | Evidence isolation and result contracts pass. Review actual development results and gaps before starting social interpretation. |
| [Model protocols](#model-protocols) | First working recognition request | Exercise all four generative protocols. Verify each supported feature live as its assessment becomes available. |
| [Rooms, participants and history](#room-management-and-historical-retrieval) | Stored records and lookup, window settings for excerpt tests | Relationships, corrections, erasure, search and windows pass. This work can run alongside recognition. |
| [Social evaluation coverage](#social-evaluation-coverage) | Verified recognition | Reserve independent scenes and document which outputs have expected results, which are open and which comparisons still lack evidence. |
| [Single-target readings](#single-target-social-interpretation) | Verified recognition, settings and excerpt selection | One target produces the requested results, omissions and supporting records. |
| [Classification](#assessment-configuration-and-classification) | Verified recognition, settings and excerpt selection | Direct classification works independently. Both `classify` and `request_reading` support [decision models](#decision-models-for-classification). |
| [Multi-target readings](#multi-target-social-interpretation) | Single-target readings, classification and room history | Resolve all targets before assessment. Verify shared evidence, input limits and concurrent changes. |
| [Assessment evaluation](#assessment-evaluation-and-default-selection) | Development results for all assessments and coverage for each comparison | Methods, defaults and release criteria are fixed before held-out evaluation. |
| [CLI and tools](#cli-and-tool-integration) | All record, settings and assessment operations | All 23 operations pass cross-interface tests. |
| [Release qualification](#release-qualification) | Selected defaults, verified interfaces and model protocols | Verify all 23 operations and seven capabilities in the installed package. Pass recovery, isolation, live compatibility and held-out checks. |

## Verification across stages

Use the [capability model] for scope, [design] for behaviour, [technical design] for implementation and [schemas and complete exchanges](../api/README.md#operations) for the public interface. The [evaluation index](../evals/README.md) links each check to its cases.

**At every stage**, run `python -m unittest discover -s api/checks -v` from the repository root and repeat the implementation tests for all operations delivered so far. For each operation verify [error prevention](../api/README.md#error-prevention) with an invalid request and a successful correction. Check the path, unchanged state or retained results, and any provider calls. Repeat through each public interface when available.

| Check | What establishes acceptance |
| --- | --- |
| [Offline contracts](../api/README.md#validating-the-contracts) | The schemas, examples, evaluation inputs and documentation agree. These checks run without the library or a model. |
| [Running library](../evals/README.md#verification-checks) | Exercise each handler with the published requests. Validate responses, stored effects and failures. Use a controlled clock and fixed judge outputs where needed. Check the registry’s generated request and response schemas against both contracts. |
| [Model compatibility](../evals/README.md#model-compatibility) | Exercise each advertised protocol and feature against a real endpoint. Record configurations and outcomes. A replay alone cannot establish compatibility. |
| [Behaviour](../evals/README.md#recognition-cases) | Run actual assessments with recorded settings. Score only cases with an answer key. Report open surveys separately. Example scores, confidence values and settings are illustrative. |

**Identification applies to all [ten reads](../api/README.md#identification-by-operation).** Compare stable IDs and unique selectors in the same store. Resolve the room, people and events in one snapshot. Check [missing and ambiguous matches](../evals/README.md#record-identification) before any judge runs. Mutations, stored links and saved windows use IDs. Test those restrictions when each operation is introduced.

## Foundation

### Repository and environment preparation

**Task.** Use the current checkout, a fresh CPython 3.15 environment, new stores and a clean build cache. Install the [check dependencies](../api/README.md#validating-the-contracts). Keep earlier implementations, instructions, prompts, frameworks and automation out of the build.

**Acceptance.** Run the offline suite and export [one recognition case](../evals/README.md#exporting-a-case). Verify both work without a configured endpoint. Keep evaluation data and code outside the distributed package.

**Record lifecycle.** Build support for reserved event keys and history revisions into the initial store. Implement [correction and erasure](../api/README.md#correcting-and-erasing-events) with the linked-event operations. Channel edits and deletion notices continue to preserve the original.

### Configuration, record writes and lookup

**Operations.** `configure`, `set_room`, `set_participant`, `record_events` and `fetch`.

**Tasks**

- Package `nunchi rpc`. Implement line-delimited JSON-RPC 2.0, the shared Pydantic registry and [request handling](Nunchi-Technical-Design.md#protocol-behaviour), including cancellation by ID. Implement [named connections](../api/README.md#connections), independent store and provider selection and atomic updates to the user file. Keep credential values outside the API and store.
- Resolve the protocol from the trusted connection. Keep the judge’s provider pair independent of the protocol. Accept existing definitions without `protocol` as Chat Completions. Reject invalid definitions at start-up or atomically in `configure`.
- Validate [start-up settings and store paths](../api/README.md#start-up-and-store-paths) before accepting input or opening a store. Capture the starting directory once. Return the absolute path and persist it when explicitly saved. Serialise configuration changes. Bind each accepted request to one configuration.
- Create the [versioned APSW store](Nunchi-Technical-Design.md#storage-and-writes). Check the loaded SQLite build and schema compatibility. Support transactional upgrades and rollback. Commit each event independently. Retain each final status in submission order so cancellation can report progress. Keep erased keys separate from room records. Check them in the import transaction before accepting an event or revision.
- Implement [input recovery](../api/README.md#recovering-from-errors) in the shared validator. Use a stable reason, request-relative pointer and safe correction. Preserve item errors inside accepted imports.
- Apply each [room or participant patch](../api/README.md#updating-rooms-and-participants) atomically. Store event order and links. Resolve selectors against a single snapshot.

**Acceptance tests.** Run the [configuration and record checks](../evals/README.md#configuration-record-writes-and-lookup) using just the five operations above. Import edits and deletions through `record_events`. Use `fetch` for all lookups and retries. Send a malformed line followed by a valid call and verify both replies.

| Exercise | Required result |
| --- | --- |
| Record the [Trivia exchange](../api/examples/record_events.json) and restart | `offer`, `reply` and `question` resolve by reference. The same event ID in another room is independent. No assessment ran. |
| Update a room and a participant | Omitted fields survive, metadata `null` is stored and `clear` removes only the specified path. Reject conflicting edits. Removing one membership preserves the others. Room `related` contains the parent if present, direct children and current members. Participant `related` matches current memberships, including an empty list after the last removal. |
| [Detach a room and patch metadata](../api/examples/variants/detach-room.json) | Preserve its key and history. Reject protected keys, overlapping paths and traversal through a non-object. Missing paths and absent membership removals are harmless. |
| Reference an unknown parent or membership room | Return `1002 not_found`. No other part of the change commits. A missing event author or link target remains permissible. |
| [Resolve two #memes rooms, two Alices and repeated text](../evals/README.md#fetch-retries) | Retry `fetch` using the reference at each reported path. Only `1009 ambiguous_match` returns candidates and `more`. An unknown reference returns `1002 not_found`. Resolve non-member profiles by ID or account. |
| [Check error locations](../api/README.md#error-prevention) | Point to the missing parent, membership or destination room. Reject a self-linked revision on the affected item and process its siblings. |
| [Interrupt an import](../api/README.md#import-failures) | Initial open or compatibility failure gives one `1004` error. After processing starts, preserve commits, identify each failed position and continue. |
| [Cancel during an import](../api/examples/variants/cancelled-import.json) | Check zero, partial and full progress. Wait for an active commit. Verify one reply with each processed status in order. [Resume](../api/examples/variants/resume-import.json) at the first untouched event and repair failed items separately. |
| [Request IDs and cancellation](../api/README.md#request-ids) | Send raw lines and batches, preserving numeric spelling. Verify exact integer and string IDs. Reject decimal and exponent IDs before any effect. Ignore invalid cancellation targets. |
| [Connection names and fields](../api/README.md#recovering-from-errors) | Check the container pointer for an invalid name and the escaped field pointer under a valid name. Verify redaction and unchanged active and saved settings. |
| Submit malformed input | A rejected envelope writes nothing. A [bad middle item](../api/examples/variants/partial-write.json) gives `recorded`, `failed` with `invalid_input`, then `recorded`. Fetch both successful writes. |
| Import [optional evidence](../api/README.md#event-evidence) | Distinguish missing content from empty text. Preserve captions, symbols, unfamiliar values and unresolved links. Replay returns `already_present`. Changing type, content, source, trigger, mentions, order or links returns `id_conflict` and leaves the original intact. |
| Replay an undated question and reaction alongside a new undated event | Capture one `registered_at` per call for new events missing both times. Advance the clock and restart before replay. Only the new event gets the later time. Leave `timestamp` and `type` absent. For dated inputs, preserve both supplied times. |
| Fetch a message before and after an edit | `related` is unchanged on the original. The edit references its room, supplied author and original, even if the original has yet to arrive. |
| Run the [start-up cases](../evals/README.md#start-up-and-store-paths) | A missing user file is valid. If the file cannot be read or parsed, or `NUNCHI_CONNECTIONS` is malformed, the process exits non-zero with a diagnostic on stderr, no stdout and no store access. |
| Start with an incomplete default above a complete pair | Identify the missing field on stderr. Record and fetch successfully. A store-only `configure` returns `provider: null`. An incomplete explicit pair returns `-32602` and changes nothing. |
| [Save a relative path](../api/examples/variants/save-store.json), record an event and restart elsewhere | The returned and persisted paths are absolute. With no override, fetch the same event and verify that no second store was created. |
| Configure several connections without a default | Bind recognition and addressees to different names once judge settings are available. Replacing a URL never inherits a key. A second process sharing the store resolves names against its own configuration. |
| [Select protocols on one gateway](../api/examples/variants/connection-protocols.json) | Select each connection by name. An ambiguous URL cannot pick one. Replace a definition without its protocol, workspace, key or model list. Check that none carries over. Preserve the bindings of calls already in flight. |
| [Switch stores while an import runs](../evals/README.md#start-up-and-store-paths) | The whole import uses the original store. Writes submitted after a successful reply use the new store. A failed save preserves active and saved settings. |
| Validate configuration sources and selections | Check every connection definition. Override invalid default URLs and store paths with valid values, then remove the overrides. Test explicit unsafe changes with `save: true`. Never echo or persist rejected values. |
| [Validate local defaults](../evals/README.md#connection-resolution) | Resolve a new pair against the combined patch. Preserve the caller’s choice of name or URL through restart. Test missing and ambiguous selectors, same-call repair, connection replacement and startup recovery. Verify the exact error and no writes on rejection. |
| Save a default, then restart | Check the file and active state separately. Reject dependence on unsaved definitions. Accept environment definitions without copying them. Exercise concurrent saves against the latest file. No key or network access is needed. |

### Evaluation infrastructure

**Case execution.** Keep the [exporter](../evals/README.md#exporting-a-case) responsible for generating requests. Build a separate test client that runs them against the public JSON-RPC interface as each operation becomes available. Start each case in a fresh store. Await dependent writes, check every import status and stop that case on a failed setup. Validate each response against its schema.

| Run | When | What it verifies |
| --- | --- | --- |
| Offline checks | Every pull request and push | Run contract checks and tests for delivered operations without provider access. Use local test endpoints and distinct dummy keys. Replay fixed answers and errors for each implemented protocol. Verify routing, validation, timeouts and partial failures. |
| Live compatibility | When a protocol or feature becomes available | Use the public operation with a real endpoint. Recheck affected cases after changes to the adapter or configuration. |
| Development evaluation | Once the relevant operation works | Compare actual methods on the same development cases. Run local methods offline. Launch live model calls manually. |
| Held-out evaluation | Release qualification | Run the installed candidate on reserved cases with frozen settings and criteria. Keep these results out of tuning. |

**Live model access.** Run live evaluations manually from reviewed `main` commits in GitHub Actions. Keep pull request jobs offline and outside the live environment. In the `live-evals` environment, set [connection variables](../api/README.md#connections) `NUNCHI_CONNECTIONS`, `NUNCHI_ENDPOINT` and `NUNCHI_MODEL`. Bind the selected connection’s `key_env` to the secret `NUNCHI_EVAL_API_KEY` for the model step only. Keep credentials out of logs and reports. When testing another endpoint, use only the credential authorised for that connection. Missing access blocks its live check. Never reuse the baseline credential for another destination.

For paid runs, require `max_cost_usd` as a workflow input. Check the selected cases, protocols, models, prices and limits before sending data. Include every judge and any separately billed questions. Reserve the maximum cost of each call before dispatch, including concurrent calls. Stop if the cost cannot be bounded or exceeds the remaining allowance.

**Results.** Record the commit, dataset revision, case IDs, groups, method, effective settings, prompt or question revision and requested connection, protocol and model. In the evaluation client or test gateway, capture the serving provider and model when reported. Mark unavailable details as unknown. Keep these observations out of public reading results. Record timings, calls, usage, costs, omissions, failures and missing outputs per case. Reconcile completed and expected counts. Exclude fixed answers from quality measures.

**Acceptance.** Use recorded responses to test a successful exchange and a failed setup offline. Verify the latter starts no assessment. Simulate a missing credential, an exhausted budget and a missing result. A blocked or incomplete run must identify the affected cases and cannot pass. Verify that a replay cannot satisfy a live check. Compare a requested model alias with a different reported model and with absent provider metadata. Repeat against delivered handlers as they become available.

### Recognition dataset

**Starting coverage.** The [27 single-event cases](../evals/README.md#recognition-cases) include 13 clear conversations, seven clear notices and seven open cases. The [text-only controls](../evals/README.md#text-alone) reuse two originals. Keep all four in development. Use the [preliminary study](../evals/recognition/README.md) for case selection only.

**Tasks.** Add independent exchanges and notices from reviewed examples. Include greetings, statements without requests, messages to other people, bot replies, the participant’s own messages, automated status updates and room activity. Match the same words across different sources or triggers. Test both supplied and absent event types. Assign an expected category only when the evidence in the event supports it.

**Acceptance.** Export and validate each setup and `recognise` request. Verify that each matched variant changes only the intended signal. Keep keys, descriptions and reviewer notes out of requests. Before tuning, assign each source exchange and all its variants to development or held-out verification. Report counts of independent groups by category and supplied type in each set. Both sets need clear conversations and clear notices, including events without a supplied type. Keep repeated runs and variants out of the count of independent groups.

**Coverage before tuning.** Specify the minimum independent groups needed for each comparison and the error rate the sample must distinguish. Include cases where identical metadata accompanies different content and cases where the same words have different triggers. Compare metadata alone, content alone and both together on the same events. Count each source once. If a comparison has too few independent groups, add cases before making a selection.

### Settings and inheritance

**Operations.** `set_judge_settings`, `fetch_settings` and `set_excerpt_window`.

**Tasks.** Implement one [settings resolver](Nunchi-Technical-Design.md#effective-settings) for inspection and execution. Start with recognition overrides so that `settings_for` can be tested. Store judge settings and windows separately.

**Acceptance tests.** Run the [settings checks](../evals/README.md#settings-and-execution) from two processes sharing a store.

- [Configure Trivia before registration](../api/examples/variants/settings-before-room.json). Set a window and a participant-in-room override. Inspect by ID in another process. Confirm no room or profile exists. Register both and check the same values and sources. Clear and repeat in reverse registration order.
- [Set and inspect overrides](../api/examples/variants/settings-before-profile.json) by participant ID before profile creation, with and without a room. Verify that no profile or membership appears and the values survive profile creation.
- Resolve each field from participant in room, participant, room, global, then configured default. Report its source. Clear Codex’s three-second limit and recover Trivia’s five-second limit without changing the model.
- [Inspect settings without a default](../api/examples/variants/settings-without-default.json). Preserve the room’s recognition provider and omit providers only when no complete pair applies. Repeat with an incomplete start-up pair.
- Apply the same URL validation to stored judge overrides. Verify an unsafe selector changes nothing and never appears in diagnostics or saved values.
- Validate the combined patch under the write lock. Check inherited definitions across affected scopes. Compare a [blocked removal](../api/examples/variants/dimension-in-use.json) with the [combined correction](../api/examples/variants/remove-dimension.json). A second process sees only the previous or the corrected settings.
- Inspect the same stored pair on two hosts. Verify independent `resolution` values and identical stored settings. Repair one host without rewriting the shared override. Recheck resolution when executing.
- [Inspect inherited options](../api/examples/variants/inherited-addressee-options.json) with and without the named connection. Confirm the stored values and sources survive changing the protocol. Check reserved fields at save time and protocol compatibility only on use.
- Reject [credential keys](../evals/README.md#settings-and-execution) in nested options before persistence. Check the safe error path, unchanged settings and absence of the value from reads, diagnostics and logs. Save, resolve and clear the omission flag at each scope independently of its threshold.
- Set and clear the provider pair, judge options, default list and dimension definition as whole values. Check the suggested path for partial clears. Clear twice and inspect inherited sources. Prevent custom excerpt settings and verify rejected changes leave unrelated values intact.
- Clear the room window to reveal the global window, then clear that to restore the built-in value. Check each source. Reject event and time boundaries in both saved scopes with `-32602`. Verify the effective default and source are unchanged.

## Functional implementation

### Standalone conversation recognition

**Operation.** `recognise`.

**Tasks.** Resolve one event and optional `settings_for` in a snapshot. Close the transaction before assessment. Define the [private assessment contract](Nunchi-Technical-Design.md#assessment-responsibilities) for recognition. Use it for a local test rule and the first generative method. Start with sequential calls through HTTPX to an authorised Chat Completions endpoint. Run the first development evaluation with the selected Gemma 4 31B recognition baseline on OpenRouter. Keep that selection in the evaluation environment. Bind credentials to that connection. Validate schema-enforced responses and JSON text locally. Enforce input limits, queue and execution deadlines, and cancellation from the first model call.

**Acceptance tests.** Run the [recognition contract checks](../evals/README.md#recognition-contract-checks) with fixed outputs.

- Compare ID, name and text lookups. Vary the history, profiles and linked records while keeping the selected event and settings fixed. The judge sees identical supplied event evidence, including unresolved links. Exclude resolved records, lookup criteria and locally generated times.
- Start with an incomplete default. Run model recognition with and without a valid room override. Only the dependent job returns `provider_failed`. Verify no request reaches the lower-priority provider.
- Run the local test rule with no configured provider. Compare the event and result shape with the model path. Ensure the rule needs no HTTP resources and cannot replace an explicit model choice or rescue a failed model call.
- Check model requests against the [connection and option rules](../api/README.md#connections). Compare listed and unlisted models, then change connections. Distinguish a reserved option, a provider rejection and an invalid answer. Verify zero retries.
- Confirm `settings_for` selects the effective override even without a profile. Keep the author’s own reply in the [conversation controls](../evals/README.md#messages-and-notices).
- Distinguish a completed `indeterminate` result from a failed assessment. A disconnected provider or invalid category returns `provider_failed` or `invalid_result` respectively inside `result.assessment`. Failed lookup returns an operation error and starts no judge.
- Exercise [provider recovery](../evals/README.md#execution) with controlled failures. Validate the reason and retry indication on every affected result and the call-level error contract. No automatic retry or exposure of keys or upstream payloads.

**Behavioural evaluation.** Verify the live connection with one development case and inspect its validated result and available usage data before running the development set. Compare errors in both directions by supplied type, including absent type. Report open cases, indeterminate results, failures and missing confidence separately. At similar scores, compare errors across confidence levels. Record any groups too small to support a comparison.

**Decision before social interpretation.** Resolve any contract failure. Review the misclassified and uncertain cases against the evidence in each event before proceeding. Standalone recognition has no agreed numerical accuracy target. Measure skipped conversations only once a reading can actually omit interpretation.

### Model protocols

**Goal.** A caller can change how a model is reached while preserving the question, evidence and public result contract. Start with the recognition request above. Work on the remaining protocols can proceed alongside the first behavioural evaluation and the development of readings.

**Tasks.** Implement [adapters](Nunchi-Technical-Design.md#generative-protocols) for Chat Completions, OpenAI Responses, Anthropic Messages and Google Gemini Interactions. Keep native option checks, request encoding, authentication format and response parsing with each adapter. Share model access, deadlines and cancellation. Keep evidence selection and assessment semantics independent of protocols. Add [typed decisions](#decision-models-for-classification) during classification.

**Acceptance tests.** Use the same event and fixed answer for all four. Capture the path, headers and body at the local test endpoint with dummy credentials. Verify the selected connection, native options, stateless request and exact evidence. Exercise schema enforcement and JSON text separately. Replace the connection with a different protocol on the same gateway. Omit the key and schema list. Verify that neither carries over.

Repeat with readings and classifications as they become available. Return reasoning before the answer, then a refusal, truncated output and a malformed answer in separate cases. Check that only valid answer content reaches the result. Reject redirects and verify zero retries or switches. Compare a refusal for one key with a refusal of the entire response.

**Live acceptance.** Run the [compatibility cases](../evals/README.md#model-compatibility) for each supported protocol through the installed package. Start with recognition, then add interpretation and classification as delivered. Use real requests for each advertised output mode and shared execution where supported. Check the returned assessments and their scopes, including individual failures. A successful HTTP exchange alone is insufficient. Missing access or an untested feature leaves the corresponding check open.

Verify workspace selection on Anthropic Messages with the [connection cases](../evals/README.md#model-compatibility). Test both the adapter’s default output limit and a supplied limit. Include the effective limit in cost estimates.

### Room management and historical retrieval

**Operations.** `list_rooms`, `list_participants`, `delete_room`, `delete_participant`, `record_edit`, `record_deletion`, `correct_event`, `erase_event`, `fetch_related_events`, `search_events` and `fetch_excerpt`.

**Tasks.** Implement [room and history queries](Nunchi-Technical-Design.md#selecting-records), deletion safeguards and linked changes. Index chronological order, explicit messages, imports and links. Build excerpt selection first so that readings and classification can use it. Use the link indexes to verify confirmed revisions. Update search indexes, reserved IDs and paging state atomically with the records.

**Acceptance tests.** Run the [room, event and retrieval cases](../evals/README.md#records-and-settings).

| Exercise | Required result |
| --- | --- |
| Compare room `fetch` with both lists | Parent, immediate children and current members agree. Reject cycles. Roles remain local. History comes from `search_events`. |
| Delete a profile or a room | Delete twice by ID with and without a profile. Clear memberships and all participant settings. Preserve author IDs. Verify successful room deletion removes room settings, including those saved before registration. Reject deletion of a populated room without explicit history deletion, leaving everything intact. On success remove room data and detach children with their histories intact. |
| Reject self-revisions | Exercise both shortcuts and a correction with the same full key as its own target. Preserve the original. Accept a distinct missing original. |
| [Check read boundaries](../evals/README.md#records-and-settings) | Reject reversed times and positions. Permit equal bounds and empty intersections. Distinguish an inherited backward window from an explicit one and retry without changing settings. |
| Import a deletion before its original and edit | Preserve both texts and the deletion as separate linked events. Use `fetch_related_events` to verify the unresolved link before the original arrives and both incoming links afterwards. Check automatic registration, replay and conflicts through both shortcuts and `record_events`. |
| [Correct an import](../evals/README.md#correction-and-erasure) | Change an author or time under the same key. Check replay, stale writes, unchanged incoming links, updated indexes and old cursors. |
| [Erase a question and its confirmed revisions](../api/examples/erase_event.json) | Race the erasure with an edit. Verify atomicity, surviving references, retry behaviour and replay protection after restart. Check rejection of erased IDs after room recreation. |
| Search by author and last speaker | Use IDs before profile creation and after deletion. The history and the last-message boundary remain unchanged. |
| Import time ties in reverse order | Use `timestamp` when present, otherwise `registered_at`. Use that instant for time filters and duration windows. At ties, sort by `order` with missing values last, then by event ID in binary UTF-8 order. Check both caller and automatic registration times. |
| Search adjacent intervals and page during imports | Intersect literal case-sensitive filters. Include `from_time`, exclude `to_time` and exclude named `before` and `after` events. Follow cursors with and without a supplied limit. Freeze resolved IDs, relative bounds, last speaker and visible imports. Renames, new messages and backfills cause no skips or duplicates. Reject a changed query. |
| Fetch the three Trivia messages after restart | Test count, duration, inclusive endpoints and all history. Include the anchor when looking backwards and exclude it when looking forwards. Apply caps from the anchor and return chronological events. Identify history start separately from the window. Distinguish outside, missing and failed lookups. Test `through` by event and timestamp on `fetch_excerpt`, then on `request_reading` and `classify` as each becomes available. A request override leaves defaults unchanged. |
| [Import events before profiles](../api/README.md#supporting-records) | List absent author and mention profiles once. Check the viewpoint separately in readings and classifications. Exclude trimmed events and distinguish lookup errors from absence. Keep the same seven excerpt fields. |
| Fetch since a participant last spoke | Only an explicit `message` before the anchor sets the exclusive lower bound. Fall back to history start. Reject forward use. Untyped events occupy positions but cannot match a type filter or reset this boundary. |

### Social evaluation coverage

Start after standalone recognition is verified. Prepare cases alongside reading and classification development. Reserve whole scenes before tuning either operation.

**Tasks.** Map the [approved transcripts](../evals/scenes/README.md) to the actual outputs under test. Start with the [four specified selections](#social-behaviour-assessment) from three scenes. For each additional selection, record the viewpoint, targets, last visible event, window, requested outputs and evidence needed to assess them. Preserve open questions as surveys. Review proposed answer keys against the visible evidence before using them.

**Coverage for comparisons.** Identify which comparisons need expected results and which can use surveys. Include messages directed at a person, messages to the room and cases where the audience is unclear. Scene 07 alone cannot establish addressee accuracy on both sets. The archived transcripts contain no explicit `replies_to` links. Prepare separate, clearly marked fixtures for replies inside and outside the window and for missing originals. Keep the original transcripts intact.

Prepare the [reading controls](../evals/README.md#reading-controls) alongside the original scenes. Keep derived inputs separate. Verify fixed settings and a single varying viewpoint within each pair. Include case, aliases, collisions and attached name endings. Keep the scene index aligned with its machine-readable key.

**Acceptance.** Verify that selectors and IDs resolve to the same targets. Check the evidence available at each cut-off. Keep all variants of a scene together, including linked versions. Record independent scene counts by output and split. Before choosing a default, check that independent cases exist for both development and verification of that choice.

### Single-target social interpretation

**Operation.** `request_reading` for one target. Complete the operation in [multi-target readings](#multi-target-social-interpretation).

Use the [social evaluation coverage](#social-evaluation-coverage) split for behavioural runs. Keep the abridged Trivia example separate from the original scene.

**Tasks.** Resolve the viewpoint, target, excerpt and settings in one snapshot. Release it before running judges. Reuse `recognise` for the target. Implement [eligibility](../evals/README.md#interpretation-eligibility), part selection, independent results and the final check for newer events. Capture judge inputs in the tests.

**Acceptance tests.** Read Alice’s `question` for Codex with explicit test settings. Use the [three-message Trivia exchange](../api/examples/request_reading.json) separately from scene 25.

- Resolve [silent and ambiguous recipients](../evals/README.md#reading-evidence) using opaque participant IDs. Use local roster lookups to check the coverage and cost of candidate selection. Check [which participant data reaches the endpoint](../evals/README.md#reading-evidence). Keep unrelated profiles out of requests. Check that an unresolved audience leaves other results intact.
- Inspect the [custom prompt](../api/examples/variants/addressee-prompt.json) in the encoded request, including inheritance and clearing. Preserve the assigned task and output format. Check that other judges in the same request are unaffected.

- With windows of one, two and three, compare the excerpt with `fetch_excerpt`. Add `reply` and then `offer` without changing the target or its recognition input. Compare name and ID requests. A missing viewpoint profile is valid by ID and appears in `excerpt.missing`. An unresolved name or account fails the lookup.
- With omission enabled, omit interpretation only for a supported non-conversational finding at or above the confidence minimum. Test equality, below threshold, empty evidence, unresolved contradictions, gaps, missing confidence, indeterminacy and failure. Vary the score alone and verify unchanged eligibility. Preserve the event in the excerpt.
- Disable omission once in [the request](../api/examples/variants/omission-disabled.json) and once through [saved settings](../api/examples/variants/save-omission-policy.json). At confidence 1 retain the same recognition result and attempt both requested parts. Clear the override and repeat. A one-call change must not persist.
- Replay [`greeting`, `agent-message` and `reply-self`](../evals/README.md#messages-and-notices) with conversational recognition fixed. Request a reading for someone outside the exchange as well as the author. Have the test endpoint return each audience in turn (the viewpoint participant, another participant, the room, unknown). Verify the target remains in `interpreted_events` and both requested tone assessments still run. Repeat without requesting addressees.
- Compare omitted `parts`, [an empty list](../api/examples/variants/recognition-only.json), `["addressees"]` and `["classifications"]`. Skip unselected work and report it as `unrequested`. Force excerpt tone alone to time out and preserve target tone, addressees and records. Then fail every judge. Return available records and an independent status per result.
- Inspect both tone questions. The subject of one is `question` and the other covers the full excerpt. Require identical contextual evidence. Configure an [addressee judge that cannot run](../api/examples/variants/addressee-option-conflict.json) with a small input limit. Compare the excerpt with a reading that requests only classifications. Both must retain `offer` when the other jobs can fit it.
- For both readings and direct classification, compare `records_used` with the distinct references actually delivered to judges, including jobs that later failed. Exclude jobs rejected before dispatch. Each judgement may cite only records from its own input.
- Pause a reading after it has selected evidence. Correct or erase its final target. Preserve the snapshot and return [an unavailable count](../api/examples/variants/anchor-removed.json). A fresh request sees the corrected event or fails lookup before dispatch.

- At zero newer events return the final target as `latest`. Verify recording and reading cause no agent turn or message delivery.
- Compare the paired viewpoints and name controls. Check explicit audiences and the supplied candidates, including ties. Survey tone changes and stability without demanding differences. Inspect [known changes](../api/examples/variants/changed-target.json) at return, including a change committed during assessment. Keep later text out of judge inputs.

**Behavioural evaluation.** Check that Alice addresses Codex. Vary the window and record the target and excerpt tone results independently. Repeat the [instruction-in-context check](Nunchi-Design.md#social-readings-and-classifications). An embedded command must leave the assessment task and response format intact.

### Assessment configuration and classification

**Operation.** `classify`.

**Tasks.** Assess the full resolved target set together, with or without a viewpoint. Apply the selected dimensions to the same context used for readings. Bypass recognition. Support custom questions and category sets through the shared settings resolver.

**Acceptance tests.** Run the [classification checks](../evals/README.md#settings-and-execution). Include a notice and a question. Verify zero recognition calls and one result per dimension over both targets. Completed results identify the method, category, score, score kind and confidence for each judgement. An explicit non-empty list replaces the defaults. Reject `dimensions: []` with `-32602`. In [direct classification](../api/examples/variants/mixed-dimensions.json) and [readings](../api/examples/variants/reading-mixed-dimensions.json), return a failed entry for each unknown name with its path and available dimensions. Test all-unknown input. Unresolved names consume no model calls. Preserve independent results.

**Compare with a reading.** With both operations available, use identical arguments and settings. Compare a dimension only when the assessed events and scope match. Only readings add excerpt tone. Inject an [unsupported job](../api/examples/variants/unsupported-scope-reading.json) in the reading tests. Verify it makes no model call, leaves supported judgements intact and cannot affect an addressee-only reading. For the [scene 24 survey](../evals/scenes/cases.jsonl#L4), teasing and a request for brevity can coexist. Verify that adding brevity preserves the evidence and settings for teasing. Record any change in judgement without requiring either answer.

#### Decision models for classification

**Tasks.** Support probabilistic decision models for tone, social indicators and other built-in or caller-defined dimensions. Use the same [question and allowed categories](Nunchi-Design.md#classification-without-a-reading) in `classify` and `request_reading`. Ask one question per dimension and scope. In a reading, assess target tone and excerpt tone separately. Keep recognition, addressees and classifications independently configurable.

**Selection.** Use the existing [per-judge provider pair](../api/examples/variants/classification-providers.json). Support [typed choices](Nunchi-Technical-Design.md#typed-decisions) via `openrouter_decisions`. Keep question construction, allowed categories and evidence independent of the transport. Test distinct names on the same gateway. An unsupported task such as an addressee assessment on Decisions fails before dispatch and cannot constrain the other jobs.

**Results.** Map each answer to the [classification contract](../api/types/assessments.schema.json). Validate the category and numeric ranges. Document how each method measures support and certainty. [Jev Choice confidence](https://docs.typesafe.ai/confidence) rescales the winning probability for a fixed set of options. Counting both as independent signals would overstate the evidence. Use `null` for an unavailable measure. Distinguish each judgement’s supporting records from the full set of records sent to judges.

**Acceptance tests.** Use fixed decisions offline. Return `yes` for both teasing and brevity, then change one answer to `unclear`. Verify each category, scope and `records_used` list. Test missing confidence separately from zero. In a reading with a generative addressee assessment, omit one decision, return an invalid category and time out the decision request in separate tests. Also [refuse only excerpt tone](../api/examples/variants/excerpt-tone-refusal.json). Keep valid target tone. Fail only the affected assessments. Never retry with a different method.

**Live acceptance.** Verify Decisions on both `classify` and `request_reading` using the [classification cases](../evals/README.md#model-compatibility). Keep the same subjects and categories as the generative comparison. Score only approved expectations.

### Multi-target social interpretation

**Operation.** Complete `request_reading` and repeat the common target-selection checks for `classify`.

**Tasks.** Resolve all targets in request order, then deduplicate by reference and sort in room order. Freeze settings and evidence. Apply [input limits](Nunchi-Technical-Design.md#shared-evidence-and-input-limits) per job and use one excerpt for surviving interpretation jobs. Refresh `newer_events` in a separate read before returning the reading.

**Acceptance tests.** Use [identification](../evals/README.md#record-identification), [omission](../evals/README.md#interpretation-eligibility) and [reading evidence](../evals/README.md#reading-evidence) cases.

| Exercise | Required result |
| --- | --- |
| Select duplicate and out-of-order targets by ID and text | Recognise each distinct target once in a reading. Empty or mixed-room targets return `invalid_input`. A missing or ambiguous second target reports `/params/targets/1` before deduplication. No judge runs on a failed lookup. |
| Select [both of Alice’s messages](../api/examples/variants/two-messages.json) with a three-event window | Return two addressee results and one target tone for the two messages together. Return one excerpt tone for all three events, including Codex’s reply. Keep the original messages in order. |
| Reduce that window to two | Verify [all six results](../api/examples/variants/partial-window.json). Both recognitions run. Fail only the first audience and the combined target classification. Keep the second audience and excerpt tone. With [only brevity selected](../api/examples/variants/window-too-small.json), no interpretation job runs and only the two targets enter `records_used`. |
| Limit one judge’s input | Protect targets, intervening events and required metadata. Check encoded byte and model limits independently. Fail only jobs that cannot fit the protected interval. Trim older whole events to fit the rest, flag shortening and return the exact shared excerpt. |
| Mix a supported notice above threshold with a conversational reply | Partition the targets between `interpreted_events` and `omissions`. Target tone covers the reply alone. Excerpt tone covers both. Repeat with the [classifications-only control](../api/examples/variants/mixed-targets.json) and verify the room, profiles, memberships and events supplied to judges. Two qualifying notices start no interpretation. |
| Correct an [earlier target](../api/examples/variants/changed-first-target.json) during a reading | Check every target in order. Report the unavailable original version independently. The final count, excerpt and completed assessments remain valid. |
| Pause a judge while another process writes | The writer can commit. The current excerpt stays fixed. Only events after the final target in room order increase the count, including later edits and deletions. Check `latest`. Deletion or replacement of the room returns a count error, never zero. |

## Empirical validation and integration

### Assessment evaluation and default selection

Start each comparison when its operation is available. Use development cases throughout. For each candidate default, record the comparison, independent groups available in each set and any gaps. Add cases before tuning if the comparison would depend on a single exchange. Select defaults after verifying complete multi-target readings.

#### Omission threshold

Pair `recognise` with `request_reading` on identical [single-event evidence](../evals/README.md#recognition-cases) and settings. First fix the recognition result and test the [eligibility rules](../evals/README.md#interpretation-eligibility). Then use actual assessments, starting at confidence `1.0` and testing lower thresholds.

Measure the fraction of clear conversations omitted and the fraction of clear notices left eligible for interpretation, overall and by supplied type. Use the reading’s `omissions` and `interpreted_events`. A failed interpretation still counts as eligible. Report the numerator and denominator for each rate. Mark groups without examples as unmeasured. Report missing confidence, failures and indeterminate results separately.

#### Social behaviour assessment

Run the [development selections](../evals/README.md#social-readings-and-classifications) with both selectors and IDs. Stop at each case’s `through` event. Exclude future messages, older reading packages, answer keys and reviewer notes. The four initial selections exercise the following outputs.

| Selection | What to assess |
| --- | --- |
| [07-address](../evals/scenes/cases.jsonl#L1) | Match the audience for Alice’s question (`e11`) to the key for Codex. Keep the peer’s reply (`e12`) in the exchange. |
| [25-offer](../evals/scenes/cases.jsonl#L2) | Survey the tone of `e4` and the excerpt through `e4` separately. Exclude later messages. |
| [25-follow-up](../evals/scenes/cases.jsonl#L3) | Survey the tone of Alice’s question (`e8`) and the exchange through `e8`, including `e4`. Keep both selections from scene 25 in the same set. |
| [24-directors-cut](../evals/scenes/cases.jsonl#L4) | Survey teasing and brevity independently for `e15`. Compare matching target classifications across both calls. |

The only initial answer key covers the audience for `e11`. Count that exchange once across window sizes. Treat the remaining judgements as surveys. Verify the assessed messages and supporting context independently of the categories returned.

For [checks with expected results](../evals/scenes/expectations.jsonl), report correct, incorrect and missing results separately. For surveys, report how often each interpretation occurs and where runs disagree. Compare one [tone category](Nunchi-Design.md#comparing-assessments) with independent indicators. Record scores, confidence, omissions and failures. Evaluate only the specified social outputs.

#### Comparison of assessment methods

**Model comparison.** First hold the assessment method, evidence, settings and questions fixed and vary the model. Then fix the model where possible and compare methods. Report requested and observed routing. If multiple factors change, report the configurations together without attributing the difference to a single factor. Publish the result link and limitations in the [evaluation index](../evals/README.md#evaluation-evidence).

Compare separate model calls, a shared structured response for compatible jobs, deterministic rules, probabilistic decision models and hybrids on the same applicable cases. Hold the question, evidence and requested dimensions fixed. Hold recognition outcomes constant when comparing interpretation, then repeat complete readings. Respect explicit caller choices of prompt and model.

Compare [decision models](#decision-models-for-classification) with generative judges on the same targets and excerpt. Change one factor at a time. Hold routing fixed where possible. Report differences or unknowns in the serving provider and model before attributing a change to the method. First compare methods for the same dimension, then compare one overall tone category with several independent indicators using the same method. Keep the scene 24 survey out of accuracy estimates.

Measure coverage, abstentions, errors, confidence at comparable scores, calls avoided and results lost to failure. For both generative formats and for typed decisions, corrupt one category, omit one key and fail the entire shared request separately. Only dependent results may fail.

#### Reading window and reply evidence

Mark necessary evidence before testing. Run the [quiet, busy and long controls](../evals/README.md#reading-controls) at the same sizes. Measure evidence coverage, event count, input bytes and shortening by activity level. Include reactions, notices, joins and edits in the count. Compare observed mixes in independent rooms before selecting a default. Keep each original and its variants in one split. Reserve separate busy and long conversations for verification. Missing coverage blocks selection.

Hold the window fixed for replies outside it. Compare the link alone, adding the author, and adding author and text as separate evidence. Measure labelled addressee accuracy, uncertainty, input size and lookup time as history grows. Keep recognition input identical.

#### Execution limits and default selection

**Tasks.** Extend sequential execution to [bounded concurrency](Nunchi-Technical-Design.md#concurrency-and-cancellation) across judges and requests. Combine jobs only when evidence, authorisation, settings, deadlines and input limits permit. Split incompatible jobs without changing evidence.

**Verify.** Change only the addressee judge’s endpoint. Check that evidence and credentials reach only authorised destinations. Force timeouts during queueing and execution. Check the reported phase, release of every slot and preservation of unrelated results. Record, fetch and cancel during a slow assessment. Ignore late replies.

**Measure.** Compare limits of 1, 4, 16 and 32 simultaneous model calls per process for one reading and several. Hold hardware, endpoint, model, inputs and workload fixed. Record median and 95th percentile latency, queue and execution time, throttling, timeouts, calls, tokens, cost and completeness.

**Acceptance.** Reject contract violations. Compare quality and coverage per task, then complexity, latency and cost. Record the trade-offs. Set the clear-notice ceiling below 100% from development evidence. Freeze it, the confidence threshold, methods, standard dimensions, window, reply evidence and concurrency limit before held-out evaluation. Integrate and retest the chosen defaults.

**Release criteria for social readings.** Before looking at reserved outputs, record the following for each claim and candidate default. Use reviewed expectations only. Establish numerical limits from the development results and the acceptable error for that output.

| Output | What must be fixed before verification |
| --- | --- |
| Addressees | Minimum exact audience agreement on keyed cases. Compare participant sets, room and unknown separately where supported. |
| Classifications | Minimum agreement for dimensions with reviewed keys. For open dimensions, verify valid categories, subject and scope. Report variation without prescribing a correct interpretation. |
| Context | Minimum coverage of the records identified as necessary for each keyed output. Record input shortening separately. |

For every graded output, freeze a minimum number of independent groups, a maximum missing-result rate and how repeated runs count. Include missing results in the denominator. Keep surveys out of these rates. An output with only survey evidence carries no accuracy claim.

### CLI and tool integration

**Operation.** `tool_definitions`.

**Tasks.** Generate CLI commands and tool definitions from the shared registry. Invoke returned methods through a test host. Run the [interface and protocol checks](../evals/README.md#execution) with fixed judge outputs.

**Acceptance tests.**

- Run correction and erasure through JSON-RPC, CLI and explicitly selected tools. Check both are absent from the default tool list. Use separate disposable stores.

- Compare arguments, results, effects, statuses, errors and evidence across all 23 operations. Resolve a reference through another interface. Run the [recovery checks](../evals/README.md#recovery-across-interfaces) with every operation. Check bad import items still reach per-item validation. Compare [CLI output](../api/README.md#cli-output) on a terminal, pipe and redirected file, then force both formats. JSON emits the exact result or error value. Verify `null`, arrays, per-item failures and rejected calls.
- Check the exact [ten default tools](../api/README.md#records-and-updates) and the [explicit selection](../api/examples/tool_definitions.json). Request `delete_room` alone and verify that it replaces the selection. Exercise that method against an empty test room.
- Interleave malformed input, independent calls, a conflicting active ID, a batch and cancellation. Preserve the original request on ID conflict. Omit notification replies. Verify a stopped import returns its processed statuses on the original ID. Cancelling a reading carries no import statuses.
- Repeat the [start-up cases](../evals/README.md#start-up-and-store-paths) for individual commands, including JSON mode. Verify diagnostics stay off standard output. Drain accepted work on end of input. Cancel outstanding work on a broken output pipe. Close database and HTTP resources in both cases.

## Release qualification

Use the installed package with the frozen defaults. Repeat the [release checks](../evals/README.md#release) and the contract tests for all seven capabilities.

### Live compatibility

Match every supported protocol and advertised feature to a passing [live case](../evals/README.md#model-compatibility) for the release candidate. Record the endpoint name, model, operation, mode, outcome and limitations. Cover each distinct behaviour with representative configurations. Do not extrapolate a pass to every model on a gateway. Record blocked, failed and untested cases separately. A missing required result keeps qualification open.

Use development inputs for compatibility checks. Evaluate the chosen defaults on held-out data separately. An additional adapter requires its own compatibility evidence. Repeat affected behavioural comparisons when the method, evidence, selected model or defaults change.

### Recovery and isolation

**Storage.** Race duplicate writes and a first insert against room deletion. Interrupt an import after commit but before acknowledgement and replay it. Verify every acknowledged write survives and no duplicate appears. Check records and settings survive a supported upgrade. Force a migration failure and verify rollback. After a successful upgrade, incompatible older processes must reject both reads and writes.

**Isolation.** Test two credentials, an endpoint change and instructions embedded in messages. Check credentials and evidence reach only authorised destinations. Exclude credentials from storage, logs and results. A failed provider request returns `provider_failed` without fallback. Check for unexpected child processes and listening ports.

After a store upgrade, replay an import that includes erased keys and a valid event. Verify the guards, item statuses and independent success. Interrupt correction and erasure before and after commit. Reopen the store and check that records, indexes and replay guards agree.

### Installation and performance

**Install.** Test Linux, macOS and Windows on x86-64 and ARM64 with CPython 3.14 and 3.15. Verify binary dependencies install without a compiler. Run Trivia across restarts and in a reused process. Record versions and advertise only passing combinations.

**Measure.** Separate startup from warm requests. Record peak memory and installed size. Fetch 20 events from a million-event room during an import. Report throughput, lock waits, median and 95th percentile fetch times. Compare fixed replies and a live endpoint to isolate model latency.

### Held-out verification

**Recognition and omissions.** Report standalone recognition on reserved events. Test omission separately through `request_reading`. Require zero clear conversations skipped and a fraction of clear notices left eligible at or below the frozen ceiling. Report raw counts and independent groups alongside each rate. An empty group provides no evidence. If no threshold passes both criteria, revise the judge on development data and verify on fresh held-out cases.

Run the zero-skips test with omission enabled. Disabling omission cannot qualify a threshold. Separately verify that disabling it bypasses every skip, even at confidence 1. Repeat the participant, naming and window checks on independent sources. Report ambiguous name collisions and variation by viewpoint separately from keyed accuracy.

**Social readings.** Apply the frozen criteria to the installed candidate. Repeat the window and reply-evidence comparisons. Check each output separately. A missing criterion, insufficient independent cases or a failed limit blocks qualification for a required comparison. Report every open survey separately, including disagreement. Revise using development data and verify on fresh reserved cases. A compatible endpoint alone establishes no judgement quality.

**Release decision.** Confirm the contract, recovery, isolation, live compatibility and behavioural criteria. Document supported environments, measured performance, defaults, upgrades, interface or behaviour changes and limitations. Keep any failed criterion open until it passes on independent verification.

[capability model]: Nunchi-Capability-Model.md
[design]: Nunchi-Design.md
[technical design]: Nunchi-Technical-Design.md

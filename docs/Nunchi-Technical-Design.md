# Nunchi technical design

Nunchi provides social readings of shared conversations. The caller supplies events and names the participant. Nunchi returns original messages and structured assessments. The caller interprets their combined significance, owns the messaging connection and decides how to act. Nunchi runs no agent and schedules no turns.

Integrations with caller applications are **out of scope**. These include MCP bridges, agent plugins and agent runners.

**Architecture.** A Python process exposes 23 operations through JSON-RPC 2.0 over standard input and output. The host can reuse the process across requests. Local SQLite holds history and settings.

A reading returns separate results for the questions the caller asks. Nunchi can answer them locally, send separate model requests or combine compatible assessments in one request. The result contract is the same in each case.

## How an application uses Nunchi

A caller in any language can launch the executable and exchange JSON. For a persistent session, start `nunchi rpc` and keep its input open. The example follows one application from recording messages to using a reading.

| Step | Application | Nunchi |
| --- | --- | --- |
| Start | Launch the process with a store and approved endpoint configuration. | Read local settings. Open the store on first use. |
| Set up | Create the room and identify participants. | Return records with stable IDs. |
| Record | Send three events with `record_events`. | Commit each event independently and return three statuses. |
| Read | After confirming the writes, send `request_reading` for Alice’s question. | Select evidence, run the judges and return a reading. |
| Continue | Send further calls and match replies by ID. | Reuse the store and HTTP connections. Keep separate requests independent. |
| Finish | Close standard input after the last request. | Finish accepted work, flush replies, release resources and exit. |

No native language binding is required. The public contract consists of the method names, JSON schemas, effects and errors. The Python modules behind them are private.

## Architecture at a glance

| Decision | Why it matters |
| --- | --- |
| One operation registry | The protocol, commands and tool definitions share the same names, input rules, effects and results. |
| SQLite on a local filesystem | Separate processes on the same machine can share history without a database service. Writes take turns. |
| One snapshot per reading | Later arrivals can change the count of newer events without changing what the judges saw. |
| Independent assessment results | If excerpt tone times out, the caller still receives target tone and any other completed parts. |

A recorded message is immediately available to subsequent requests against the same store. Recording alone never invokes a model.

## From request to reading

Alice offers to host the first round of a trivia night. Codex replies “Trivia night sounds great!” Later, Alice asks “Codex, are you hosting the first round then? What time?” The application requests a reading of Alice’s question for Codex.

Nunchi takes two short reads of the room. The first fixes the evidence and settings. The second counts events after the last target just before returning the result. Between those reads, another caller can record a message without waiting for any judge to finish.

```mermaid
sequenceDiagram
    participant C as Caller
    participant R as Reading
    participant S as SQLite
    participant J as Judges
    C->>R: Read for Codex
    Note over R,S: Read transaction
    R->>S: Load evidence and settings
    S-->>R: Snapshot
    Note over R,J: No open transaction
    R->>J: Recognise Alice’s question
    J-->>R: Conversational
    R->>J: Interpret with the shared excerpt
    J-->>R: Results or errors by part
    Note over R,S: Fresh read transaction
    R->>S: Check targets and later events
    S-->>R: Changes, count and latest reference
    R-->>C: Reading package
```

The caller receives the three messages in order. The reading identifies Codex as the likely addressee and reports tone separately for the question and the three-message exchange. Each assessment has its own status.

## One implementation of each operation

Use one `asyncio` event loop per process. A reader decodes lines. At admission the dispatcher validates the call and captures its process configuration. A single writer serialises complete responses. Continue reading while model requests run so independent calls and cancellation can proceed.

Register each operation with its name, request and result types, effects and handler. Check strict [Pydantic v2](https://pypi.org/project/pydantic/2.14.0/) models against the [request and response schemas](../api/README.md) for all 23 operations. Derive tool descriptions and command help from the same contracts. Version the wire contract independently of the store.

Room manages records. Settings resolves overrides. Social reading coordinates assessments and assembles results. Only storage workers access SQLite. Only the model access code sends requests to model endpoints.

| Entry point | How the caller uses it |
| --- | --- |
| JSON-RPC | Start `nunchi rpc`. Send UTF-8 requests, one JSON value per line. Match replies to outstanding IDs. Diagnostics use standard error. |
| Command line | Invoke `nunchi <operation>` with JSON params on standard input. Use `--format text` or `--format json`. Default to text on a terminal and JSON on a pipe or redirect. |
| Tools | Ask `tool_definitions` for schemas. Register selected definitions in the host. Send tool arguments to the matching JSON-RPC method. |

The command exits after the operation. [JSON output](../api/README.md#cli-output) is the bare result or error followed by a newline. A result exits zero, even for `null`, failed writes within a batch or failed judges. A rejected call exits non-zero. Keep diagnostics on standard error.

Use a kind tag and string IDs for references in JSON. A caller can copy this reference from a tool result into a command line request for `fetch` against the same store.

```json
{
  "kind": "event",
  "room_id": "Trivia",
  "event_id": "question"
}
```

An explicit selection replaces the default list of retrieval, inspection and assessment tools. Only the host registers and invokes the tools. Nunchi returns serialisable definitions. Exclude `correct_event` and `erase_event` from the default tool set. Require exact keys on every interface.

Validate the request before dispatch. For `record_events`, validate the room argument and non-empty array first. For JSON inputs, decode the individual records only after this check. Apply the same rule to the tool’s input schema. Otherwise one malformed event could prevent the entire batch from reaching the handler. Enforce state-dependent rules inside the operation using the same snapshot or write lock as the action. Return the smallest documented failure before changing state or sending evidence.

For `-32602` (shape) and `1001` (domain), return a [stable reason and JSON Pointer](../api/README.md#recovering-from-errors) with a safe correction. Use `invalid_input` for a well-formed request that breaks a domain rule, such as an empty target list. A missing event ID inside a valid import fails only that item. Preserve submission order and include a safe error message with every failure.

## Storage and writes

Open the configured store with [APSW](https://pypi.org/project/apsw/), on first use. Use the [platform default path](../api/README.md#start-up-and-store-paths) when no path is supplied. Enable foreign keys, write-ahead logging (WAL), full synchronisation and a bounded lock wait. Keep the store on a local filesystem shared by processes on [one machine](https://www.sqlite.org/wal.html).

Use a bounded pool of worker threads with one connection per worker. Start by testing one writer and two readers per store per process. A worker completes a whole transaction before accepting its next job. SQLite serialises writers across processes. No judge holds a transaction open.

Check the SQLite version actually loaded by APSW before opening a store for shared writes. Require a release with the [WAL reset fix](https://www.sqlite.org/releaselog/3_51_3.html) or a verified backport. Reject an unsupported build with `storage_unavailable`. Include the SQLite version in release tests.

| Stored data | Keys and constraints |
| --- | --- |
| Rooms and participants | Separate tables keyed by the room ID or participant ID supplied by the caller. Store name, platform, server name and ID, and channel ID as optional room fields. Keep the parent reference separate. Memberships use the pair of room and participant IDs. Store extensible metadata as JSON. |
| Events | Key by room and event ID. Preserve supplied fields, including optional type and times. Track whether registration time was assigned locally. Index room order and explicit messages by author. Keep a monotonic import sequence for paging. |
| Event changes | Store a version per live event and a history revision per room. Reserve erased room and event ID pairs in a separate store-wide table. Keep no payload or content hash there. |
| Links | Store one row per supplied link with its source event, position, relation and target key. Index both directions. Enforce a foreign key only on the source so that a target may arrive later. |
| Settings | Store overrides by scope, judge and field. Use an explicit scope key for global, room, participant and participant-in-room values. Key window overrides by room ID or global scope. Neither settings table requires a room or participant row. |

### Recording the exchange

Create the Trivia room with `set_room` and record Alice and Codex with `set_participant`. Give the messages the IDs `offer`, `reply` and `question`. Submit all three event records to `record_events` for Trivia. The operation runs one transaction per event in submission order.

Validate the envelope before storage access. If the initial open or compatibility check fails, return `1004 storage_unavailable` for the call. After admission, keep the same store throughout the import.

Capture one registration instant per batch. Validate each item, then use `BEGIN IMMEDIATE` to lock before reading. Check the destination room inside that transaction. Check for erased keys before accepting any write, including delayed revisions. On a new key, use the batch instant for `registered_at` only if both times are absent. Insert the event and links. Commit before reporting `recorded`. Roll back failures individually and continue. Report `invalid_input` for malformed events, `not_found` for a missing room and `storage_unavailable` for a transaction failure. Use `events[i]` for the failed part, counting from zero.

Compare all supplied fields with the current committed event. Reuse a locally assigned `registered_at` on an untimed retry. Compare instants, exact text, objects by field and lists in order. Omitted lists count as empty. Exclude incoming links and import sequence. Equal events return `already_present`. Any difference, including a newly supplied type, returns `id_conflict`.

`record_edit` and `record_deletion` construct ordinary events with their own IDs, optional actors and times and links to the original. They use the same writer as imports. A deletion can arrive first. Its link resolves as soon as the original arrives. An author ID likewise survives a missing or deleted profile. `fetch_related_events` searches both link indexes, filters by relation and reports missing keys separately from failed lookups. Use the same link check for both shortcuts, imports and `correct_event`. Reject `edits` or `deletes` when the source and target keys match, even if the original is absent. Report `self_revision` at the supplied event ID or offending link target.

### Correcting and erasing events

Use one write transaction for each [administrative operation](../api/README.md#correcting-and-erasing-events). Validate shape before storage access. Compare and change under the same write lock. Roll back on failure. Where cancellation races commit, report a committed result and allow a safe retry.

**Correction.** Reject changed keys before lookup. Compare the complete stored event with `replacement` first, then `expected`, using replay equality. An exact replacement is a no-op. A mismatch against both means `event_changed`. No record means `not_found`. Keep the original import sequence. Replace the payload and outgoing links together, maintaining chronology, author, message and search indexes. Preserve the local registration flag only for an unchanged, locally assigned time.

**Erasure.** Look up the exact key. A previously erased key returns `already_erased` without touching further records. A never-recorded key returns `not_found`. Walk incoming `edits` edges from the target with a visited set. Compare all other reached keys against `revisions` as a set of full references, including room IDs. Reject any mismatch before deleting anything.

Remove the confirmed event rows, their outgoing links and derived index entries. Retain incoming links from surviving records. Insert the reserved keys in the same transaction. Keep these keys across room recreation, restarts and migrations. They are invisible to reads and assessments.

**Replay protection.** For a reserved event key or an `edits` target with a reserved key, return `invalid_input` with reason `event_erased`. For imports report the item and offending `event_id` or link target. For `record_edit` point to `/params/original` when the original was erased. Reject a replacement linking a new revision to an erased original. Independent replies, quotes and deletion notices may still reference missing events.

**Read consistency.** Increment the history revision of each changed room once per transaction. Change the version of a corrected event. A no-op or failure changes neither. Readers keep their original snapshot. New reads exclude removed records. Erasure covers the live store and its indexes. It makes no claim about prior exports, SQLite file remnants, backups or calls already in flight.

## Concurrent changes and upgrades

**Atomic changes.** Read current state, validate and write the complete patch under one write lock. Check the proposed parent exists and walk its ancestors to prevent cycles. Check all rooms in membership additions and updates. If one is missing, return `not_found` before changing the profile. Removing an absent membership has no effect.

**Patch paths.** Compare literal path segments within each record or membership. Merge metadata objects at their leaves. A list or `null` is a single value. Reject a set and clear at identical paths or where one contains the other. Reject traversal through a non-object. Clearing a missing path has no effect. Protect record and membership keys. Follow the [field rules](../api/README.md#updating-rooms-and-participants). Concurrent patches to separate fields survive. The last commit wins on a shared field.

**Room deletion.** For `delete_room`, check for history under the lock. If the room contains events and the caller has not explicitly requested history deletion, return `invalid_input` without changing anything. On success, detach direct children and remove the room, its history, memberships and scoped settings atomically. An event committed first blocks unconfirmed deletion. A later write to the deleted room fails with `not_found`.

**Participant deletion.** Delete memberships and all participant overrides by ID in the same transaction as the optional profile. Zero matches succeed. Keep historical authorship. The caller must never reuse a deleted participant ID. Join and departure events never update membership.

**Upgrades.** Check the schema version inside each read and write transaction, before data access. A mismatch in an already open process returns `storage_unavailable` with the incompatible version. On open, migrate supported older stores under a write lock. Recheck the version after acquiring the lock, run ordered migrations and integrity checks, then commit. Roll back failures. Refuse newer unsupported schemas without modification.

## Four calls about Alice’s question

The target is Alice’s question. The calls that need context use a window of three events. Each operation can run independently.

| Operation | Execution for the trivia exchange |
| --- | --- |
| `fetch_excerpt` | Locate the question and scan backwards for three events. Return the offer, reply and question in order. No judge runs. |
| `recognise` | Assess Alice’s question in isolation. Include any trigger and links without following the links. |
| `classify` | Give the tone judge all three messages and assess the question. Skip recognition, even if the target is a notice. |
| `request_reading` | Recognise the question. For a conversational result with default settings, assess the addressee, target tone and excerpt tone for Codex. Check each target for changes and refresh later activity. |

After all three writes succeed, send the following request as one line. The example is expanded for readability.

```json
{
  "jsonrpc": "2.0",
  "id": "req-8",
  "method": "request_reading",
  "params": {
    "participant": "Codex",
    "targets": [{
      "kind": "event",
      "room_id": "Trivia",
      "event_id": "question"
    }],
    "window": 3
  }
}
```

The reply carries ID `"req-8"`. The result identifies `question` as the sole target. It includes `offer`, `reply` and `question` as evidence. A timed-out excerpt tone assessment appears inside that result. A missing target fails the operation with `not_found`.

## Selecting records

Assign each new room a generation ID. Order by `timestamp` or, if absent, `registered_at`. Compare RFC 3339 instants in UTC with explicit offsets and up to microsecond precision. At ties compare supplied integer `order` first, missing last, then event ID in binary UTF-8 order. Event bounds use the full key. Time bounds and durations use the same instant alone.

Resolve the room, participant selectors and events in one transaction. For author filters, last speaker, viewpoints and settings, read a supplied ID directly. Only names, accounts and profile retrieval require a profile. Apply [all supplied criteria](../api/README.md#identifying-records) before selecting a latest event. Anchor relative time to request start. Pass resolved IDs to the operation. Apply all search filters together. Match text literally. Exclude the named `before` and `after` events. On page one, resolve both bounds, including “since last spoke”, and capture the highest committed import sequence for the room in that same read. Reject `from_time` later than `to_time` after UTC conversion, also in selectors. Reject `after` later than `before` in room order. Return `1001 reversed_range` at the upper bound. Equal bounds or non-intersecting valid filters yield an empty range.

Return an opaque cursor only if another page exists. Bind it to the store, room generation and history revision, normalised filters, resolved IDs and bounds, import sequence ceiling and last returned key. Reject a changed query with `cursor_mismatch` at `/params/cursor`. For the same query and room generation, a changed history revision returns `1001 history_changed` at `/params/cursor`. Normal imports leave the revision alone. Validate bindings on continuation. Resume strictly after that key without resolving names, relative times or “last spoke” again. Exclude later imports even if their timestamps fall inside the range. A new search includes them.

Resolve `through` only on individual reads. Reject it in `set_excerpt_window` during parameter validation. Scan backwards including the anchor or forwards strictly after it. Apply the count, duration, inclusive endpoint or whole-history rule. Cap the result from the anchor outwards. Reverse a backwards scan before returning it. For “since last spoke”, find the named participant’s latest explicit `message` before the anchor and use it as an exclusive lower bound. Use the start of history if none exists. Reject this rule for forward excerpts. For `incompatible_window` include `window_source`. Point to `/params/window/rule` for an explicit rule and `/params/direction` for a saved rule. Suggest an explicit count. Leave the saved rule intact.

For `fetch`, resolve a supplied room before the profile. A name, even with an account, scopes the search to current members and recorded authors with profiles. An ID or account alone selects across profiles. Read the record and `related` together. Rooms return their parent, direct children and members. Participants return their current rooms. Events return the room, supplied author and distinct outgoing link targets, including unresolved IDs. Query incoming links with `fetch_related_events`. Find history start independently of the excerpt. Return an empty list for a successful search with no matches.

## Assessment responsibilities

An assessment method answers a question. A protocol defines how to exchange data with an endpoint. Keep these dependencies private to the Python package.

```mermaid
flowchart TD
    R[Social reading] --> A[Assessment contract]
    L[Local rule] -. implements .-> A
    M[Model-based method] -. implements .-> A
    M --> C[Model access]
    C --> P[Protocol contract]
    D[Protocol adapter] -. implements .-> P
```

| Responsibility | Contract |
| --- | --- |
| Social reading | Select subjects and common context. Apply omissions and assemble independent results. |
| Assessment method | Given a question, subject references, evidence and settings, return a typed judgement or failure for that question. |
| Model access | Resolve the authorised connection, bind credentials and enforce limits, deadlines and cancellation. |
| Protocol adapter | Check compatibility, encode the request and map each answer or refusal to its question. |

For example, a rule can recognise a join notice locally. A generative method can answer the same question through model access. Both return a recognition result. For tone, a local decision, a generated answer and a remote typed choice all return a classification result.

Use the same private interfaces for individual and combined requests. The adapter reports whether it can represent the task, how much input fits when known and which answers it received. Social reading owns evidence selection and result assembly.

## Preparing a reading

Pin the store, room generation, endpoint configuration and effective settings for a request. Capture each target’s version in the same snapshot as the targets. Resolve the targets, memberships and excerpt in one read transaction. Reject empty or mixed-room targets with `invalid_input`. Before calling a judge, return `not_found` for zero matches or `ambiguous_match` for multiple matches to a required record. Keep lookup filters and alternative candidates out of the evidence. Deduplicate and sort targets. End the excerpt at the last target.

Include room purpose and norms, viewpoint, authors, explicitly mentioned participants and their memberships in this room for interpretation. Close the read transaction before assessment. Judges share immutable evidence without database or tool access. For all three excerpt operations, compute `missing` against the final returned events. Deduplicate absent outgoing targets and absent profiles for author, mention and viewpoint IDs. Distinguish known targets outside the window, lookup errors and absent optional data. For addressees, also supply the relevant name matches described below.

### Selecting the assessments

Run recognition once per target using the same routine as `recognise`. Apply participant settings. Exclude profiles, resolved links and locally assigned times from recognition evidence. Resolve `omit_non_conversational` from the call, then recognition settings, then true. Omit a target if and only if the flag is true, recognition completed, the category is `non_conversational`, `evidence` contains a supporting observation, `contradictions` is empty and numeric `confidence` reaches the inclusive minimum. The judge reports observations grounded in the supplied event. The coordinator tests the fields without reinterpreting the text. Score and gaps alone cannot trigger or prevent omission.

Identify the audience per eligible target. Classify the eligible targets together for each dimension. For tone, also assess the entire returned excerpt.

**Participant data.** For the viewpoint, authors, explicit mentions and any additional addressee candidates, interpretation may send `participant_id`, `names`, `kind`, `accounts` and any `metadata` from the profile, plus `roles` and `metadata` from the membership in this room. This applies to local and remote models, including standalone classification.

**Viewpoint.** Consider the participant’s role and involvement in the exchange. For both tone scopes ask how the wording comes across to that participant. With no viewpoint, use the unqualified tone question. Preserve custom questions and allowed answers. Interpret explicit address from the exchange. Use perspective to resolve audience ambiguity only with supporting evidence. Never pass viewpoint data to recognition.

**Audience candidates.** Use current members and recorded authors with profiles in the same room snapshot. Compare the selected text and every stored name or alias after Unicode NFC normalisation, case folding and NFC again. Match whole names with optional @ and boundaries outside letters, combining marks, numbers and connector punctuation. Preserve original text and IDs. Include identities already established by evidence. Keep every tied ID and relevant membership. Never use later messages or change literal caller selectors.

Test [Korean and Japanese address forms](../evals/README.md#reading-controls) with and without stored aliases. An exact stored alias is eligible. Compare language-specific matching on separate fixtures before adopting automatic rules. A form without a supported match cannot establish an ID by itself.

Standalone classification includes notices. Readings retain notices as context. Apply unrequested and omitted statuses first. Resolve explicit names against the settings snapshot. For each [unknown dimension](../api/README.md#selecting-classification-dimensions), emit a failed target entry with its request index and all effective names. Schedule no job for it. Preserve other results.

**Before sizing the common excerpt**, check which jobs can run. Resolve each method and its effective settings. For a model request, check the connection, required credential, supported task and native options locally. Exclude failed jobs from the input limits and retain their errors. This step sends no requests.

For example, an addressee judge configured on a classification-only connection fails with `provider_failed`. Its small input limit cannot remove Alice’s earlier offer from the tone assessment.

## Shared evidence and input limits

Resolve an explicit reply by its indexed key. Keep evidence fetched beyond the window separate and include it in the input budget. Count metadata and messages in the same deterministic UTF-8 JSON encoding for each judge. Model access checks any known context limit for the encoded request, allowing space for instructions and a response. Only social reading can shorten the excerpt. Include candidate metadata in the audience job’s budget. Recompute name matches for the retained text when shortening. Keep tied matches together. Never make a name appear unique by trimming candidates.

1. For the requested window, test each job against its subjects. An addressee job needs its own target. A target classification needs all eligible targets, or all selected targets for direct classification. A missing subject gives that job `limit_exceeded` before dispatch. Excerpt tone uses the returned excerpt. The unrequested, omitted and invalid-dimension checks take precedence.
2. Within that window, protect the interval from the earliest included target through the last, including intervening events and required metadata. Check each remaining job’s budget independently. Fail only jobs unable to fit that interval. Recognition reads its own event independently, even outside the excerpt.
3. Extend the interval backwards one whole event at a time, including associated metadata, while it fits every remaining job. Freeze the resulting evidence for all interpretation jobs. Return the exact excerpt sent and flag shortening. Retain the selected excerpt if no job can run. Failures after dispatch leave the evidence fixed.

With both of Alice’s messages selected, a full reading with tone as its only dimension returns four interpretation results. It identifies the audience for each message and assesses target tone and excerpt tone. Codex’s reply contributes to excerpt tone and remains available as context for both messages.

### Executing assessments

Select the method for each question from the evaluation results. Candidates include rules, probabilistic decision models, model requests and combinations of these methods. For example, recognition can use an explicit event type when it settles the question and consult a model for ambiguous cases. Each path sees only the original event. Finish recognition before interpreting eligible targets.

**Separate requests.** Use distinct calls for incompatible settings. For example, an addressee judge using a different model from tone needs its own call.

**Shared request.** Combine jobs only when they share a connection, model, options, evidence and time limits and the adapter can preserve each question and result. If the combined request cannot fit, separate the jobs before dispatch. Keep the frozen evidence. Never truncate it to enable batching.

**Subject and context.** Encode the subject in each question, even in a shared request. For target tone in Trivia, ask about `question` alone. For excerpt tone, ask about `offer`, `reply` and `question` together. Both use the same three events as context. Keep the mapping from answer key to subject locally. A key alone cannot tell a judge which events to assess.

**Local decisions.** Rules and models running in the process use the same evidence and result contracts without consuming HTTP slots. A decision over HTTP uses a slot like any other model request. Preserve any explicit caller choice of model or prompt when selecting an execution method. Never substitute a different method after an endpoint failure.

## Returning the result

Assemble results by event or by scope and dimension, independent of completion order. Distinguish completed, omitted with reason, failed with code and message, and unrequested parts. For readings and direct classifications, collect the distinct record references from inputs delivered to judges that ran. Return this set in `records_used`, including inputs to judges that later failed. Exclude evidence prepared only for jobs that never started. Validate each judgement’s citations against its own input. A failed read of required context fails dependent jobs with `storage_unavailable`. Recognition can still proceed for available targets. Resolve audience references only against IDs supplied to that question. With insufficient evidence return `unknown` and supported alternatives. A fabricated ID fails that answer with `invalid_result`. Include any candidate records sent in the overall evidence list.

Before returning, open a fresh read on the pinned store. Verify schema compatibility and the original room generation. Check each target against its captured version, including omitted targets and readings with no interpretation requested. For each surviving version, traverse incoming `edits` links with a visited set and collect incoming `deletes` links on the target and revisions. Return distinct full references, excluding the target itself, in `target_changes`. Do not follow replies or quotations. Include records already present at the first read and changes since then. Never feed the final check back into assessment.

For a corrected or erased version, report `not_found` on its entry. Count events after the final target and return the latest reference in the same transaction. Only a missing final version invalidates the anchor. A replaced room makes all checks unavailable with `not_found`. A failed check reports `storage_unavailable` instead of an empty result. Preserve the original reading.

**Later event.** The target is Codex’s reply. Alice’s question arrives during assessment. The count is one and the latest reference identifies her question. A forward fetch from the reply retrieves it.

**Late import.** The target is Alice’s question. Codex’s earlier reply arrives during assessment. The count stays zero because the reply precedes the question. A new reading can use it.

## Configuration and model endpoints

Use [named connections](../api/README.md#connections). Each binds a base URL, protocol, optional `key_env`, verified schema support and where applicable a workspace. Omission of `protocol` selects `chat_completions`. Load `nunchi/config.toml` from the user configuration directory. Overlay `NUNCHI_CONNECTIONS` from the process environment by name. Each definition replaces the entire entry. Resolve the key from this process only. No file is required.

### Scope of configuration

**Start-up.** Accept a missing user file. Stop for an unreadable or unparseable user file, malformed `NUNCHI_CONNECTIONS` or any invalid connection definition. After precedence, validate the selected store path and any selected endpoint, even in an incomplete pair. Ignore overridden paths and provider pairs. On malformed input, stop before accepting calls or opening a store. Identify the source on standard error without printing its value. Exit non-zero with empty standard output in both CLI and RPC modes.

**Precedence.** Resolve `NUNCHI_STORE` and the default provider separately. Check the environment, starting directory’s `.env`, user file and built-in defaults in order. The first source supplying either `NUNCHI_ENDPOINT` or `NUNCHI_MODEL` selects the entire pair. If incomplete, name the source and missing field on standard error and continue without a default. Never fall back to a lower-priority pair. No default is required. For a well-formed unresolved default, keep the pair, warn on stderr with source, reason and correction, and continue without fallback. Unrelated changes can still succeed.

**Store path.** Resolve file values from the containing directory. Use the initial working directory for the environment and `configure`. The default is `nunchi/nunchi.sqlite` under the [local data directory](../api/README.md#start-up-and-store-paths). Reject an empty path or embedded NUL. Return the absolute path and persist it only if explicitly supplied for saving. An open failure surfaces on first use without fallback.

**Changing configuration.** A malformed path, invalid connection, incomplete pair or unsafe provider URL in `configure` returns `-32602`. Reject user information, query strings and fragments in connection and provider URLs. Omit rejected values from errors and logs. For an invalid connection name use `invalid_parameter` and `/params/connections`. For a field error under a valid name include the escaped name and field. Serialise changes. With `save: true`, atomically merge explicit non-secret changes into the user file. A failed save returns `storage_unavailable` and leaves active and saved settings intact. Publish the new configuration only after success. Keep each earlier call on its original configuration. Only judge selections are shared via the store.

**Connection resolution.** Use one local resolver for configuration, inspection and execution. Match a name exactly or count exact base URL matches. Keep the original selector in memory, responses and any saved pair. Return `resolved` for one, `unknown_connection` for zero or `ambiguous_connection` for several. Do not open a store, inspect a key or call a provider during resolution.

**Commit checks.** Under the configuration lock, overlay whole definitions and the supplied pair before checking either. Require a unique match for an explicit selection and protect an existing unique default from losing its match. For `save: true`, lock and re-read the user file. Check the merged file with the same environment definitions, excluding session-only changes. Check the supplied pair even behind a higher-priority default. Protect an existing saved default on a definition change. Validate before replacing the file or publishing either change.

**Failures.** Use `1001 invalid_input` with the resolution reason, or `session_only_connection` for a newly saved selection that relies exclusively on a temporary connection. Point to `/params/provider/endpoint` if supplied or `/params/connections` otherwise. Return `settings_changed: false`. Distinguish a failed write (`1004`) from a rejected change. [Connection examples](../api/README.md#connection-checks).

### Effective settings

Use room and participant IDs directly for settings. Resolve names against stored records. Registration preserves existing overrides and windows. Settings never create records for rooms, people or memberships. Use one resolver for `fetch_settings`, `recognise.settings_for`, readings and classification. For each judge field, use the first value set for the participant in this room, the participant, the room, all rooms or the configured default. Return the source of each value. Omit `provider` only without a complete pair. For each selected pair, `fetch_settings` returns `value`, `source` and the local `resolution`. Never persist the resolution or reject a shared override because of one host’s definitions. Keep valid overrides. Only jobs requiring an unavailable provider fail with `provider_failed`. Clearing Codex’s three-second limit reveals Trivia’s five-second limit without changing the selected model. Resolve the window separately in request, room, global and built-in order. In one write transaction, apply set and clear to a candidate state. Stop clears at whole values. Check defaults at every affected scope, including unregistered IDs, after inheritance. Reject unresolved names with their source scopes. Commit once or leave all values intact. Clearing an absent override succeeds.

## Running the judges

Use the same assessment contract for local and remote methods. For model calls, resolve the provider pair and options separately at their winning scopes. Select the connection by name or exact, unique base URL. The connection selects an adapter. Check that it can represent the requested assessment. Never infer a protocol from a model ID or host. Resolve again against the configuration captured at admission. Check the protocol, requested task, options, limits and required credentials locally before sending a request. Fail only dependent work.

**Compatibility.** Skip unused settings. An unsupported excerpt job gives `invalid_input` with `unsupported_scope`. An ambiguous or unauthorised endpoint, missing required key or unsupported task on the selected connection gives `provider_failed`. Fail that job before sizing the common excerpt. Local methods require no connection. Use the winning `prompt` as guidance local to its question, replacing inherited guidance. Preserve fixed instructions, subject, evidence, allowed categories and result validation. If the method cannot honour a prompt, fail that job with `provider_failed` before dispatch. Split shared calls if guidance cannot be isolated.

**HTTP.** Pool HTTPX connections per trusted binding. Append the protocol path once, preserving the base path and version prefix. Send one non-streaming POST with the exact model ID. Each request stands alone. Keep conversation history in Nunchi and send only the selected evidence. Never link a previous response or interaction, start an agent or invoke tools.

**Stored options.** Validate [ModelOptions](../api/types/settings.schema.json) before writing. Walk objects and arrays. At every object reject full credential names under the schema’s case and separator rules. Other reserved transport keys are checked at the top level. Reject the whole patch with `-32602`, `reserved_option` and a pointer to the first offending key. Never echo the value. Recheck before returning or dispatching stored options. Invalid existing data must not be returned, logged or sent to a provider.

**Effective options.** The adapter checks the resolved options before encoding. Construct the request from trusted fields. Check for collisions with the adapter’s request fields, including nested controls. Options cannot alter evidence, instructions, tools, history, output structure, routing or transport. Reject conflicts locally with `provider_failed` for the affected job. For example, block automatic truncation on Responses, replacement of `state` on Decisions and presets that can inject instructions or tools. Keep the settings intact.

Pass non-conflicting native inference values unchanged, inside `generation_config` for Gemini Interactions and at the top level otherwise. Leave model-specific acceptance to the endpoint. Use `option_rejected` only for an explicit rejection of an option by the provider. Do not silently drop or translate parameters.

**Failures.** Map a transport failure or rejection to `provider_failed` on each dependent job. Attach the same [reason and retry indication](../api/README.md#interpreting-assessment-results) to each. Local validation failures send no request. Use `cause_unknown` unless there is positive evidence for a more specific reason. For a complete response, map answers by key. A missing, invalid or refused answer gives `invalid_result` only for its question. A whole-response refusal, truncated reply or unreadable envelope gives `invalid_result` to every dependent job. Never extract a judgement from reasoning, tool calls or echoed input. Independent results stand.

**Recognition.** Use the same routine for `recognise` and the recognition stage of `request_reading`. Each target is assessed in isolation. Include supplied source, trigger and link fields without resolving links. A method can return `indeterminate`. The omission rule applies equally to all methods.

**Credentials.** Bind the key to the approved protocol, optional workspace and base URL, including scheme, host, effective port and path prefix. Only the host can authorise that combination. A shared store cannot. When `key_env` is absent, omit authentication. Keep keys out of URLs, bodies, logs, reports and errors. Disable redirects and automatic retries. Never forward evidence or credentials to a fallback.

### Generative protocols

For all four protocols, separate trusted instructions from the supplied records. Use the connection’s exact `schema_models` list. For a listed model supply the job’s schema in the native format below. Otherwise omit the schema field and request JSON text in the instructions. Never probe for support or switch formats. Parse one complete answer and validate it locally in either case.

**Chat Completions.** With `chat_completions`, post to `/chat/completions` using bearer authentication. Send instructions and evidence in separate `messages`. Use `response_format` with `json_schema` for enforcement. Read the single assistant choice’s message content. This also supports compatible gateways such as [OpenRouter](https://openrouter.ai/docs/api/reference/overview) and [LiteLLM](https://docs.litellm.ai/docs/simple_proxy).

**OpenAI Responses.** With `responses`, post to `/responses` using bearer authentication. Send `instructions`, `input` and `store: false`. Put the schema in [text.format](https://developers.openai.com/api/docs/guides/migrate-to-responses). Read `output_text` content from the completed assistant message in `output`. Reasoning items can precede it.

**Anthropic Messages.** With `anthropic_messages`, post to `/messages` using [bearer authentication](https://platform.claude.com/docs/en/api/overview). Pin `anthropic-version` in the adapter. For a credential requiring workspace selection, the host sets `workspace_id` on this connection. Send `anthropic-workspace-id` only when set. Keep workspace selection out of judge settings. Send `system`, user `messages` and one bounded `max_tokens`. Use a positive integer override from `options.max_tokens` or the adapter’s documented finite default if absent. Reject invalid limits locally with `provider_failed`. Reserve this output allowance before sizing input and estimating cost. Use [output_config.format](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) for the schema. Read the assistant’s text blocks in `content`.

**Google Gemini Interactions.** With `gemini_interactions`, post to `/interactions` with `x-goog-api-key`. Send `system_instruction`, `input` and [store set to false](https://aistudio.google.com/docs/interactions-overview). Use a text [response_format](https://aistudio.google.com/docs/structured-output) with `mime_type` set to `application/json` and the schema. Read text content from the final `model_output` in [steps](https://aistudio.google.com/docs/migrate-to-interactions).

### Typed decisions

For classification, the caller can select a connection with `openrouter_decisions`. [OpenRouter Decisions](https://openrouter.ai/docs/guides/community/jev) takes a bearer-authenticated POST to `/decisions`. Send the selected evidence in `state`. Build one Choice entry in `questions` per dimension and scope. Include the judge’s prompt, question and subject references in `instructions`. Map the allowed categories to `criteria`. Use distinct local keys for each job and translate the winning key back to its exact category. Omit `schema_models` from this connection.

Teasing and a request for brevity can both be present. Ask two independent questions about the targets. In a reading, target tone and excerpt tone also have distinct keys. Direct classification assesses only the targets. Use the same job limits, cancellation and failure handling as for generated answers.

Match `answers` by key. Check the answer type, category and numeric ranges. Map `choice` to `category`, its probability to `score` and reported confidence to `confidence`. Mark the method `decision` with score kind `probability` when present. [Jev’s confidence](https://docs.typesafe.ai/confidence) derives from the winning probability for a fixed set of options. Keep the measures separate and use `null` for an unavailable measure. Preserve zero. If no records are cited, the judgement’s `records_used` is empty. The top-level list still accounts for all evidence delivered.

### Concurrency and cancellation

Allow independent calls to overlap within a reading and across requests. The addressee and target tone assessments can run together once recognition finishes. The caller can still record events, fetch history and cancel a reading while an endpoint is busy.

Limit in-flight model calls with one configurable `asyncio.Semaphore` per process. A shared request uses one slot. A limit of one runs model calls sequentially. Choose the release limit from measurements. Use an `asyncio.TaskGroup` per request and convert expected failures to per-job results before they can cancel unrelated work.

Bound time in the queue separately from execution. Start the execution clock when work begins. Keep jobs with different queue or execution limits separate. Report `timed_out` with phase `queue` or `execution`. Use a monotonic clock, release any slot on every exit and ignore late replies. The endpoint may still finish its own work.

Cancel pending work and HTTP calls by request ID. For imports, check before each item. Finish an active commit and capture its status. Stop before the next item. Return `1008` with [processed statuses](../api/README.md#import-failures) in order, including failures and conflicts. If all items finished, return the normal result. Ignore late cancellation.

**Validation.** Keep trusted instructions separate from conversation evidence. Validate requested keys, categories, audience alternatives and evidence references. Accept scores and confidence in the range zero to one or an explicit unavailable value. Nunchi supplies event identities and scope. Never execute returned text. Derive `method` from the execution path and `score_kind` from the source of the score for each answer. Never accept those labels from generated text. Use `estimate` for a model’s self-assessment, `rule` for a fixed mapping and `probability` for an actual category probability. A null score requires a null kind. A hybrid reports the basis of its final score.

## Packaging and process lifecycle

Publish one Python package with the `nunchi` command. Use CPython 3.15 as the development baseline. Test installation on 3.14 and 3.15 before declaring the minimum supported version. Check the installed versions of APSW, SQLite, HTTPX and Pydantic alongside the interpreter.

### Installation

Test clean installations on Linux, macOS and Windows for x86-64 and ARM64. Record the operating system, architecture and system library versions. Confirm that binary distributions of APSW and pydantic-core install without a compiler. Advertise only combinations that pass the release tests.

Run the trivia exchange on each target using the installed command. Confirm that a second invocation resolves the first invocation’s references and that a caller can reuse a single process for multiple readings.

### Shutdown and recovery

On end of input, stop accepting requests, finish accepted calls within their limits and flush pending replies before closing the HTTP and database pools. On a broken output pipe, cancel outstanding work and close resources. The caller decides whether to restart the process.

If the process stops after committing an event but before acknowledging it, replay the original event ID and contents. Expect `already_present`. An interrupted reading can be requested again and will use the records available at that time.

## Protocol behaviour

Use [JSON-RPC 2.0](https://www.jsonrpc.org/specification) with the line framing defined in Design. Parse each line independently. Respond to syntax errors with `-32700` and invalid request objects with `-32600`. Use `-32601` for unknown methods, `-32602` for invalid method parameters and `-32603` for unexpected internal failures. A malformed line must leave the next request readable.

**Application errors.** Use the numeric mappings in Design for domain failures. Keep the stable name in `error.data.code`. Call-level `1002` on reads or writes and `1009` on ambiguous reads require `error.data.path`, a JSON Pointer to the first unresolved field before sorting or deduplication. Only `1009` includes `candidates` and `more`. A valid `record_events` request with one malformed event returns a result containing a failed item. A malformed envelope fails before any writes.

**Batches.** A non-empty JSON-RPC array groups independent calls. Return a single array of their replies. Omit notifications. Send nothing for an all-notification batch. An empty array is an invalid request. Separate lines may execute concurrently. Wait for the success reply before submitting dependent work.

**Request IDs.** Accept JSON strings and integer literals. Check each ID before dispatch, including in batches. Reject decimal and exponent notation before numeric conversion. Preserve integer precision and distinguish numbers from strings. For an invalid or conflicting active ID return `-32600` with `id: null`. Leave other calls intact. A missing ID denotes a notification. Only `$/cancelRequest` has an effect. Ignore invalid `params.id` values silently. Match valid targets by type and value.

**Cancellation example.** Send `$/cancelRequest` with params `{"id":"req-8"}` to cancel the reading. Successful cancellation returns error 1008 on the original call. If the call already completed, its result stands. The notification receives no reply.

## Verification

Capture each judge’s input and use fixed results. Compare the union of input references with `records_used`. Test rejection before dispatch and failure after dispatch separately. Run the contract tests through JSON-RPC, the CLI and a host invoking returned tool definitions. Interleave independent IDs, a malformed line, a batch, a cancellation and an ordinary request. Verify the expected reply count and the absence of diagnostics on standard output.

| Check | Expected behaviour |
| --- | --- |
| Run the same requests through all three interfaces | Results, statuses and errors match. References resolve across all three. A reading starts no turn and sends no message. |
| Pause a judge and import history from another process | The write commits while the model waits. The excerpt stays fixed. Only later events increase the count. |
| Force a timeout on excerpt tone | Target tone, addressees and records remain available. Only excerpt tone fails. |
| Exclude the earlier of two targets | Both recognitions run. The earlier audience and combined target tone fail. The later audience and excerpt tone remain independent. |
| Race a correction with another correction | A stale writer cannot overwrite a committed change. Repeating the winner makes no change. |
| Race a new revision with erasure | A committed edit changes the confirmation set. An erasure committed first blocks the edit and all replays of erased IDs. |
| Race two writes or a deletion against a first insert | One record per event ID. A committed event survives a deletion that omitted permission to remove history. |
| Upgrade a populated store and inject a migration failure | Failed upgrades restore the prior schema. After success, an incompatible older process rejects reads and writes. |
| Use two credentials and put instructions in messages | Only authorised destinations receive evidence or credentials. Untrusted content cannot change a judge’s task. |

### Assessing the readings

Use explicit test settings for the first three-message reading. Compare the same question alone and in context. Check the addressee and record the tone at each scope and the events assessed. Keep the abridged example separate from the original scene 25 transcript.

Reserve held-out events and scenes before tuning. Compare paired notices and replies. Report missing confidence, indeterminate results and failures separately. Set the maximum fraction of clear notices sent for interpretation below 100% on development cases. Require zero skipped clear conversations and compliance with that ceiling on held-out events. If no threshold passes, revise the judge and test fresh cases. Apply the [social release criteria](Nunchi-Plan.md#assessment-evaluation-and-default-selection) to the library’s outputs independently of caller behaviour.

Compare coverage of relevant messages against excerpt size. For explicit replies, measure the cost and value of returning the link alone, adding the author or adding both author and text as separate evidence. Keep the window fixed for that comparison. Use original transcripts and event IDs. Score known answers separately from open questions.

### Verifying assessment execution

Run identical cases with individual requests, compatible jobs sharing a response, deterministic rules, probabilistic models and hybrid methods. Use fixed results first to verify evidence, result keys and status handling. Then compare actual judgements on labelled events and social scenes.

With fixed answers, compare separate and combined requests. Inspect the encoded subjects and evidence for target tone and excerpt tone. Refuse one question, corrupt one category, omit one key and fail the entire response in separate tests. Repeat with schema enforcement, JSON text and typed decisions. Verify the results by question. Isolate credentials and evidence when only the addressee judge changes endpoint.

Replay the same fixed judgement across the four generative protocols. Check the path, authentication, request fields, selected evidence and result for each. Bind two protocols to one gateway and require selection by name. Replace a connection with another protocol and omit the key and schema list. Check that neither carries over. Confirm that using Decisions for addressee assessment sends no request.

Before claiming support, run the [live compatibility checks](../evals/README.md#model-compatibility) against each advertised protocol and feature. Record the requested and observed model and provider separately in evaluation reports when available. Fixed replies test the adapter. Assess quality on the approved events and scenes.

Compare the same jobs sequentially and concurrently. Exercise timeouts while queued and while executing. Cancel one reading while another continues. Verify that every slot is released and the surviving request retains its own results.

## Performance and reliability

Measure process startup separately from a warm request. Record end-to-end latency, queue time, model execution time, peak memory and installed size. Test event recording and retrieval without model calls. Report their cost even when model latency dominates readings.

| Workload | What to measure |
| --- | --- |
| Import history while another process reads | Committed events per second, lock waits and the 95th percentile of fetch latency. Verify replay adds no duplicates. |
| Fetch 20 events from a growing room | Median and 95th percentile latency, with the same history, indexes and cache state. Include a million-event case. |
| Read Alice’s question | With fixed local replies, separate evidence selection, queue time and result assembly. Repeat through the same proxy and report network and model time separately. |
| Interrupt imports and cancel readings | Resume after the reported items. Replay if the reply was lost. Verify committed records, idle resources and no effect from late replies. |

**Concurrency.** Start with one reading, then repeat with several simultaneous readings. For the same jobs, compare limits of 1, 4, 16 and 32 model calls per process. Hold the hardware, data, endpoint, model and workload fixed. Record provider limits, throttling, timeouts and the effect on independent record queries and cancellation.

**Cost per reading.** Measure model calls, tokens sent and received, actual or estimated cost, and the proportion of readings with all requested results. Report these alongside median and 95th percentile latency. Report failed and incomplete readings separately. After a forced process exit, verify every acknowledged write.

**Evidence for the language choice.** A preliminary comparison used small stand-ins on a two-core Linux x86-64 machine, a million stored events and a simulated endpoint taking half a second per call. The two builds used CPython 3.15.3 with HTTPX and Rust 1.100.1 with reqwest. With 32 calls allowed, 20 readings completed in 2.07 seconds in Python and 2.01 seconds in Rust. Startup took 183 ms and 2 ms respectively.

Reusing the Python process spreads startup costs across requests. It provides no release guarantee. Revisit the implementation language if installation requirements or measured local processing costs prevent adoption.

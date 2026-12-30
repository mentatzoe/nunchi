# Nunchi API

The [design](../docs/Nunchi-Design.md#public-interface) defines 23 operations. A caller can use stable IDs or identify records in a read request. [Reading by name](examples/variants/reading-by-name.json) shows the complete exchange. See the [business capability model](../docs/Nunchi-Capability-Model.md), [evaluation cases](../evals/README.md) and [defaults and edge cases](#defaults-and-edge-cases).

[Interpreting assessment results](#interpreting-assessment-results) · [Connections](#connections) · [Start-up and store paths](#start-up-and-store-paths) · [CLI output](#cli-output) · [Supporting records](#supporting-records) · [Event correction and erasure](#correcting-and-erasing-events) · [Record updates](#updating-rooms-and-participants) · [Import failures](#import-failures) · [Capabilities](#capability-contracts) · [Event evidence](#event-evidence) · [Operations](#operations) · [Run the checks](#validating-the-contracts) · [Identification](#identifying-records) · [Ambiguity and retries](#ambiguity-and-retries) · [Reading the schemas](#reading-the-schemas) · [Classification dimensions](#selecting-classification-dimensions) · [Recovery](#recovering-from-errors) · [Errors](#errors-and-partial-results) · [Examples by scenario](#examples-by-scenario)

## Operations

The first example for each record operation uses Discord’s Games Night server and its #memes channel. Reads can resolve names, accounts and message text. Writes use stable IDs. The Trivia examples show the original ID-based calls. Each link opens a complete request and response.

### Set-up

| Operation | JSON Schema | Example |
| --- | --- | --- |
| [`configure`](../docs/Nunchi-Design.md#configure) | [Request](requests/configure.schema.json) · [Response](responses/configure.schema.json) | [Local connection](examples/configure.json) · [Several connections without a default](examples/variants/connections.json) |
| [`tool_definitions`](../docs/Nunchi-Design.md#tool_definitions) | [Request](requests/tool_definitions.schema.json) · [Response](responses/tool_definitions.schema.json) | [JSON](examples/tool_definitions.json) |

### Rooms and participants

| Operation | JSON Schema | Example |
| --- | --- | --- |
| [`set_room`](../docs/Nunchi-Design.md#set_room) | [Request](requests/set_room.schema.json) · [Response](responses/set_room.schema.json) | [Platform and channel](examples/variants/named-room.json) · [Trivia](examples/set_room.json) |
| [`delete_room`](../docs/Nunchi-Design.md#delete_room) | [Request](requests/delete_room.schema.json) · [Response](responses/delete_room.schema.json) | [Room ID](examples/variants/delete-channel.json) · [Trivia](examples/delete_room.json) |
| [`set_participant`](../docs/Nunchi-Design.md#set_participant) | [Request](requests/set_participant.schema.json) · [Response](responses/set_participant.schema.json) | [Profile and account](examples/variants/named-participant.json) · [Trivia](examples/set_participant.json) |
| [`delete_participant`](../docs/Nunchi-Design.md#delete_participant) | [Request](requests/delete_participant.schema.json) · [Response](responses/delete_participant.schema.json) | [Profile ID](examples/variants/delete-profile.json) · [Trivia](examples/delete_participant.json) |

### Events

| Operation | JSON Schema | Example |
| --- | --- | --- |
| [`record_events`](../docs/Nunchi-Design.md#record_events) | [Request](requests/record_events.schema.json) · [Response](responses/record_events.schema.json) | [Record messages](examples/variants/record-for-lookup.json) · [Trivia](examples/record_events.json) |
| [`record_edit`](../docs/Nunchi-Design.md#record_edit) | [Request](requests/record_edit.schema.json) · [Response](responses/record_edit.schema.json) | [Stored message](examples/variants/edit-by-id.json) · [Trivia](examples/record_edit.json) |
| [`record_deletion`](../docs/Nunchi-Design.md#record_deletion) | [Request](requests/record_deletion.schema.json) · [Response](responses/record_deletion.schema.json) | [Stored message](examples/variants/deletion-by-id.json) · [Trivia](examples/record_deletion.json) |
| [`correct_event`](../docs/Nunchi-Design.md#correct_event) | [Request](requests/correct_event.schema.json) · [Response](responses/correct_event.schema.json) | [Repair the timestamp](examples/correct_event.json) |
| [`erase_event`](../docs/Nunchi-Design.md#erase_event) | [Request](requests/erase_event.schema.json) · [Response](responses/erase_event.schema.json) | [Erase the question and its edit](examples/erase_event.json) |

### Retrieval and windows

| Operation | JSON Schema | Example |
| --- | --- | --- |
| [`fetch`](../docs/Nunchi-Design.md#fetch) | [Request](requests/fetch.schema.json) · [Response](responses/fetch.schema.json) | [Author and text](examples/variants/fetch-matching-event.json) · [Trivia](examples/fetch.json) |
| [`list_rooms`](../docs/Nunchi-Design.md#list_rooms) | [Request](requests/list_rooms.schema.json) · [Response](responses/list_rooms.schema.json) | [Same name on two servers](examples/variants/rooms-by-platform.json) · [Trivia](examples/list_rooms.json) |
| [`list_participants`](../docs/Nunchi-Design.md#list_participants) | [Request](requests/list_participants.schema.json) · [Response](responses/list_participants.schema.json) | [Named room](examples/variants/list-by-room.json) · [Trivia](examples/list_participants.json) |
| [`search_events`](../docs/Nunchi-Design.md#search_events) | [Request](requests/search_events.schema.json) · [Response](responses/search_events.schema.json) | [Author and boundary](examples/variants/search-by-name.json) · [Trivia](examples/search_events.json) |
| [`fetch_related_events`](../docs/Nunchi-Design.md#fetch_related_events) | [Request](requests/fetch_related_events.schema.json) · [Response](responses/fetch_related_events.schema.json) | [Links to a message](examples/variants/related-by-text.json) · [Trivia](examples/fetch_related_events.json) |
| [`fetch_excerpt`](../docs/Nunchi-Design.md#fetch_excerpt) | [Request](requests/fetch_excerpt.schema.json) · [Response](responses/fetch_excerpt.schema.json) | [Anchor by author and text](examples/variants/excerpt-by-text.json) · [Trivia](examples/fetch_excerpt.json) |
| [`set_excerpt_window`](../docs/Nunchi-Design.md#set_excerpt_window) | [Request](requests/set_excerpt_window.schema.json) · [Response](responses/set_excerpt_window.schema.json) | [Room ID](examples/variants/window-by-id.json) · [Trivia](examples/set_excerpt_window.json) · [Rejected fixed boundary](examples/variants/unsavable-window.json) |

### Recognition and social reading

| Operation | JSON Schema | Example |
| --- | --- | --- |
| [`recognise`](../docs/Nunchi-Design.md#recognise) | [Request](requests/recognise.schema.json) · [Response](responses/recognise.schema.json) | [Message by author](examples/variants/recognise-by-name.json) · [Trivia](examples/recognise.json) |
| [`request_reading`](../docs/Nunchi-Design.md#request_reading) | [Request](requests/request_reading.schema.json) · [Response](responses/request_reading.schema.json) | [Room, author and text](examples/variants/reading-by-name.json) · [Trivia](examples/request_reading.json) |
| [`classify`](../docs/Nunchi-Design.md#classify) | [Request](requests/classify.schema.json) · [Response](responses/classify.schema.json) | [Message by author](examples/variants/classify-by-name.json) · [Trivia](examples/classify.json) |

### Judge settings

| Operation | JSON Schema | Example |
| --- | --- | --- |
| [`set_judge_settings`](../docs/Nunchi-Design.md#set_judge_settings) | [Request](requests/set_judge_settings.schema.json) · [Response](responses/set_judge_settings.schema.json) | [Room ID](examples/variants/settings-by-id.json) · [Trivia](examples/set_judge_settings.json) |
| [`fetch_settings`](../docs/Nunchi-Design.md#fetch_settings) | [Request](requests/fetch_settings.schema.json) · [Response](responses/fetch_settings.schema.json) | [Room and participant](examples/variants/settings-by-name.json) · [Trivia](examples/fetch_settings.json) |

## Capability contracts

The caller supplies the evidence available to it. Nunchi preserves the records and assesses the social exchange. A caller can request records, recognition or classification independently. The application decides whether anyone should act.

| Capability | What callers can rely on |
| --- | --- |
| Recognise conversation | [Assess one event](examples/recognise.json) using only its supplied evidence. An [indeterminate result](examples/variants/trigger-missing.json) is a completed judgement. A [failed assessment](examples/variants/recognition-failed.json) carries an error. |
| Provide social readings | A [reading](examples/variants/reading-by-name.json) identifies the room, participant, targets, common excerpt and records used. By default it reports recognition, likely audience and tone for both the selected messages and the full excerpt. The caller interprets these results together. [Partial results](examples/variants/partial-reading.json) retain available evidence and explain gaps. [Classify](examples/classify.json) also works independently. |
| Configure judges | [Set](examples/set_judge_settings.json) and [inspect](examples/fetch_settings.json) each judge’s settings globally, by room, by participant or by both. Select [dimensions](examples/variants/custom-dimension.json), prompts, model, options, input size and time limits. Queue and execution timeouts identify the phase. |
| Manage rooms | [Store a room](examples/variants/named-room.json) by ID. Update supplied details, norms and parent independently. [Clearing metadata](examples/variants/room-clear.json) preserves history. |
| Manage participants | [Shared names and accounts](examples/variants/named-participant.json) belong to the profile. Roles belong to individual rooms. [Removing one membership](examples/variants/remove-membership.json) leaves the other memberships intact. |
| Manage events | [Import events](examples/variants/import-without-type.json) once per room and event ID. Preserve available evidence, sequence at tied times and unresolved links. Each [edit](examples/record_edit.json) or [deletion](examples/record_deletion.json) adds a linked event and retains earlier content. [Repair an import](examples/correct_event.json) or [erase stored events](examples/erase_event.json) explicitly. |
| Fetch records | [Fetch](examples/fetch.json) returns related references. List [rooms](examples/list_rooms.json) and [participants](examples/list_participants.json), [follow links](examples/fetch_related_events.json), [page through a fixed search](examples/variants/next-page.json) or select a [window](examples/fetch_excerpt.json). Every event counts. Distinguish [empty results](examples/variants/search-empty.json) from failed lookups. |

**Evidence in a result.** For `request_reading` and `classify`, top-level `records_used` lists each record supplied to any judge that ran, once. A judge that fails after receiving its input still counts. A job rejected before it starts contributes nothing. Each judgement’s own `records_used` lists the records it cites. An empty list means no individual citations. Neither list establishes what a remote model attended to.

| Example | What appears in the top-level list |
| --- | --- |
| [Window excludes the first target](examples/variants/window-too-small.json) | After [defining brevity](examples/variants/custom-dimension.json), request only that classification. It cannot run without both messages. Recognition saw `offer` and `question` separately. The excerpt includes `reply`, but no judge saw it. Only the two targets appear. |
| [Notice and reply](examples/variants/mixed-targets.json) | The tone judges received the Builds room, profiles and memberships of CI, Alice and Codex, and both events. Each cites the two events. Target tone covers the reply alone. Excerpt tone covers both. |

**Assessment rules.** Judges read records without changing them. Score measures support for a category. Confidence measures certainty. Report each independently, with `null` for an unavailable estimate. Only a supported non-conversational judgement meeting the minimum confidence can exclude a target from interpretation. Keep it available as context. Missing confidence, an indeterminate result or a failed judge leaves the target eligible. Report each omission and each failed part separately.

**Interfaces and storage.** The API, CLI and [tool definitions](examples/tool_definitions.json) share operation arguments, effects, statuses, errors and references. Applications host tools and manage connections, agent runtimes and message delivery. Instances using the same [store](examples/configure.json) share committed records and settings. Serialise writes, compare competing imports with the first committed event and preserve data across supported upgrades. Document changes in behaviour and interfaces. Send each credential only to its authorised endpoint. Exclude secrets from records, results and logs.

## Event evidence

Supply the room ID once per batch and an `event_id` per item. Supply only observed details. Omit an unknown `type`. A caller can record “Did it work?” without first deciding whether it was a message, a status or a preview.

**Example.** A transcript shows “Did it work?” followed by 👍. It links the symbol to the question but gives neither event a type or a time. The [import](examples/variants/import-without-type.json) uses `content` for the symbol and `reacts_to` for the link. A `trigger` describes what prompted an event, such as a lookup request. Supply its kind, initiating actor or both when known.

| Call | Result |
| --- | --- |
| [Fetch the symbol](examples/variants/fetch-without-type.json) or [read the excerpt](examples/variants/excerpt-without-type.json) | Both events have the same `registered_at`. The supplied `order` puts the question first. Neither event has a `type` or `timestamp`. |
| [Search by author and text](examples/variants/author-without-type.json) or [filter by reaction type](examples/variants/filter-without-type.json) | The first search finds 👍. The second finds nothing. Only an explicit `message` sets the “since last spoke” boundary. |
| [Recognise the symbol](examples/variants/recognise-without-type.json) | The judge can use the supplied link without fetching its target. Its judgement leaves the stored fields unchanged. |
| [Replay the import](examples/variants/replay-without-type.json) | An identical event returns `already_present` and keeps its original `registered_at`. Adding a type on replay changes the evidence and returns `id_conflict`. |
| [Record an edit with unknown text](examples/variants/edit-unknown-content.json) | Edits and deletions identify the original even if it has yet to arrive. Missing text and an explicitly empty string remain distinct. |

**Time and order.** `timestamp` records when the event happened. `registered_at` records when the caller or Nunchi registered it. Both fields are optional on input. Preserve both when supplied. The same rules apply to events, edits and deletions.

| Available evidence | Time used for room order, time filters and duration windows |
| --- | --- |
| Known event time | `timestamp`. A late import takes its historical position. |
| Only the caller’s registration time | `registered_at`. Leave `timestamp` absent. |
| Neither time supplied | Nunchi captures the current time once per write call. Each new event without either time receives that value as `registered_at`. Leave `timestamp` absent. |

One batch means the events in a single `record_events` call. On replay, retain each stored registration time. If the same call also adds new undated events, only those events receive the new registration time.

Use instants with an explicit offset. A clock display alone cannot establish a date or time zone. At equal instants, compare integer `order` first, missing orders last, then event IDs in binary UTF-8 order. Registration time cannot establish historical gaps or where an undated event fell between dated ones. For a sequence-only import, use event boundaries or counts to retrieve the exchange.

## Validating the contracts

Run the [contract suite](checks/test_contracts.py) from the repository root. In a Python virtual environment, install the test dependencies once. Run the second command after changes to the API or its examples.

```sh
python -m pip install -r api/checks/requirements.txt
python -m unittest discover -s api/checks -v
```

The checks load the local schemas and match requests to replies by ID. The [event administration checks](checks/test_event_administration.py) cover exact identities, stale changes, confirmed revisions and replay. The [recovery checks](checks/test_recovery.py) verify error locations, suggested corrections, scope constraints and preservation of independent results in the examples. The [capability checks](checks/test_capabilities.py) exercise optional evidence and the corresponding results. The [record and provider checks](checks/test_core.py) cover record updates, import failures, provider selectors and three successive `fetch` retries. The [path and settings checks](checks/test_public_contracts.py) cover absolute paths in responses, incomplete pairs and settings without a default. The suite covers valid and invalid examples, lookup retries, links, archived input formats and the [single-page review](review/render.py). No store or model is required. During implementation, run these alongside the [behavioural checks](../evals/README.md#verification-checks). Schema validation alone cannot confirm which records a running library selects. The [error prevention checks](checks/test_prevention.py) cover configuration sequences, effective providers, lookup paths, revision identity and read boundaries.

To rebuild the offline review from this checkout, run `python api/review/render.py`. It writes `Nunchi-API-review.html` under `build/`. The first example link in each operation row above determines which exchange appears expanded. To check an existing copy, run `python api/checks/test_review.py path/to/Nunchi-API-review.html`.

## Reading the schemas

Use JSON Schema Draft 2020-12. Load each document from its file URI, resolve relative references against that file and enable date-time format checks. The bundle is self-contained. In a schema, `required` lists the mandatory fields. Omit unavailable optional fields unless the schema explicitly allows null.

| What to validate | Schema |
| --- | --- |
| One incoming line, including batches and cancellation | [Requests](requests.schema.json) |
| One outgoing line, including batches | [Responses](responses.schema.json) |
| One particular call or reply | Use the method’s request or response file above. Match responses to methods by outstanding ID. |
| CLI or tool arguments | Resolve `#/$defs/params` within the request file. Include referenced definitions when exporting a tool. |
| A successful operation’s return value | Resolve `#/$defs/result` within the response file, including for a null deletion result. |
| One item in an accepted import | Resolve `#/$defs/event` within [record_events](requests/record_events.schema.json). |
| Shared definitions | [Selectors](types/selectors.schema.json) · [Records and windows](types/records.schema.json) · [Assessments](types/assessments.schema.json) · [Settings](types/settings.schema.json) · [Protocol and errors](types/rpc.schema.json) |

Every call takes a [request ID](#request-ids). Use an object for named arguments. Only `list_rooms`, `fetch_settings` and `tool_definitions` may omit `params`, equivalent to `{}`. Each line carries a single JSON value. Responses may arrive out of order. Match each to its request before applying the method-specific schema. Separate lines and JSON-RPC batches allow concurrent execution. Wait for a successful reply before sending a dependent call, including after a store change.

The schemas describe shape. Check identity, ordering, field interactions and stored state using the rules below and the linked operation specifications. For example, the schema accepts two event references from different rooms so the operation can return `invalid_input` for that selection. A valid schema alone cannot establish whether either record exists.

## Request IDs

Use a JSON string or an integer literal to identify one outstanding call. The reply preserves its type and exact value. The operation examples use strings such as `"req-8"`. The [batch example](examples/variants/batch.json) shows how to match replies to `"7"` and `7` when they arrive in reverse order. To cancel a call, send its ID unchanged in `params.id` of `$/cancelRequest`.

| ID on the wire | Behaviour |
| --- | --- |
| `2`, `"2"`, `"2.0"` | Three distinct IDs. |
| `9007199254740992`, `9007199254740993` | Two distinct integers. Use strings if the caller cannot preserve large integers. |
| `2.0`, `2e0`, `1.0000000000000001` | Invalid, even if a decoder would round to an integer. |
| `true`, `false`, `null` | Invalid. A missing ID denotes a notification. |

Reject an invalid request ID before dispatch with `-32600` and `id: null`. In a batch, reject only that entry. Ignore an invalid cancellation target without replying or cancelling any call. These rules apply only to RPC IDs.

**Validation.** JSON Schema treats `2.0` as an integer. Check the original number token before rounding or normalising it. The contract checker uses the `nunchi-rpc-id` format on the shared `Id` definition. Other validators must enforce the token rule separately if they ignore that format.

## Identifying records

Use a [stored reference](examples/variants/reading-by-id.json) when available. Otherwise supply enough detail to resolve the record during the operation. A request can mix both forms. A bare ID string always means an ID.

For example, these are the `params` for a [complete reading request and response](examples/variants/reading-by-name.json).

```json
{
  "room": {
    "platform": "discord",
    "server_name": "Games Night",
    "name": "memes"
  },
  "participant": {
    "name": "Codex"
  },
  "targets": [
    {
      "author": {
        "name": "Alice"
      },
      "type": "message",
      "text": "hosting the first round"
    }
  ],
  "window": 3
}
```

The room and author locate Alice’s message. The participant selects Codex’s perspective. The three-event reading window applies after identification. The successful response uses the existing IDs and event references.

| Record | How to identify it | Examples |
| --- | --- | --- |
| Room | Use a room ID, a typed room reference or any non-empty combination of `platform`, `server_id`, `server_name`, `channel_id` and `name`. | [Name a room and record its platform IDs](examples/variants/named-room.json) · [Same channel name on a different server](examples/variants/same-room-name.json) · [A room without a server](examples/variants/room-without-server.json) · [Room by server and name](examples/variants/fetch-named-room.json) |
| Participant | Use an ID, a participant reference, a stored `name`, an `account` pair or both name and account. | [Alice’s display name and account](examples/variants/named-participant.json) · [Codex’s display name and account](examples/variants/named-viewpoint.json) · [Participant by room and name](examples/variants/fetch-named-participant.json) |
| Event | Use a reference, an `event_id` in one room, or a match on author, type, text or time. | [Record the three messages with stable IDs](examples/variants/record-for-lookup.json) · [Event ID in a named room](examples/variants/fetch-local-event.json) · [Event by author and text](examples/variants/fetch-matching-event.json) |

**Room scope.** Set `room` once or qualify each target with its own `room_id`. Event selectors never search the entire store. All targets, anchors and boundaries must agree on the room. A supplied room that contradicts a target returns [invalid_input](examples/variants/room-disagreement.json).

**Channel identity.** Match all supplied fields literally. If a supplied ID is missing, never reinterpret it as a name. The caller supplies platform fields. Store a channel’s name without the display prefix `#`. A server may be a workspace or equivalent. Omit unavailable fields. A room’s parent describes containment, independently of its platform. Renames keep the same stored ID. For a participant, `account.channel` names the account namespace, qualified by workspace when needed. The room’s `channel_id` identifies the conversation. See [reading by platform IDs](examples/variants/reading-by-account.json).

**People.** Match a name literally against stored names. Within a room, consider current members and recorded authors with profiles. Outside a room, match across stored profiles. An ID or account can specify a non-member viewpoint. A name or account requires a matching profile.

**Using an ID.** A participant ID identifies a viewpoint, settings scope, event author or last speaker directly. The same applies to a typed participant reference wherever accepted. None requires membership or a profile. Report a missing viewpoint profile in `excerpt.missing`. Keep matching historical messages by author ID after profile deletion.

**Settings before a room exists.** Use a room ID to set, clear or inspect judge overrides and excerpt windows at any time. For `fetch_settings`, `room_id`, a string ID in `room` and a typed room reference are equivalent. A [room name](examples/variants/settings-before-room-by-name.json) or channel match still requires a stored room.

| Before registering Trivia or Codex | Effect |
| --- | --- |
| [Set a room provider and timeout](examples/variants/settings-before-room.json) and [save a three-event window](examples/variants/window-before-room.json) | Trivia has a five-second recognition timeout and a three-event default window. |
| [Set a timeout for Codex in Trivia](examples/variants/settings-before-both.json) | The three-second timeout applies only to that participant in that room. |
| [Inspect effective settings by ID](examples/variants/inspect-before-room.json) | The timeout comes from the participant-in-room override. The provider and window still come from the room. |

Settings create no room, profile or membership. The room stays absent from `list_rooms`. Fetching the room, adding a membership or importing events still requires a stored room. Registering either ID later preserves overrides. Deleting a registered room removes its window, room overrides and participant-in-room overrides.

**Settings before a profile.** [Set Codex’s recognition timeout](examples/variants/settings-before-profile.json) and [inspect it in Trivia](examples/variants/inspect-before-profile.json). The participant timeout overrides the room timeout. [Recognition](examples/recognise.json) with `settings_for` and a [reading for Codex](examples/variants/missing-profile.json) use the same settings. These calls create no participant or membership. Adding a profile later preserves the settings. Deleting by ID removes participant and participant-in-room settings even if the profile never existed.

**Fetching a profile.** Resolve a supplied room first. In `fetch`, any selector containing a name requires membership or recorded authorship in that room, even when the selector also includes an account. A participant ID or an account alone selects across all stored profiles. For example, Alice belongs to Games Night and has never written in Book Club. In Book Club, [Alice by account](examples/variants/fetch-account-outside-room.json) still returns her profile. [Alice by name](examples/variants/fetch-name-outside-room.json) returns `not_found`. A profile lookup always requires a stored profile.

**Events.** Match every supplied filter. `text` is a case-sensitive literal substring. Specify `type` to distinguish a message from an edit or notice. Use either `author` or `author_id`. Resolve the person before filtering the messages. Never infer their identity from the words.

| Selection | Meaning |
| --- | --- |
| [Absolute search range and three-event context](examples/variants/reading-by-range.json) | Include `from_time`, exclude `to_time`. Either bound may be absent. |
| [Last five minutes and three-event context](examples/variants/reading-within.json) | `within.duration_ms` looks backwards from request start. It excludes the upper bound and cannot be combined with absolute bounds. |
| [Latest message from Alice](examples/variants/reading-latest.json) | `position: "latest"` selects the last match in room order after filtering. It never chooses among rooms or people. |

### Ambiguity and retries

Resolve the room, people and events in that order using the same snapshot as the read. A single match proceeds immediately. No assessment runs until all required references resolve. For both `1002 not_found` and `1009 ambiguous_match`, return the operation in `error.data.part` and a JSON Pointer to the first unresolved field in `error.data.path`. This includes exact IDs when the operation needs the record, such as fetching a profile. Use the original request order and zero-based array indices.

**Retrying a fetch.** The caller wants Alice’s earlier question in Games Night. Each retry replaces only the field at `path` with one of the returned references. The new request has its own ID.

| Complete exchange | What the caller learns |
| --- | --- |
| [Choose the server](examples/variants/fetch-ambiguous-room.json) | Both servers have #memes. Replace `/params/room` with the Games Night room reference. |
| [Choose Alice’s account](examples/variants/fetch-ambiguous-author.json) | Two members are named Alice. Replace `/params/reference/author` with the participant reference for account `u_17`. |
| [Choose the earlier question](examples/variants/fetch-ambiguous-event.json) | Alice repeated the same question. Replace `/params/reference` with the event reference for `m_104`. |
| [Fetch the selected question](examples/variants/fetch-resolved-event.json) | The result identifies the event, its room and its author. |

The example uses [Games Night](examples/variants/named-room.json), [Book Club](examples/variants/same-room-name.json), [Alice](examples/variants/named-participant.json), [a second Alice](examples/variants/second-alice.json), [Codex](examples/variants/named-viewpoint.json), [the original exchange](examples/variants/record-for-lookup.json) and [the repeated question](examples/variants/repeat-question.json). Wait for each write to succeed before the dependent call.

**Other lookups.** The same retry rule applies across read operations.

| Outcome | Complete response | Example retry |
| --- | --- | --- |
| Two Discord servers have #memes | [1009 ambiguous_match](examples/variants/ambiguous-room.json) | [Retry with the room reference](examples/variants/retry-room.json) |
| Two people named Alice | [1009 ambiguous_match](examples/variants/ambiguous-author.json) | [Retry with the author reference](examples/variants/retry-author.json) |
| Two possible viewpoints | [1009 ambiguous_match](examples/variants/ambiguous-viewpoint.json) | [Retry with the viewpoint reference](examples/variants/retry-viewpoint.json) |
| The same question a week apart | [1009 ambiguous_match](examples/variants/ambiguous-event.json) | [Retry with the earlier event reference](examples/variants/retry-event.json) |
| [Missing event by ID](examples/variants/missing-event.json) | `1002` at `/params/reference` | Check the event and room IDs. |
| [Second target missing](examples/variants/multiple-targets-missing.json) | `1002` at `/params/targets/1` | Correct the second target before retrying the reading. |
| No event matches | [1002 not_found](examples/variants/selector-not-found.json) | Refine the search. A [collection with no matches](examples/variants/search-empty.json) returns an empty list. |

Each candidate contains a typed `reference` plus available distinguishing details. Replace the field at `path` with a selected reference or narrow the criteria. The caller may also leave the choice unresolved. When `more` is true the list is incomplete. No candidate is preferred. Return each reference at most once.

A retry is a new request. Pin choices with references if they must not drift. For [several targets](examples/variants/multiple-targets-ambiguous.json), resolve every target independently, then deduplicate and order the resolved events. A failed lookup produces no partial reading. An uncertain social judgement about an identified event is a separate outcome.

### Identification by operation

| Read | Selector fields and complete examples |
| --- | --- |
| `fetch` | `reference.kind` selects room, participant or event. Supply an optional `room` for a person or event. For a [room with a parent and children](examples/variants/fetch-room-hierarchy.json), `related` contains the parent, direct children and current members. For a [participant](examples/variants/fetch-named-participant.json), return one room reference per current membership, even if the caller used one room to identify them. [After leaving the last room](examples/variants/fetch-after-leaving.json), `related` is empty. Retrieve messages with `search_events` in the relevant room, optionally filtered by `author_id`. |
| `list_rooms`, `list_participants` | [Children of a named room](examples/variants/list-by-parent.json) · [Members of a named room](examples/variants/list-by-room.json) |
| `search_events` | [Search after a selected message](examples/variants/search-by-name.json). Resolve the room, author, last speaker and event bounds. The search itself may return many events. |
| `fetch_related_events` | [Follow incoming links to a matched event](examples/variants/related-by-text.json) |
| `fetch_excerpt` | [Anchor and last speaker by name](examples/variants/excerpt-by-speaker.json) · [Time anchor and a named endpoint](examples/variants/excerpt-by-time.json) |
| `recognise` | [Resolve first, recognise one event](examples/variants/recognise-by-name.json). Only the selected event enters the judge. The other matches and filters never become evidence. |
| `request_reading`, `classify` | [Reading by room, name and text](examples/variants/reading-by-name.json) · [Classify a message selected by name and text](examples/variants/classify-by-name.json). A temporary window can select a participant or set an inclusive event or time boundary with `through`. Fixed boundaries apply to that read only. |
| `fetch_settings` | [Effective settings by room and participant](examples/variants/settings-by-name.json) |

When a read already accepts `room_id`, `participant_id`, `parent_id` or `author_id`, pass the corresponding selector in `room`, `participant`, `parent` or `author` instead. Supplying both forms in the same argument object is a parameter error. Keep all mutations, saved windows and stored links ID-based. The [tool definition](examples/tool_definitions.json) exposes the same argument choices to hosts.

## Defaults and edge cases

| Case | Contract | Example |
| --- | --- | --- |
| [Missing times](examples/variants/import-without-type.json) | If both times are absent, Nunchi automatically captures `registered_at` once per call for new undated events. | The [question and reaction](examples/variants/excerpt-without-type.json) share a registration time. Their `order` preserves the sequence. [Replay](examples/variants/replay-without-type.json) keeps that time. |
| [Event content](types/records.schema.json) | `content` is optional text. Preserve unfamiliar types, sources, relations and triggers as supplied. | Omit missing text. Preserve an empty string, a caption or a reaction symbol exactly as supplied. |
| [Missing profile](examples/variants/missing-profile.json) | List absent author, explicit mention and viewpoint profiles once per ID in `missing`. Keep the events. A profile with optional fields absent still exists. | A reading for the ID `Codex` can proceed. A name or account that matches no profile returns `not_found`. |
| [Updating metadata](examples/variants/room-clear.json) | Omission preserves a field. Use `clear` with literal field paths to remove values. Use `remove_memberships` to remove room memberships. | `clear: [["metadata", "topic"]]` removes only the topic. Setting the topic to JSON `null` stores that value. |
| [Searching events](examples/search_events.json) | Match literal, case-sensitive text. Include `from_time` and exclude `to_time`. A positive `limit` caps each page. | An event at 10:00 belongs to the interval starting at 10:00. Follow the [cursor](examples/variants/next-page.json) even when the first request omitted `limit`. |
| [Failed assessment](examples/variants/recognition-failed.json) | Report each failed judge inside `result`, even if every judge fails. Reserve a top-level `error` for a failed operation. | A provider failure preserves the target and reports `failed`. A missing required target fails the call before assessment. |
| [Selecting results](examples/variants/recognition-only.json) | Omit `parts` for both addressees and classifications. Supply `parts: []` for recognition and records only. Explicit `dimensions` must contain at least one entry. | With `parts: ["classifications"]`, each addressee assessment reports `unrequested`. |
| [Two targets in a short window](examples/variants/partial-window.json) | Select `offer` and `question` with a window of two. Both recognitions run. | The audience of `offer` and combined target tone fail with `limit_exceeded`. The audience of `question` and excerpt tone over `[reply, question]` succeed. |

## Connections

Each process can define several named connections and optionally select a default endpoint and model. The [connection example](examples/variants/connections.json) registers three destinations without choosing a default. [Judge overrides](examples/variants/connections-by-judge.json) use a local model for recognition and the work gateway for addressee assessment. Another caller using the same store can supply its own credentials for those names.

**Connection definitions.** Define connections in the user file, the process environment or a trusted `configure` call. A definition authorises its base URL for that process. The caller chooses names and destinations. Callers can supply connections at runtime without a file. Only trusted callers should be able to define connections. An ordinary provider selection, a shared store or a local `.env` file cannot authorise a destination.

| Setting | Process environment | User file or `configure` |
| --- | --- | --- |
| Store | `NUNCHI_STORE` | `store_path` |
| Default provider | `NUNCHI_ENDPOINT` and `NUNCHI_MODEL` together | `provider.endpoint` and `provider.model` |
| Named connections | `NUNCHI_CONNECTIONS` as a JSON object | Each `connections` entry requires `url`. The host can set `protocol`, `key_env`, `schema_models` for generative models and `workspace_id` for Anthropic Messages. |

**Precedence.** Resolve the store and default provider independently. Use the process environment, then `.env` in the starting directory, then the user file, then built-in defaults. The first source that supplies either endpoint or model determines the whole pair. Resolve named connections separately. Each process definition replaces the entire file entry of the same name.

**User file.** Use `nunchi/config.toml` below the user configuration directory. On Linux use `$XDG_CONFIG_HOME` or `~/.config`, on macOS `~/Library/Application Support` and on Windows `%APPDATA%`. This example also selects a default.

```toml
store_path = "/home/alice/project/trivia.sqlite"

[provider]
endpoint = "local-chat"
model = "example-model"

[connections.local-chat]
url = "http://localhost:11434/v1"

[connections.personal]
url = "https://gateway.example/v1"
key_env = "PERSONAL_CHAT_KEY"

[connections.work]
url = "https://proxy.example/team/v1"
protocol = "responses"
key_env = "WORK_CHAT_KEY"
schema_models = ["audience-model"]
```

**Protocol per connection.** The host chooses how Nunchi sends a judge’s question and reads the answer. The same model ID can be available through several protocols. Choose the protocol explicitly for each connection. Omitting `protocol` keeps Chat Completions. Nunchi never infers a protocol from a URL or model ID. Supply the base URL including any version prefix. Nunchi appends the operation path.

| `protocol` | Provider interface | POST path | Assessments |
| --- | --- | --- | --- |
| `chat_completions` | Chat Completions | `/chat/completions` | All model judges |
| `responses` | OpenAI Responses | `/responses` | All model judges |
| `anthropic_messages` | Anthropic Messages | `/messages` | All model judges |
| `gemini_interactions` | Google Gemini Interactions | `/interactions` | All model judges |
| `openrouter_decisions` | OpenRouter Decisions | `/decisions` | Classification only |

**Workspace selection.** For [Anthropic Messages](examples/variants/connection-protocols.json), bind `workspace_id` to the connection when the credential needs a workspace. Omit it for a workspace-specific key. Give each workspace its own connection name. A replacement inherits no workspace. The adapter sends the selected workspace header and supplies a bounded `max_tokens` when absent. An explicit positive integer in `options.max_tokens` sets that limit. An invalid limit fails only that job before dispatch. Never forward a workspace selector from judge options.

**Choosing judges.** The [gateway example](examples/variants/connection-protocols.json) sets Chat Completions as the default. The [room settings](examples/variants/classification-providers.json) leave recognition on that default, select Responses for addressees and use Decisions for tone and the custom `brevity` dimension when requested. The two connections on the same gateway need distinct names. Each judge still selects only `endpoint` and `model`. An ambiguous URL or a protocol that cannot perform the assessment fails that judge with `provider_failed` before dispatch.

**Provider selectors.** The same URL rules apply to connection definitions and provider selections, including judge overrides. Use a connection name or an HTTP(S) base URL without user information, query or fragment. Connection names cannot look like URLs. Keep credentials in the environment. Reject an [unsafe provider URL](examples/variants/unsafe-provider.json) with `-32602` before changing settings. Never repeat a rejected value in a diagnostic, response or log. An explicit default also has to resolve locally. Judge overrides may be shared across hosts.

**Generative answers.** List an exact model ID in `schema_models` only after verifying schema enforcement for that model, endpoint and protocol. In the TOML example only `audience-model` on `work` uses it. An unlisted model or an absent or empty list selects JSON text. Validate every answer locally. Never probe, retry or switch protocols or formats on rejection.

**Typed decisions.** Omit `schema_models` for Decisions. Each dimension and scope has its own question and allowed categories. Both `classify` and `request_reading` return the same [classification fields](types/assessments.schema.json) for either method. Only readings also assess excerpt tone. A Choice answer supplies the selected category, its probability as `score` and the method’s reported `confidence`. Use `null` for an unavailable measure. With no individual citations, return an empty judgement-level `records_used`. Keep all records delivered to judges in the top-level list.

**Judge options.** Supply non-secret inference parameters in `options`. Nunchi resolves the options and provider pair independently. The caller can save options before defining a connection. Nunchi checks compatibility when preparing the assessment.

**Credential names.** Reject full names such as `Authorization`, `API_KEY`, `apiKey`, `token` and `access_token`, including [inside arrays](examples/variants/nested-credential.json). The [OptionKey schema](types/settings.schema.json) defines the list. It matches ASCII case variants and spellings with or without hyphens or underscores between words. `max_tokens` remains valid. Check names before writing, reject the entire patch and return only the offending path and safe diagnostic. Keep all option values non-secret. Name validation cannot detect secrets under arbitrary keys.

| When | What happens | What the caller can do |
| --- | --- | --- |
| Saving settings | A [reserved key](examples/variants/reserved-option.json) in [ModelOptions](types/settings.schema.json) rejects the whole change with `-32602`. | Correct the field at `error.data.path`. |
| Preparing a model request | If an option conflicts with the selected protocol’s control of evidence, instructions, output, tools or routing, the affected assessment returns `provider_failed` without a request. | Inspect the effective options and provider with `fetch_settings`. Override the options with `{}` to inherit none. |
| Receiving an answer | An [explicit provider rejection](examples/variants/provider-rejects-option.json) of an option gives `provider_failed` with `reason: "option_rejected"`. | Change the option or choose a compatible model. |

**Example.** Use the [named connections](examples/variants/connection-protocols.json) and [Trivia overrides](examples/variants/classification-providers.json). [Save global addressee options](examples/variants/addressee-options.json), then [inspect the inherited options](examples/variants/inherited-addressee-options.json). Trivia selects Responses, but the inherited `truncation: "auto"` would allow the endpoint to discard evidence. [Only the addressee assessment fails](examples/variants/addressee-option-conflict.json). The other judges receive the full excerpt. The saved settings stay intact.

**Partial answers.** In a shared request, each question identifies the events to assess. With compatible settings, a [refusal for excerpt tone](examples/variants/excerpt-tone-refusal.json) leaves target tone available. A missing, invalid or refused answer gives `invalid_result` for that question. A refusal of the whole response or a truncated or unreadable reply gives `invalid_result` for every dependent question. Nunchi never retries by dropping options, changing format or switching connections.

**Credentials.** Resolve `key_env` only in the calling process environment. Omit it for a connection without a key. Select by name or by an exact, unique base URL. Use a name if several connections share a URL. An unavailable binding or missing required key fails the affected judge with `provider_failed`, without sending data elsewhere. A bare URL never acquires another destination’s credential. Report an unresolved selector on inspection even when its judge is unused.

**Changing stores.** Each accepted call keeps its configuration until completion, including every event of an import. Serialise configuration changes within the process. Publish a new configuration atomically after validation and any requested save succeed. Wait for a successful `configure` reply before submitting a write that depends on it. A new line alone gives no ordering guarantee. If saving fails, return [`1004 storage_unavailable`](examples/variants/save-failed.json) and retain the old settings in memory and on disk.

**Saving settings.** Define and select a connection in the same call. Replacing a name replaces its whole definition, including any workspace. Omitting `protocol` restores Chat Completions. Omitting `key_env` or `schema_models` drops the prior binding or list. Return definitions as supplied, keeping omitted fields absent. An invalid protocol or `schema_models` on Decisions rejects the entire `configure` call with `-32602`. With `save: true`, atomically persist only explicitly supplied non-secret changes. Preserve unrelated entries. Never write or return key values. A failed update leaves both the active and saved configuration unchanged. Judge selections are shared in the store. Connection definitions and credentials stay with the host.

## Connection checks

`configure` selects the default for this process. A supplied endpoint must match one connection by name or by exact base URL. Apply all definitions in the request before checking the selection. Return and persist the selector as supplied. A name follows that connection when its URL changes. A URL continues to select that address and must still have exactly one match. A successful match identifies a destination for the selected pair. It says nothing about the key, model or service availability.

| Starting state and request | Outcome |
| --- | --- |
| No definitions. [Select a misspelled name](examples/variants/unknown-connection.json). | `unknown_connection`. Correct the name or include its definition. |
| [Two protocols share a gateway](examples/variants/connection-protocols.json). [Select the URL](examples/variants/ambiguous-connection.json). | `ambiguous_connection`. [Select a name](examples/variants/select-name.json) to choose the protocol. |
| [Define and select a unique URL](examples/variants/select-url.json). [Move its only connection](examples/variants/default-loses-connection.json). | `unknown_connection`. Replace the default in the same request. Adding a second match would give `ambiguous_connection`. |
| In a fresh process, [define a temporary connection](examples/variants/temporary-connection.json). [Save just its name and model](examples/variants/session-only-connection.json). | `session_only_connection`. [Save the definition and selection together](examples/variants/persist-connection.json) or supply the definition through the environment. |

**Atomicity.** Reject an unresolved selection or a change that breaks a previously unique default with `1001 invalid_input` and `settings_changed: false`. Point to `/params/provider/endpoint` when supplied, otherwise to `/params/connections`. Keep both the process and the file unchanged. An unresolved start-up default does not block unrelated changes or repairs. Explicitly selecting it again requires a match.

**Persistence.** For `save: true` check both the proposed active configuration and the updated file with the same environment definitions, excluding process-only changes. Check a supplied pair even when an environment default would mask it. Protect a previously unique saved default when replacing definitions. If a new selection matches only a temporary definition, return `session_only_connection`. If a change removes a saved default’s only match, return `unknown_connection`. Multiple matches give `ambiguous_connection`. Never copy temporary or environment values into the file implicitly. A later change of environment can change resolution.

**Inspection.** `set_judge_settings` stores a well-formed pair even if this process cannot use it. Each `fetch_settings` provider includes `value`, `source` and `resolution`. One match gives `resolved`. With [no match](examples/variants/inspect-unknown-connection.json) or [several matches](examples/variants/inspect-ambiguous-connection.json), keep the pair and report `unknown_connection` or `ambiguous_connection`. Omit the provider only when no complete pair applies. Inspection makes no network request and returns no key material.

**Execution.** Resolve each required pair again against the configuration captured for that call. A missing or ambiguous connection fails only the affected judge with `provider_failed`, `configuration_error` and `retryable: false`. Check local compatibility and credentials before sending evidence. Never try another destination. A missing key does not erase the pair.

## Start-up and store paths

The same start-up rules apply to `nunchi rpc` and individual CLI operations. Validate configuration before accepting input or opening a store. If supplied, `NUNCHI_CONNECTIONS` must parse as a JSON object matching the [named connection definitions](types/settings.schema.json).

**Validation order.** Parse the sources and validate all connection definitions, even those replaced by name. Apply precedence before checking store paths and default provider selectors. Validate a selected endpoint even if the model is missing. For example, a valid `NUNCHI_STORE` overrides an empty path in valid TOML. Remove the override and the empty path prevents start-up. Invalid TOML prevents both starts.

| Condition | Observable behaviour |
| --- | --- |
| No user file | Continue with the other sources. |
| No default provider specified | Continue without a warning. Recording, fetching and judges with their own providers still work. |
| The selected source supplies only a valid endpoint or only a model | Name the source and missing field on standard error. Continue without a default. Ignore lower-priority pairs, even complete ones. |
| The selected pair is well formed but matches no connection or several | Keep the pair. Warn on stderr with the source, reason and correction. Continue without fallback. A later `configure` can repair it. |
| An existing user file cannot be read or parsed, a connection definition is malformed, `NUNCHI_CONNECTIONS` is invalid, or a selected provider URL or store path is malformed | Identify the source on standard error without printing its contents. Exit non-zero with empty standard output. Accept no calls and leave all stores untouched. |

**Without a default.** Recording and fetching remain available. A model judge that needs the default returns `provider_failed` in its assessment. Other judges run normally. [Effective settings without a default](examples/variants/settings-without-default.json) keep Trivia’s recognition override and omit `provider` wherever no complete pair applies. A successful `configure` returns `provider: null` until a complete default is set. A complete but unresolved start-up pair remains visible. Missing credentials affect execution only. They do not erase a configured pair.

**After start-up.** An [incomplete provider in a call](examples/variants/incomplete-provider.json) rejects the entire `configure` request with `-32602`. Active and saved settings stay unchanged. A complete pair can restore the default for subsequent calls.

**Store paths.** Reject an empty path or an embedded NUL. In `configure` this is `-32602`. Validate syntax and resolve the path without opening the database. If the selected store cannot be opened, the first operation that needs it returns `1004 storage_unavailable`. Never switch silently to another store.

Absolute paths keep their location. Resolve relative paths once, according to the source that supplied the value.

| Source | Base directory |
| --- | --- |
| `store_path` in `config.toml` | Directory containing that file |
| `NUNCHI_STORE` in `.env` | Directory containing that file |
| `NUNCHI_STORE` in the process environment or `store_path` in `configure` | Working directory at process start |
| No path supplied on Linux | `$XDG_DATA_HOME/nunchi/nunchi.sqlite`, defaulting to `~/.local/share/nunchi/nunchi.sqlite` |
| No path supplied on macOS | `~/Library/Application Support/nunchi/nunchi.sqlite` |
| No path supplied on Windows | `%LOCALAPPDATA%\nunchi\nunchi.sqlite` |

`configure` returns the effective absolute path. When the caller supplies `store_path` with `save: true`, persist that absolute path. Saving only connections or a provider leaves the saved path alone.

For example, [save a relative path](examples/variants/save-store.json) from `/home/alice/project`. Restarting from another directory reopens `/home/alice/project/trivia.sqlite` unless a higher-priority source selects another store.

## Supporting records

**Events.** In `fetch`, `related` contains the event’s room, its author when `author_id` is present and the distinct targets in `links`. Return those references even before their records arrive. Mentions and trigger actors remain on the event. [Fetching the edit](examples/variants/fetch-edit.json) points to the [original question](examples/fetch.json). Use [incoming links](examples/fetch_related_events.json) on the question to find edits, deletions and replies.

**Excerpts.** `fetch_excerpt` returns the excerpt directly. `request_reading` and `classify` return it under `excerpt`. Build `missing` from the final returned events and the supplied viewpoint in the same snapshot. Report each unresolved reference once. No profile data is embedded.

| Evidence | Result |
| --- | --- |
| Linked event | Put an unrecorded target in `missing`. A known target beyond the window belongs in `outside`. |
| Participant ID | Check each `author_id`, each ID in `mentions` and the viewpoint ID when supplied. Include a participant reference in `missing` only if its profile is absent. |
| Absent attributes or identity | An existing profile may lack names, roles or other details. Omitted author IDs and text alone provide no reference to check. |
| Failed lookup | Report it in `errors`. A failed lookup cannot establish absence. A required selector that fails to resolve still fails the call. |

**Example.** Alice is the only participant with a profile. She mentions Bob and Charlie replies. The [excerpt](examples/variants/excerpt-before-profiles.json) lists Bob and Charlie as missing. The [reading](examples/variants/reading-before-profiles.json) and [classification](examples/variants/classification-before-profiles.json) for Dana also list Dana. A missing profile never counts as a record supplied to a judge.

## CLI output

Invoke `nunchi <operation>` with the operation’s JSON params on standard input. Each invocation executes that operation and exits. Standard output defaults to text on a terminal and JSON when piped or redirected. Override it with `--format text` or `--format json`. Diagnostics go to standard error. A fatal start-up error exits before the operation and leaves standard output empty, even in JSON mode. `nunchi rpc` retains JSON-RPC framing.

**JSON.** Print the complete value of `result` or the bare `error` object as UTF-8 JSON followed by a newline. Use the operation’s response schema at `$defs/result` for success. For failures use its `error` object, including the code, message and any data. Exit zero for a result, including partial writes or failed judges. Exit non-zero for a rejected call. The operation determines the number of records.

| Example input | JSON stdout | Exit |
| --- | --- | --- |
| [list_rooms](examples/variants/list-by-parent.json) | `[]` | 0 |
| [record_events](examples/variants/record-lookup.json) | `[{"event":{"kind":"event","room_id":"Builds","event_id":"build"},"status":"recorded"}]` | 0 |
| [delete_room](examples/variants/delete-channel.json) | `null` | 0 |
| [fetch](examples/variants/missing-event.json) | `{"code":1002,"message":"Event not found","data":{"code":"not_found","part":"fetch","path":"/params/reference"}}` | Non-zero |

**Text.** Present the same outcome for a human reader. Show excerpt events in order, identify failed import items and distinguish incomplete readings from rejected calls. For example, the [partial import](examples/variants/partial-write.json) can report “Recorded offer and question. Item 2 failed because event_id is missing.” The JSON form preserves all three item statuses. For rejected input, show the field and correction. For a failed setting change, say which values were left intact.

## Records and updates

- IDs are non-empty, case-sensitive strings supplied by the caller. Copy a typed reference into [fetch](examples/fetch.json). An event key includes its room. A membership in `records_used` identifies a participant and a room. Retrieve it through the profile or room member list.
- [Room and participant updates](#updating-rooms-and-participants) merge only supplied fields. A missing kind stays unknown.
- [Write events](examples/record_events.json) in one named room. An item may repeat its room ID for replay. A mismatch fails that item. Timestamps have explicit offsets and up to six fractional digits. Apply the [event ordering rules](#event-evidence). Compare ordered lists as given. Missing event lists mean empty lists.
- An edit or deletion adds an event linked to the original. The shortcuts take the original’s room from its reference. A change can arrive first. [Related events](examples/fetch_related_events.json) distinguish unresolved references from failed lookups. Until explicitly corrected or erased, the original and every supplied revision remain searchable and eligible for later model requests. Use `fetch_related_events` to inspect changes to an original. The excerpt ends at its last target. Inspect `target_changes` for edits and deletion notices, and `newer_events` for room activity. To repair or erase a stored record, use the event administration operations below. An ordinary replay never overwrites data.
- The default [tool list](examples/tool_definitions.json) contains `fetch`, `list_rooms`, `list_participants`, `search_events`, `fetch_related_events`, `fetch_excerpt`, `fetch_settings`, `recognise`, `request_reading` and `classify`. An explicit list replaces it. The caller controls registration.

## Correcting and erasing events

| What happened? | Operation | Effect on the original |
| --- | --- | --- |
| Alice changed her message in the channel. | [Record an edit](examples/record_edit.json) | Keep the original and the revision. |
| The channel reports that Alice deleted it. | [Record a deletion](examples/record_deletion.json) | Keep the original and the separate notice. |
| The importer got the time wrong. | [Correct the event](examples/correct_event.json) | Replace the stored record under the same key. |
| The caller wants the stored question and its revisions removed. | [Erase the event](examples/erase_event.json) | Remove the confirmed records. Reserve their IDs against replay. |

**Correction.** Use [fetch](examples/fetch.json) to retrieve Alice’s question. Copy `result.record` into `expected` and `replacement`. Change just the timestamp in `replacement` from 18:00:08 to 18:00:09. Send both complete records. Omitting an optional field in the replacement removes it. Both records need at least one time. Keep any automatically supplied registration time to preserve it.

| Stored state | Result of `correct_event` |
| --- | --- |
| Already equals the replacement, even if it also equals the expected record | [Retry](examples/variants/retry-correction.json) returns `already_current`. |
| Equals the expected record | Return `corrected`. Preserve incoming links. Rebuild the outgoing links and update ordering and search. |
| Differs from both | [Stale correction](examples/variants/stale-correction.json) returns `1001 event_changed`. Fetch again before deciding whether to reapply the change. |
| Missing or erased | [Missing record](examples/variants/correction-after-erasure.json) returns `1002 not_found`. No event is created. |

[Changing either ID](examples/variants/correction-key-mismatch.json) returns `1001 event_key_mismatch` before comparison. Compare complete values using the same instant and list rules as replay. [Replay after correction](examples/variants/replay-after-correction.json) returns `id_conflict` for the old record and `already_present` for the current one. A correction creates no conversation event.

**Erasure.** In a fresh copy of Trivia, record Alice’s edit and deletion. Use [related events](examples/fetch_related_events.json) to inspect incoming `edits` links. Follow these links through any further edits. Supply the target’s exact reference in `event` and the complete set of other revision references in `revisions`. Use [an empty list](examples/variants/erase-single-event.json) when there are none. Order is immaterial. Each reference includes the room. Only explicitly named records can be erased. Confirmation covers the selected IDs, including their current contents at commit time.

| Condition | Result of `erase_event` |
| --- | --- |
| Supplied set matches the stored revisions | Return `erased`. Remove the target and all confirmed revisions in one transaction. |
| [A revision is missing or unexpected](examples/variants/unconfirmed-revision.json) | Return `1001 revision_set_mismatch`. Inspect the current links. Nothing is removed. |
| [Repeat a completed request](examples/variants/retry-erasure.json) | Return `already_erased`. No further record is removed. |
| Target never existed | Return `1002 not_found`. No ID is reserved. |

[Fetching the erased question](examples/variants/fetch-after-erasure.json) returns `not_found`. Independent replies, quotations and deletion notices keep their own text and outgoing references. [The deletion notice](examples/variants/links-after-erasure.json) now reports the original as missing. A textual copy in another event remains until separately erased.

Keep only the erased keys as replay guards for the life of this store, including after a room is recreated. [Reimporting an erased ID](examples/variants/replay-after-erasure.json) or [adding an edit to it](examples/variants/edit-after-erasure.json) fails with `invalid_input` and reason `event_erased`. Other import items proceed. The same restriction applies to a correction that would add an `edits` link to an erased key.

**Concurrent reads.** Changes apply to reads started after commit. A changed room’s old [search cursor](examples/variants/cursor-after-repair.json) returns `1001 history_changed`. Start a new search. An earlier reading retains its snapshot. If its final target was corrected or erased, [the later-event check](examples/variants/anchor-removed.json) reports `not_found` for that version. No count is inferred.

The guarantee covers the active Nunchi store. Already started calls can still use their snapshot. The operation cannot retract copies held by callers, providers or backups. It does not promise forensic removal from the underlying storage medium. Neither administrative write is in the default tool list.

## Updating rooms and participants

Each `set_room` or `set_participant` call commits all its changes together. Omitted fields survive. A supplied list replaces the corresponding list, except that `memberships` patches individual rooms. Use `clear` to remove a field. Each path is an array of literal keys relative to the record or membership.

| Record | What can change |
| --- | --- |
| Room | Protect `room_id`. Clear `parent_id` to detach the child. Clear `server_id` and `channel_id` like other optional fields. Neither action deletes a room or its events. |
| Participant | Protect `participant_id`. Use `remove_memberships` to remove memberships. Removing an absent membership succeeds without changing the others. |
| Membership | Protect its room and participant keys. Patch or clear roles and metadata within that room. A room may appear only once across membership changes and removals. |

**Existing rooms.** Register a room before using it as a parent or adding or updating a membership. A [missing parent](examples/variants/missing-parent.json) or [missing membership room](examples/variants/missing-membership-room.json) returns `1002 not_found`. The original name and all other fields survive. No placeholder is created. Event authors and link targets can still arrive later.

**Model access.** Participant accounts and free-form profile and membership metadata may reach the configured provider during interpretation, even when the messages omit them.

**Metadata.** Merge nested objects at their leaf paths. Treat a list or JSON `null` as one value. Clearing an absent field is a no-op. Reject the entire change with `1001 invalid_input` if a set and clear path coincide or either is a prefix of the other. The same error applies to [clearing a record key](examples/variants/protected-room-key.json), a cycle, a repeated membership edit, an edit combined with removal of the same membership, or [traversal through a scalar](examples/variants/clear-through-scalar.json), list or `null`.

**Example.** With Community already registered, [create its child Games](examples/variants/child-room.json). [Detach Games](examples/variants/detach-room.json), change the topic title and clear the topic owner in one call. The title and owner are siblings. [Replacing the whole topic while clearing its owner](examples/variants/overlapping-patch.json) fails. The stored topic is unchanged.

## Import failures

Each example uses the same three events. The response depends on when the failure occurs.

| Failure | What `record_events` returns |
| --- | --- |
| [Store cannot open](examples/variants/store-unavailable.json) or fails its initial compatibility check | One `1004 storage_unavailable` operation error. Processing never began. |
| [Destination room is missing](examples/variants/import-room-missing.json) | Each valid item whose transaction cannot find the room fails with `not_found`. No room is created. |
| [Second transaction fails](examples/variants/import-storage-failure.json) | The first commit stands. The second item reports `storage_unavailable`. Attempt the third item independently. |

Validate the envelope before opening the store. After processing starts, validate each event before checking the room. Keep one status per processed item in submission order. A [malformed item](examples/variants/partial-write.json) reports `invalid_input`. The error’s `part` is `events[i]` with a zero-based index. If the import completes, return the full status array.

**Cancelling an import.** An import is one `record_events` call, even in a JSON-RPC batch. Send [a cancellation notification](examples/variants/cancel-import-notification.json) with the import’s request ID. A stopped import returns one `1008 cancelled` error for the original ID. Its `error.data.processed` array contains the final statuses for consecutive items starting at index zero. Include recorded events, exact replays, conflicts and failures. No status is invented for an untouched event.

The first unprocessed index is the array length, including failed items. Before the first item the array is empty. Let a transaction already committing finish and include its outcome. If all items have final statuses, return the normal result. A cancellation notification receives no reply.

| Example | Next action |
| --- | --- |
| [Cancelled after two items](examples/variants/cancelled-import.json) | The first event committed. The second lacks an ID. The third was never attempted. |
| [Resume the import](examples/variants/resume-import.json) | Send the original events from index 2 onwards with a new request ID. |
| [Repair the failed item](examples/variants/repair-import-item.json) | Supply the missing ID and resubmit that event separately. Retain its original timestamp. |

If the import reply is lost, replay the original input with the same event IDs and evidence. Inspect any conflicts or erasures before retrying further.

## Search and context

[Search](examples/search_events.json) intersects the filters. Match literal text case-sensitively. Include `from_time` and exclude `to_time`. Both `before` and `after` exclude the named event. A positive `limit` caps one page. Follow the returned cursor with the same filters and limit until no cursor remains, even if `limit` was omitted. Freeze resolved references, time bounds, last-spoke position and visible imports on the first page. Continuation never reinterprets a renamed participant, a relative interval or a moving latest bound. A cursor for a different query returns `1001` with reason `cursor_mismatch`. A correction or erasure in the same room invalidates an otherwise matching cursor with reason `history_changed`. Never restart a search silently. A successful empty search returns `{"events": []}`.

**Saved defaults.** A room ID can select a window before the room is registered. Use `set_excerpt_window` to save a count, duration, `all` or `since_last_spoke` for one room or globally. A saved `since_last_spoke` rule uses `participant_id`.

**Fixed boundaries.** Pass `through` directly to `fetch_excerpt`, `request_reading` or `classify`. The boundary can be an [event](examples/variants/excerpt-by-time.json) or a timestamp. Attempting to save either returns `-32602` before any lookup or change to settings. For `fetch_excerpt`, reject a boundary on the wrong side of the anchor with `1001 invalid_input`.

| Window value | Selection |
| --- | --- |
| `3` | At most three events. Reactions and notices each count. |
| `{"rule":"duration","duration_ms":60000}` | Up to one minute from the anchor, including the far boundary. |
| `{"rule":"through","endpoint":{"room_id":"Trivia","timestamp":"2026-12-01T18:00:00Z"}}` | Include the specified time or event in the same room. This rule applies to the current read only. |
| `{"rule":"all"}` | All recorded events in the chosen direction. |
| `{"rule":"since_last_spoke","participant_id":"Codex"}` | Backwards only. Start after Codex’s last explicitly typed `message` before the anchor, or at history start if absent. |

An object rule can also set a positive event `limit`. Apply it outwards from the anchor. Backwards includes the anchor. Forwards starts strictly after it. Return chronological events. Readings and direct classifications always look backwards from the last target. Reject an incompatible direction or endpoint with `invalid_input`.

An [excerpt](examples/fetch_excerpt.json) reports the first recorded event independently of its window. When that start is unavailable, check `errors` before treating a null start as empty history. Distinguish `outside` links from `missing` references and lookup `errors`. Keep any extra reply evidence separate. `shortened` records trimming for an assessment input limit.

A [room default naming Codex](examples/variants/room-speaker-window.json) uses Codex’s last message for every viewpoint. In [Trivia](examples/variants/since-last-spoke.json), only Alice’s question remains. Override the window on the request to include the earlier reply.

For a thread stored as a [child room](examples/variants/child-room.json), a reply can link to the opening event in its parent. The [thread excerpt](examples/variants/thread-excerpt.json) keeps the parent event in `outside` even with an unlimited window. Fetch the linked event explicitly for its content.

## Interpreting assessment results

**What a model can receive.** Recognition sees the supplied event, including any IDs or personal details in it. It receives no profile data. For addressees and classifications, including standalone `classify`, a local or remote model may receive the following details alongside the excerpt.

| Source | Fields that may be sent |
| --- | --- |
| Viewpoint, authors and explicitly mentioned participants | `participant_id`, `names`, `kind`, channel `accounts` and any participant `metadata` |
| Their membership in this room | `roles` and any membership `metadata` |
| Additional name matches for addressees | The same profile and room membership fields |

For example, Alice’s account handle and a note in her profile may reach the configured provider even if neither appears in her message. Choose what to store with the intended providers in mind. `records_used` identifies records and gives no field-by-field account of what was sent.

**Perspective.** Compare [Codex](examples/request_reading.json) and [Alice](examples/variants/alice-viewpoint.json) with the same excerpt and settings. Both identify Codex as the addressee. Both tone judgements may stay the same. Assess how each scope comes across to the participant using supplied roles, relationships and involvement. Do not manufacture differences from an ID. A viewpoint can help resolve ambiguous address. It never selects the audience by itself. Direct classification without a participant uses the exchange as observed.

**Omission control.** Supply [`omit_non_conversational: false`](examples/variants/omission-disabled.json) to keep every target eligible, including [this notice at confidence 1](examples/variants/all-omitted.json). Recognition and part selection still apply. The request value overrides the [saved recognition setting](examples/variants/save-omission-policy.json) for one reading. Without an override the scoped value applies, defaulting to true. Setting the threshold to 1 still permits omission at equality.

**Omission.** Evaluate each target independently. Omit it from interpretation exactly when omission is enabled, recognition completed with `non_conversational`, `evidence` has at least one supporting observation, `contradictions` is empty and numeric `confidence` meets or exceeds `omission_min_confidence`. An observation must identify something in the supplied event. Report unavailable information in `gaps`. If a gap prevents a judgement, return `indeterminate`. Neither a gap by itself nor the score changes eligibility.

Compare three fixed recognition results at confidence `1`. A [supported notice](examples/variants/all-omitted.json) stays in context and receives no interpretation. With [no supporting evidence](examples/variants/notice-without-evidence.json), the same event remains eligible for tone classification. In a fresh store, [record an update that includes a request](examples/variants/record-conflicting-notice.json). A [contradiction](examples/variants/notice-with-conflict.json) keeps it eligible too.

**Who was addressed?** A judge can identify a name in the message without knowing its participant ID. Use the IDs available to that judgement. For a written name, consider all stored names and aliases of current members and recorded authors. Match whole names after Unicode normalisation and case folding, including @ forms. Only audience candidates use this matching. Caller selectors stay literal. An explicit mention ID can identify a participant even without a profile. A name alone never creates an ID. If the evidence cannot establish the audience, return `unknown` and any supported alternatives. An ambiguous audience is a completed judgement. An ambiguous caller selector is a lookup error.

For example, [record @codex](examples/variants/record-lowercase-name.json) in place of the capitalised question. The [audience](examples/variants/lowercase-audience.json) can include the silent member named Codex. Keep tied matches together. An attached ending needs a stored alias or other evidence for the ID.

**Changes since the target.** After recording an [edit](examples/record_edit.json) and a [deletion notice](examples/record_deletion.json), [read the original](examples/variants/changed-target.json). The final check returns references to known edits, edits of edits and deletion notices on the target or revisions. These references do not add later text to the excerpt or `records_used`. Empty lists mean the check succeeded and found none. Use `fetch_related_events` for details. A [correction to the first target](examples/variants/changed-first-target.json) invalidates only that version. A failed check reports an error, never two empty lists.

**Provider failures.** A `provider_failed` error carries `reason` and `retryable` on the failed assessment or in `error.data` for a call-level 1005. The caller controls retries. A new request can see newer evidence and incur additional charges.

| Retry unchanged? | Reasons and examples |
| --- | --- |
| `true` | Confirmed [temporary outage](examples/variants/recognition-failed.json) (`service_unavailable`) or temporary throttling (`rate_limited`). Wait before retrying. |
| `false` | Fix an absent or invalid binding (`configuration_error`), [credential](examples/variants/missing-credential.json) (`credential_error`), unsupported judge (`unsupported_task`), [local conflict](examples/variants/addressee-option-conflict.json) (`option_conflict`) or [explicit rejection](examples/variants/provider-rejects-option.json) (`option_rejected`). |
| `null` | [Unclassified failure](examples/variants/provider-unknown.json) (`cause_unknown`). No reliable retry advice. |

Never infer a specific cause from free text alone. Keep `timed_out` with its phase, `invalid_result` and cancellation distinct.

Start each example in a fresh store. Register [the room](examples/variants/named-room.json) and [Alice](examples/variants/named-participant.json). Record [only Alice’s question](examples/variants/record-question-only.json). The text names Codex but supplies no `mentions`. Read it for Alice.

| Additional records before the reading | Result for the same question |
| --- | --- |
| [Codex](examples/variants/named-viewpoint.json) is a member who has never spoken | [One candidate](examples/variants/silent-member.json) can be identified as `p_9`. |
| A [second member](examples/variants/second-codex.json) uses the same name | [Two alternatives](examples/variants/ambiguous-addressee.json) remain. Neither is asserted as the recipient. |
| No matching member or author | [Unknown audience](examples/variants/unresolved-addressee.json) with no known alternatives. |

**Reading scores.** Each completed recognition or classification reports its own `method` and `score_kind`. The method is `rules` for deterministic rules, `model` for a generated answer, `decision` for a typed choice or `hybrid` for a combined judgement. A batch of independent answers retains each answer’s method.

| `score_kind` | Meaning of `score` |
| --- | --- |
| `estimate` | [Estimated support](examples/classify.json) for the chosen category. |
| `probability` | [Probability](examples/variants/decision-score.json) the method assigns to that category. |
| `rule` | Support assigned by a [fixed rule](examples/variants/pipeline.json). |
| `null` | The score is unavailable. Zero is a measured value. |

The two tone examples both return `0.8`. Only the decision example reports a probability. Confidence reports certainty separately. Validate thresholds for the method, model, question and categories in use.

**Custom prompts.** An [addressee prompt](examples/variants/addressee-prompt.json) can ask the judge to distinguish someone named from someone addressed. The most specific prompt replaces inherited guidance for that job alone. Clearing it restores inheritance. It supplements the fixed task. It cannot change the question, answer choices, evidence, subject, instructions for treating conversation as data or response format. A caller who needs another question can define a dimension. An incompatible method fails that job with `provider_failed` before dispatch.

## Assessments and settings

[Recognise](examples/recognise.json) one event in isolation. `settings_for` selects overrides. Exclude profiles, resolved links and locally assigned registration times from recognition evidence. The recognition categories are `conversational`, `non_conversational` and `indeterminate`. Score measures support for the category. Confidence measures certainty. Both range from zero to one. Null means unavailable.

[Classify](examples/classify.json) assesses all targets together, including notices. A [reading](examples/request_reading.json) recognises each target separately. Deduplicate targets and put them in room order. When enabled, omission applies only to supported non-conversational targets whose confidence reaches the minimum. Identify each omission and preserve the event as context. `interpreted_events` identifies the eligible targets even when a requested judge subsequently fails. It and `omissions` partition the targets.

| Output | Interpretation |
| --- | --- |
| `records_used` | One reference per record supplied to a judge that ran. Each judgement’s own list contains the records it relied on. |
| `recognition`, `addressees` | One keyed result per target. Addressees can be participants, the room or an unknown audience with alternatives. |
| `classifications` | One entry per selected dimension for all eligible targets together. Tone in a reading also gets an excerpt entry. The enclosing participant applies to every classification. |
| `target_changes` | One entry per target in order, including omitted targets. Each has `event` and either `edits` and `deletions` reference lists or an `error`. |
| `newer_events` | Count events after the last target in room order. Always return the room’s latest event reference on success. At zero it is the final target. If unavailable, put the error in `newer_events.error` and preserve the rest of the reading. |

Omitting `parts` requests both `addressees` and `classifications`. With `parts: []`, return recognition and records and mark interpretation parts `unrequested`. An explicit non-empty `dimensions` list replaces the defaults. An empty target list or mixed rooms fail the call before any assessment starts. A name missing from the effective dimensions fails only its own requested classification. Report each selected key exactly once. Use the same excerpt for all interpreting judges. Preserve assessment results independently.

[Configure](examples/configure.json) sets a store, defines connections or selects an endpoint and model together. Credentials stay in local host configuration. With `save: false` changes last for this process. [Judge overrides](examples/set_judge_settings.json) persist in the store. Scope `{}` means global. Supply a room, participant or both to narrow it. A clear removes an override. Resolve each field from participant in room, participant, room, global, then configured settings. Resolve the provider pair, each dimension definition and each judge’s options as whole values. A custom dimension supplies its question and categories together. Only tone has an excerpt assessment. The [allowed clear paths](types/settings.schema.json) stop at each indivisible value. Clearing a judge or group removes only that scope’s overrides under it. A clear may also remove a stale excerpt override. Reject overlapping set and clear paths with `1001`.

[Effective settings](examples/fetch_settings.json) include a source per value. Timeout fields count milliseconds. The input limit counts bytes in the shared UTF-8 JSON encoding, with the model’s own allowance checked separately. Window selection uses request, room, global, then built-in precedence. Scores and judgements in these examples are illustrative. Numerical settings, tone categories and provider names are sample inputs. The [evaluation plan](../docs/Nunchi-Plan.md#assessment-evaluation-and-default-selection) determines release defaults.

Compare [Alice’s question](examples/request_reading.json) with [both of Alice’s messages](examples/variants/two-messages.json). In the first reading target tone covers `question` alone. In the second it covers `offer` and `question` together. Excerpt tone always includes Codex’s intervening `reply`. Both readings return all three original messages. The caller draws any conclusions about the exchange.

## Selecting classification dimensions

In `classify` and `request_reading`, omit `dimensions` to use the effective defaults or supply a non-empty list of distinct names to replace them. An empty list returns `-32602`. Every saved default must resolve. A typo in a request never changes the saved list.

| Requested dimensions | Result |
| --- | --- |
| [Classify with tone and tnoe](examples/variants/mixed-dimensions.json) | Tone completes. The entry for `tnoe` fails with `invalid_input` and reason `unknown_dimension`. No judge runs for the typo. |
| [Read with the same two names](examples/variants/reading-mixed-dimensions.json) | Keep recognition, addressees, both tone assessments and evidence. Report one failed entry for `tnoe`. |
| [Classify with only an unknown name](examples/variants/unknown-dimension.json) | Return the targets, excerpt and failed entry. No judge runs, so `records_used` is empty. |

Use the failed entry’s `assessment.error.path` to locate the name in the original request. Its `available_dimensions` lists every built-in and custom name defined at the effective scope, including those outside the defaults. A caller can choose a replacement or define a new dimension. Nunchi never guesses a spelling or reruns the call.

In a reading, `unrequested` takes precedence when classifications are excluded. If all targets qualify for omission, requested classifications remain `omitted`. Otherwise, report each unknown name once against the eligible targets. Only tone gets a separate excerpt assessment.

## Error prevention

Check each rule when its inputs are known. Reject an invalid request before changing state. Check references and dependencies against the proposed state in one transaction. For independent items or assessments, preserve the parts that can succeed. A failure should identify what the caller can correct without exposing rejected values.

| Caller action | Behaviour and recovery |
| --- | --- |
| [Add memberships](examples/variants/missing-membership-room.json) | A missing room rejects the whole profile patch. `1002 not_found` points to the first missing reference, including its array index. |
| [Import a self-linked edit](examples/variants/self-linked-import.json) | Only that item fails with `self_revision`. Other items commit. A different original may arrive later. |
| [Edit](examples/variants/self-edit.json) or [delete](examples/variants/self-deletion.json) using the original event’s own key | The recording status reports `self_revision` at `/params/event_id`. Give the change a distinct ID. |
| [Correct an event to refer to itself as a revision](examples/variants/self-linked-correction.json) | `1001 invalid_input` with reason `self_revision` points to the offending replacement link. The original remains intact. |
| Search with [reversed times](examples/variants/reversed-time-range.json) or [reversed event positions](examples/variants/reversed-event-range.json) | `1001 reversed_range` points to the upper bound. Check offsets or room order. Equal bounds and valid filters with no overlap produce an empty search. |
| [Send a backward rule on a forward read](examples/variants/forward-request-window.json) | `1001 incompatible_window` points to `/params/window/rule`. `window_source` is `request`. |
| [Inherit a backward rule on a forward read](examples/variants/forward-room-window.json) | `1001 incompatible_window` points to `/params/direction`. `window_source` is `room` or `global`. [Override the window for this read](examples/variants/future-events.json) without changing the default. |

**Event identity.** Compare the full room and event IDs on `edits` and `deletes` links, including those in imports and replacements. A link to a different room with the same event ID is a different key. Reject a self-link without storing the change or reserving a new key. The check also applies when the original has yet to arrive.

**Range checks.** Compare explicit `from_time` and `to_time` as UTC instants, including in event selectors. Point to the supplied `to_time`. Resolve `after` and `before` once in room order and point to `before` if reversed. Compare each pair independently. A valid combination can still find no events.

## Recovering from errors

Check the operation outcome first, then each requested item or assessment. A successful call can include individual failures. JSON-RPC, the CLI and tools use the same statuses.

| Situation | What the caller can do |
| --- | --- |
| [Invalid parameter](examples/variants/invalid-params.json) or [conflicting changes](examples/variants/overlapping-patch.json) | Correct the indicated field and resubmit the request. Validation happens before any change. |
| [Ambiguous lookup](examples/variants/multiple-targets-ambiguous.json) | Replace the indicated selector with a candidate reference. No assessment has run. Keep all other targets. |
| [History changed](examples/variants/cursor-after-repair.json) | Restart without the cursor. A correction or erasure can change the results already seen. |
| [Correction no longer current](examples/variants/stale-correction.json) | Fetch the event and compare it with the source again. |
| [Revision set changed](examples/variants/unconfirmed-revision.json) | Inspect all incoming edits again before confirming the new set. |
| [Changed search](examples/variants/cursor-mismatch.json) | Restore the original query and limit to resume. Removing the cursor starts a fresh search and can include new imports. |
| [Cancelled import](examples/variants/cancelled-import.json) | Resume at the length of `error.data.processed`. Inspect the earlier statuses for individual failures or conflicts. |
| [Unknown dimension in a reading](examples/variants/reading-mixed-dimensions.json) | Check the failed entry’s `available_dimensions`. Keep the valid results. |
| [Partial import](examples/variants/partial-write.json) | Correct the failed item and submit it alone. If acknowledgement was lost, replay the original events with the same IDs and evidence. |
| [Failed judge](examples/variants/partial-reading.json) or [unavailable event count](examples/variants/room-replaced.json) | Keep completed results. A failed count appears in `newer_events.error`. A new reading can see different evidence and incur another model call. |
| [Option conflicts with the selected connection](examples/variants/addressee-option-conflict.json) | Inspect the [effective options and their source](examples/variants/inherited-addressee-options.json). Correct them at that scope or override them for the affected judge. No request was sent for that judge. |
| [Option rejected by the provider](examples/variants/provider-rejects-option.json) | Inspect the judge’s effective options and source with `fetch_settings`. Only dependent jobs fail. Nunchi never drops a parameter, switches models or retries automatically. |

**Missing records.** Every call-level `1002` and `1009` identifies the first unresolved input with `error.data.path`. For a missing destination room, a recording failure points to `/params/room_id` on import or `/params/original/room_id` on a shortcut. Later changes to evidence during a reading remain part failures.

**Locating invalid input.** For `-32602` (shape) and `1001` (domain rule), use `error.data.reason` and `error.data.path`. Use the message for human guidance. The reason is stable across wording changes. The path is a JSON Pointer relative to one request, even in a batch. For a missing field, point to its closest supplied container. An empty pointer means the request itself. For CLI and tool arguments, remove the leading `/params`. For an invalid import item use the same fields in that item’s error. A caller can use the pointer to correct its original input without exposing it in the error. Keep credentials, rejected values and raw provider errors out of diagnostics.

**Connection errors.** If the connection name itself is invalid, return `-32602`, `invalid_parameter` and `/params/connections`. A URL pasted as a name can contain credentials. Never echo a rejected name, even in the pointer. If the name is valid, point to the offending field under that name. Escape `~` as `~0` and `/` as `~1`.

| Rejected input | `error.data.path` |
| --- | --- |
| [Invalid connection name](examples/variants/invalid-connection-name.json), including an empty name | `/params/connections` |
| [Invalid URL for a valid name](examples/variants/invalid-connection-url.json) under `work/eu~1` | `/params/connections/work~1eu~01/url` |

Both failures return `settings_changed: false` and preserve active and saved settings.

**Changing settings.** Submit related changes together. Nunchi checks the combined effect of `set` and `clear` before committing. A rejected change leaves the previous settings intact. A valid clear of an absent override succeeds. Use `fetch_settings` to see the inherited value and source. Neither a clear nor a suggestion edits any other scope.

| Example | Recovery |
| --- | --- |
| [Clear only the model](examples/variants/partial-provider-clear.json) | To inherit the pair, use [the suggested path](examples/variants/clear-provider.json) as one entry in `clear`. To replace it, supply both endpoint and model. Start from [Trivia’s provider and timeout](examples/set_judge_settings.json). The timeout survives either change. |
| [Remove a dimension still in use](examples/variants/dimension-in-use.json) | Start with [Trivia’s defaults](examples/variants/custom-dimension.json). If a broader definition remains, clearing the local one restores it. Otherwise `affected_defaults` lists the source scopes and dimensions that would break. [Change the list and clear the definition together](examples/variants/remove-dimension.json). Repair defaults at other scopes first. |
| [Unsupported excerpt setting](examples/variants/unsupported-scope.json) | Only tone supports excerpt settings. Choose `targets` only if the selected messages are the intended subject. The [execution failure example](examples/variants/unsupported-scope-reading.json) assumes a stale excerpt override for brevity. It shows a failed job alongside the valid results. An unrequested judge’s settings cannot fail a reading. |
| [Delete by ID without a profile](examples/variants/delete-without-profile.json) | Remove any memberships and participant overrides, including room-specific ones. Repeating the deletion returns `null`. Past events keep their author IDs. |

## Errors and partial results

| Failure | Caller sees |
| --- | --- |
| [Protocol](types/rpc.schema.json) | `-32700` malformed JSON, `-32600` invalid request, `-32601` unknown method, `-32602` invalid parameter shape or `-32603` internal failure. |
| [Operation](../docs/Nunchi-Design.md#errors) | `error.code` from 1001 to 1009, a safe message, the stable name in `error.data.code` and method in `error.data.part`. |
| [Import item](examples/variants/partial-write.json) | One status per processed input position. A failed item has a named error. A replay conflict has status `id_conflict` and leaves the original intact. |
| [Assessment](examples/variants/partial-reading.json) | `completed` with a value, `failed` with a named error, `omitted` with a reason, or `unrequested`. A timeout includes phase `queue` or `execution`. |

[Recovery by operation](#recovering-from-errors) covers corrections and safe retries. Use the most specific documented reason. Use `invalid_parameter` for other parameter errors and `domain_rule` for other invalid input. Additional reasons may appear. Callers can always handle the numeric code. When the provider explicitly identifies an unsupported inference option, report `option_rejected` on the affected `provider_failed` part. Never infer this reason from an unknown failure.

**Settings errors.** Each case below returns `settings_changed: false`. A suggested clear is one path, relative to the scope, for the caller to review. Never apply it automatically.

| Attempt | Reason | Recovery data |
| --- | --- | --- |
| Clear part of a provider pair | `incomplete_provider_override` | `suggested_clear` for the pair |
| Clear one option | `partial_options` | `suggested_clear` for the options object |
| Clear part of a dimension | `partial_dimension` | `suggested_clear` for its definition |
| Clear a default list entry | `partial_default_dimensions` | `suggested_clear` for the list |
| Set a reserved option | `reserved_option` | `path` to the key |
| Select an unsupported scope | `unsupported_scope` | `allowed_scopes` for that dimension |
| Leave a default undefined | `undefined_default_dimension` | `affected_defaults` with each source scope and dimension once |

Undefined defaults depend on stored state and return `1001`. The other rows describe parameter errors and return `-32602`.

When the operation succeeds, return judge failures inside `result` even if all requested assessments fail. The same rule applies to a single `recognise` call.

An invalid `record_events` envelope fails before any writes. Its array accepts arbitrary items at dispatch, including in the tool schema. Validate each item separately against [EventInput](types/records.schema.json) and continue after failure. Reject an active duplicate request ID with a null response ID and preserve the original call.

Cancellation is a notification. Send one final reply to the original request. Preserve committed records. Ignore notifications other than cancellation. Return a single array for a non-empty batch of calls, excluding notifications. Send nothing for an all-notification batch.

## Examples by scenario

[Identification examples](#identifying-records) · [Ambiguous matches and retries](#ambiguity-and-retries)

The Trivia walkthrough uses IDs throughout. Record [Alice](examples/set_participant.json) and [Codex](examples/variants/second-participant.json) in the [room](examples/set_room.json), then [record three messages](examples/record_events.json). Compare [the excerpt](examples/fetch_excerpt.json), [recognition](examples/recognise.json), [classification](examples/classify.json) and [the reading](examples/request_reading.json) before the edit and deletion. The variants below are independent scenarios.

| Scenario | Exchanges |
| --- | --- |
| Same build result, separate stores | [Record automatic notice](examples/variants/record-pipeline.json) → [recognise](examples/variants/pipeline.json) · [Record lookup reply](examples/variants/record-lookup.json) → [recognise](examples/variants/lookup.json) · [Withhold trigger](examples/variants/record-trigger-missing.json) → [recognise](examples/variants/trigger-missing.json) |
| Recording | [Malformed envelope](examples/variants/invalid-params.json) · [Malformed item](examples/variants/partial-write.json) · [Replay and conflict](examples/variants/replay.json) |
| Record changes | [Clear metadata](examples/variants/room-clear.json) · [Remove membership](examples/variants/remove-membership.json) · [Protect history](examples/variants/history-protected.json) |
| Retrieval | [Next page](examples/variants/next-page.json) · [Missing event](examples/variants/missing-event.json) · [Original missing](examples/variants/missing-original.json) · [Original outside window](examples/variants/outside-window.json) |
| Time and limits | [Since last spoke](examples/variants/since-last-spoke.json) · [Forward excerpt](examples/variants/future-events.json) · [Input shortened](examples/variants/shortened.json) · [Protected evidence exceeds window](examples/variants/window-too-small.json) |
| Recognition and omission | [Judge failed](examples/variants/recognition-failed.json) · [Interpretation still attempted](examples/variants/reading-after-failure.json) · [Mixed targets](examples/variants/mixed-targets.json) · [All omitted](examples/variants/all-omitted.json) |
| Reading | [Partial timeout](examples/variants/partial-reading.json) · [Missing profile](examples/variants/missing-profile.json) · [Later message](examples/variants/later-message.json) · [Room replaced](examples/variants/room-replaced.json) |
| Domain errors | [Empty targets](examples/variants/empty-targets.json) · [Mixed rooms](examples/variants/mixed-rooms.json) |
| Settings | [Override](examples/variants/override.json) · [Clear](examples/variants/restore-inheritance.json) · [Effective values](examples/variants/restore-observed.json) · [Custom dimension](examples/variants/custom-dimension.json) · [Clear window](examples/variants/clear-window.json) |
| Protocol | [Batch](examples/variants/batch.json) · [Cancellation notification](examples/variants/cancel-notification.json) · [Original call cancelled](examples/variants/cancelled.json) |

[Back to operations](#operations)

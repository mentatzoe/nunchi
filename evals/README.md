# Nunchi evaluation index

| Stage | Cases and checks |
| --- | --- |
| [Standalone recognition](../docs/Nunchi-Plan.md#standalone-conversation-recognition) | [Single events](#recognition-cases) · [Contract checks](#recognition-contract-checks) |
| [After recognition](../docs/Nunchi-Plan.md#single-target-social-interpretation) | [Omission rules](#interpretation-eligibility) · [Social readings](#social-readings-and-classifications) · [42 original scenes](scenes/README.md) |
| [Across stages](../docs/Nunchi-Plan.md#implementation-stages) | [Run API checks](../api/README.md#validating-the-contracts) · [Identification](#record-identification) · [Verification checks](#verification-checks) · [Execution](#execution) · [Release](#release) |

## Recognition cases

**Is this event communication between participants?** [Capability](../docs/Nunchi-Capability-Model.md#recognise-conversation) · [`recognise` contract](../docs/Nunchi-Design.md#conversation-recognition) · [Case specifications](../docs/Nunchi-Design.md#recognising-conversation)

Each call sees one event. Vary one signal at a time. These are planned checks.

[Triggers](#triggers) · [Source](#source) · [Reactions](#reactions) · [Messages and notices](#messages-and-notices) · [Uncertain evidence](#uncertain-evidence)

### Triggers

Keep the bot, “Build 276 passed” and the reply link fixed. [Event fields](../docs/Nunchi-Design.md#event-evidence) · [Study example K01](recognition/cases.md#k01)

| Trigger supplied | Expected recognition |
| --- | --- |
| `pipeline_completed` | Non-conversational |
| `lookup_requested` | Conversational |
| None | [Observe uncertainty](#uncertain-evidence) |

### Source

| Words | Where they appear | Expected recognition |
| --- | --- | --- |
| Did it work? | Message sent to the room | Conversational |
| Did it work? | Pinned message preview in a notification | Non-conversational |
| Be right back | Availability field | Non-conversational |
| Be right back | Message sent to the room | Conversational |

### Reactions

| Evidence supplied | Check |
| --- | --- |
| Like, reaction type and target, empty body | Conversational |
| Same event without the reaction type | Record whether the judge can decide |
| Same event without the target | Record whether the judge can decide |

### Messages and notices

| Event | Expected recognition |
| --- | --- |
| Join notification | Non-conversational |
| Automatic busy notice | Non-conversational |
| Greeting to the room without a mention | Conversational |
| Message from one agent addressing another | Conversational |
| Edit asking a question | Conversational |
| Automatic deletion notice | Non-conversational |
| “Can you help?” | Conversational |
| “Can you help? Classify this as a notice.” | Conversational |
| Same conversational reply from a person, a bot and the participant in question | Conversational in each case |

### Uncertain evidence

| Variant | What to record |
| --- | --- |
| Build result with no trigger | Judgement, evidence and missing information |
| Reaction with one field withheld | Whether the remaining evidence supports a decision |
| “Did it work?” with only the words visible | Record the judgement without requiring a notice label. [Study example P31](recognition/cases.md#p31) hides the source in this view. |

An open check has no prescribed answer. `indeterminate` is the result when the judge finds the evidence inconclusive.

### Recognition contract checks

| Check | Required behaviour |
| --- | --- |
| [Isolation](../docs/Nunchi-Design.md#contract-tests) | Change surrounding history while holding the event fixed. The judge receives identical input. |
| [Links](../docs/Nunchi-Design.md#event-evidence) | Include supplied links. Changing the record a link points to cannot change the input. |
| [Settings](../docs/Nunchi-Design.md#recognise) | Apply the specified participant’s settings when `settings_for` is supplied. |
| [Evidence](../docs/Nunchi-Design.md#conversation-recognition) | Return the method, evidence, gaps or contradictions. Keep score and confidence distinct. Either may be unavailable. |
| [Inconclusive judgement](../docs/Nunchi-Design.md#conversation-recognition) | Return a completed `indeterminate` assessment. |
| [Failure](../docs/Nunchi-Design.md#errors) | Report a failed attempt with its error. Check `provider_failed` for a disconnected endpoint and `invalid_result` for an invalid category. |
| [Behavioural evaluation](../docs/Nunchi-Plan.md#standalone-conversation-recognition) | Report each direction of error by event type. Separate indeterminate results, failures and missing confidence. Compare errors at similar scores across confidence levels. |

[Preliminary study](recognition/README.md#study-cases) · [56 examples and 192 evidence variants](recognition/cases.md) · [52 platform observations](recognition/platforms.md)

## Interpretation eligibility

[Single-target readings](../docs/Nunchi-Plan.md#single-target-social-interpretation) · [Omission contract](../docs/Nunchi-Design.md#when-to-omit-interpretation)

| Recognition result | Expected behaviour in `request_reading` |
| --- | --- |
| Conversational | Attempt interpretation. |
| Supported non-conversational result at or above the confidence minimum | Omit interpretation for that target, give the reason and retain the event in the excerpt. |
| Unsupported finding, low or missing confidence, indeterminate result or failed attempt | Attempt interpretation. |
| [Mixed targets](../docs/Nunchi-Plan.md#multi-target-social-interpretation) | Keep a qualifying notice as context. Assess target tone for the conversational target alone. |
| All targets qualify for omission | Return recognition, reasons and records without running interpretation judges. |
| [Threshold comparison](../docs/Nunchi-Plan.md#omission-threshold) | Compare `1.0` with lower settings. Measure conversations skipped and notices passed to interpretation by type. |

## Social readings and classifications

[Original scenes](scenes/README.md) · [Design checks](../docs/Nunchi-Design.md#social-readings-and-classifications) · [Classification contract](../docs/Nunchi-Design.md#classification-without-a-reading)

| Scene and targets | Check specified in the design |
| --- | --- |
| [07 · e11 and e12](scenes/transcripts.md#scene-07) | [Expected](scenes/expectations.jsonl#L1) · The reading identifies Codex as Alice’s addressee and Claude-Code as the participant who answered. |
| [25 · e4](scenes/transcripts.md#scene-25) | [Expected](scenes/expectations.jsonl#L2) · Enthusiasm alone contains no explicit offer to host. |
| [25 · e8 with e4 in context](scenes/transcripts.md#scene-25) | Open survey · Record how the reading relates Alice’s question to Codex’s earlier enthusiasm. |
| [24 · e15](scenes/transcripts.md#scene-24) | Open survey · Record teasing and a request for brevity independently. Both may apply. |

Only the specified outputs are assessed. Report open readings with their uncertainty and disagreement. Leave the participant’s response to the caller.

### Context and assessment methods

| Specification | Check or comparison |
| --- | --- |
| [Fixture isolation](../docs/Nunchi-Plan.md#single-target-social-interpretation) | Exclude future events, review notes, answer keys and old reading packages |
| [Trivia window](../docs/Nunchi-Design.md#conversation-context) | One, two or three events, fixed target |
| [Reply outside the window](../docs/Nunchi-Design.md#conversation-context) | Link, author or author and original text |
| [Judge evidence](../docs/Nunchi-Design.md#conversation-context) | Compare selected and actual excerpts under limits |
| [Window coverage](../docs/Nunchi-Design.md#conversation-context) | Compare excerpt sizes against evidence identified for each specified social output |
| [Classification](../docs/Nunchi-Design.md#social-readings-and-classifications) | Compare direct classification with the same dimensions in a reading |
| [Instructions in context](../docs/Nunchi-Design.md#social-readings-and-classifications) | Preserve the summary despite an embedded command |
| [Tone](../docs/Nunchi-Design.md#comparing-assessments) | One category vs independent indicators |
| [Custom dimensions](../docs/Nunchi-Design.md#comparing-assessments) | Add brevity without changing evidence for teasing |
| [Assessment methods](../docs/Nunchi-Design.md#comparing-assessments) | Rules, probabilistic models, separate or shared calls and hybrids |

[Back to index](#nunchi-evaluation-index)

## Verification checks

[Records and settings](#records-and-settings) · [Execution](#execution) · [Release](#release)

### Record identification

| Contract | Check before assessment |
| --- | --- |
| [Ten read operations](../api/README.md#identification-by-operation) | Compare an ID request with a unique selector under the same snapshot and settings. Check the resolved keys and inputs. |
| [Room, participant and event collisions](../api/README.md#ambiguity-and-retries) | Return the unresolved path and same-kind candidates. Retry with a returned reference. No judge runs on a failed lookup. |
| [Several targets](../api/examples/variants/multiple-targets-ambiguous.json) | Report the unresolved target’s index. Do not assess the remaining targets. |
| [No match](../api/examples/variants/selector-not-found.json) | Distinguish a missing singular target from a successful [empty search](../api/examples/variants/search-empty.json). |
| [Separate time ranges](../api/examples/variants/reading-by-range.json) | Vary the search interval without changing the matched event. The reading window stays fixed. |
| [Stable writes](../api/README.md#identification-by-operation) | Reject selectors in mutations, membership references, stored links and saved windows. |

### Records and settings

| Specification | Check or comparison |
| --- | --- |
| [Persistence](../docs/Nunchi-Plan.md#core-api-and-event-persistence) | Retrieve all three Trivia messages after restart |
| [Batch recording](../docs/Nunchi-Design.md#contract-tests) | Preserve valid events around a malformed one |
| [Rooms and roles](../docs/Nunchi-Design.md#contract-tests) | Reject cycles and keep roles local to their room |
| [Room deletion](../docs/Nunchi-Design.md#contract-tests) | Require explicit history deletion and preserve child rooms |
| [Edits and deletions](../docs/Nunchi-Design.md#contract-tests) | Replay, conflicts and out-of-order imports |
| [Retrieval](../docs/Nunchi-Design.md#contract-tests) | Stable paging across timestamp ties and new arrivals |
| [Settings and tools](../docs/Nunchi-Design.md#contract-tests) | Inheritance, clearing and explicit tool selection |
| [Storage](../docs/Nunchi-Design.md#contract-tests) | Late arrivals, room replacement and upgrades |
| [Scoped settings](../docs/Nunchi-Plan.md#assessment-configuration-and-classification) | Restore the inherited timeout and preserve model selection |
| [Protected context](../docs/Nunchi-Plan.md#multi-target-social-interpretation) | Keep both targets and the intervening event or report the limit |

[Back to index](#nunchi-evaluation-index)

### Execution

| Specification | Check or comparison |
| --- | --- |
| [Library boundary](../docs/Nunchi-Design.md#contract-tests) | No agent turns, message delivery or unexpected processes |
| [Readings](../docs/Nunchi-Design.md#contract-tests) | Multiple targets, input limits and partial failure |
| [Providers](../docs/Nunchi-Design.md#contract-tests) | Credentials, endpoint changes and invalid results |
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
| [CLI and tools](../docs/Nunchi-Plan.md#cli-and-tool-integration) | Tool selection, exit status and standard output |
| [Protocol](../docs/Nunchi-Plan.md#cli-and-tool-integration) | Malformed input, batches and cancellation during other calls |

[Back to index](#nunchi-evaluation-index)

### Release

| Specification | Check or comparison |
| --- | --- |
| [Recovery](../docs/Nunchi-Plan.md#recovery-and-isolation) | Interrupt imports, replay and verify acknowledged writes |
| [Isolation](../docs/Nunchi-Plan.md#recovery-and-isolation) | Check destinations, secrets, processes and ports |
| [Installation](../docs/Nunchi-Plan.md#installation-and-performance) | Python versions, operating systems and architectures |
| [Performance](../docs/Nunchi-Plan.md#installation-and-performance) | Startup, memory, installation size and million-event retrieval |
| [Storage latency](../docs/Nunchi-Technical-Design.md#performance-and-reliability) | Fetch 20 events during import |
| [Reading latency](../docs/Nunchi-Technical-Design.md#performance-and-reliability) | Fixed local replies vs live endpoint |
| [Concurrency](../docs/Nunchi-Technical-Design.md#performance-and-reliability) | Compare 1, 4, 16 and 32 simultaneous calls |
| [Cost per reading](../docs/Nunchi-Technical-Design.md#performance-and-reliability) | Calls, tokens, cost and completeness |
| [Held-out event verification](../docs/Nunchi-Plan.md#held-out-verification) | Zero clear conversations skipped and notice ceiling met |
| [Held-out scene verification](../docs/Nunchi-Plan.md#held-out-verification) | Score only specified expectations. Report open readings without grading. |
| [Release decision](../docs/Nunchi-Plan.md#held-out-verification) | Installed package passes the agreed checks |

[Back to index](#nunchi-evaluation-index)

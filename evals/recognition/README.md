# Conversation recognition study

Can the same words be a status notice in one event and a conversational reply in another? A preliminary study on 18 December 2026 varied which evidence two AI reviewers saw. Run `python evals/recognition/report.py` from the repository root to reproduce the counts from the saved judgements.

| Question | Result |
| --- | --- |
| Did both reviewers recognise a constructed notice with high confidence from its text alone? | 1 of 16 |
| With the supplied action or source field? | 16 of 16 |
| Did both reviewers distinguish both members of a matched notice and reply pair with high confidence? | 7 of 12 |

These are exploratory observations. The cases and answers are already known. Keep them in development and reserve independent examples for release verification.

## Data

- [Inputs](inputs.jsonl) contains 56 constructed cases with 192 views. Each view contains only the information available to the reviewers. For example, K01 keeps the text and reply link constant while varying the event that produced the message. The view name and case ID belong to the experiment.
- [Observations](observations.jsonl) contains reference codes and reviewer decisions by case and view. Keep this file separate from judge inputs.
- [Platform results](platform-results.jsonl) preserves the review outcomes for 52 selected items across eight platforms. The source messages, handles and private links are excluded from this public extract.

`C` means conversation, `N` means notice, `?` leaves the answer open and `X` marks an unresolved reference. `I` means the reviewer abstained. Suffixes `H` and `L` denote high and low reported confidence. Neither reviewer confidence nor agreement establishes accuracy in production.

## Using the evidence

The view fields describe the experiment. Translate `text` to event content, a supplied `field` to source, `producer_event` to trigger kind and an explicit relationship to an event link. Preserve missing information. Avoid treating bot authorship, a reply link or a question mark as decisive. See the [recognition contract](../../docs/Nunchi-Design.md#conversation-recognition).

## Replay the local recognition methods

From the repository root, with the installed `nunchi` command on your path, run
`python -m evals.recognition.run`. It prints JSON counts for two input mappings
and two local methods. Run `python -m pytest evals/recognition/test_run_recognition.py`
to check the adapter and replay.

The runner starts `nunchi rpc` with a temporary store and an empty endpoint list.
For each view it compares `recognise` with recognition inside `request_reading`
at a minimum confidence of 1.0. It checks the omission reason and eligibility
against the decision. A mismatch stops the run. The reading selects one event
and requests no interpretation parts. Retained notices count events eligible
for interpretation. No interpretation or provider calls occur.

Both mappings copy text, supplied event types, fields, producer events and
explicit reply targets. The adapter supplies a random event ID, a fixed
timestamp and `unknown` when the required type is absent. An author kind alone
cannot identify a participant. A reply without a target ID cannot form an
event link. Both details stay outside the recorded event. The adapter creates
no missing authors, link targets or triggers. The runner reads the references
only after all decisions finish. Case IDs, view names and reviewer decisions
stay out of the requests.

**Literal** preserves source and trigger names. **Normalised** applies only
the following translations in the evaluation adapter. Other identifiers,
including `sync.completed`, `gateway.check` and `service.health.status`, retain
their original meanings.

| Supplied evidence | Normalised value |
| --- | --- |
| Producer `ci.pipeline.completed` | `pipeline_completed` |
| Producer ending in `.lookup` | `lookup_requested` |
| Field `availability.customStatus` or `availability.status` | `availability` |
| Field `diagnostic.lastQueryPreview`, `pin_notice.pinned_message_preview` or `deletion_notice.deleted_text_preview` | `preview` |

### Development results

Each run covers 78 conversation views, 84 notice views and 30 open views.
Correct, incorrect and labelled abstentions cover the 162 labelled views.
Overall abstentions count every `indeterminate` decision, including open views.

| Mapping and method | Correct | Incorrect | Labelled abstentions | Overall abstentions | Missing confidence | Conversations omitted | Notices retained |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Literal rules | 20 | 12 | 130 | 148 | 192 | 0/78 | 84/84 |
| Literal probabilistic | 20 | 12 | 130 | 148 | 192 | 0/78 | 84/84 |
| Normalised rules | 36 | 12 | 114 | 132 | 176 | 0/78 | 78/84 |
| Normalised probabilistic | 36 | 12 | 114 | 132 | 192 | 0/78 | 84/84 |

All 768 comparisons agreed with zero failed assessments. Normalised rules
omitted six notices. The probabilistic candidate uses hand-set weights and
reports no confidence, so every event remains eligible. These are repeated
views of known development examples. They cannot establish a release
threshold or estimate performance on independent conversations.

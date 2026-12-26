# Conversation recognition study

[Case index](../README.md#recognition-cases) · [Evidence variants](cases.md) · [Platform results](platforms.md)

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

# Conversation scenes

[Scene index](../README.md#conversation-scenes) · [Development transcripts](development.md) · [Reserved transcripts](reserved.md)

These fixtures reconstruct 42 fictional group chats from the approved transcripts in *Nunchi scene alignment*, revision 0.19. They contain 393 events. The three-message Trivia walkthrough belongs to the design examples. Scene 25 retains all eight original events.

## Running a case

Run the fixture checks from the repository root with `python -m unittest evals.scenes.test_load`. They check the data locally without calling a judge.

```python
from evals.scenes.load import read_cases

for item in read_cases():
    case = item["case"]
    inputs = item["input"]
    assert inputs["events"][-1]["event_id"] == case["targets"][-1]
```

Use a fresh store for each case. Create the room from `input.room`, register the profiles from `input.participants` in that room and record `input.events` in order. Each case supplies the participant and target IDs for a reading. Keep the evaluation question, coverage annotations and expected answer out of the room and judge evidence. Recognition sees one event. Interpretation can use the chosen window up to the last target.

The loader returns independent copies of the available history. For example, `25-offer` ends at `e4`, while `25-hosting` ends at `e8`. Loading the whole transcript first would expose future messages to the early case.

## Data and evaluation choices

| File | Contents |
| --- | --- |
| `inputs.jsonl` | One full transcript per scene, with room context and participant profiles. |
| `cases.jsonl` | One question per case. The final target sets the evidence cutoff. `relevant_event_ids` identifies messages to track when comparing windows. |
| `expectations.jsonl` | The two checks specified in the design. Scene 07 checks whom Alice addressed and who answered. Scene 25 checks for an explicit offer to host. |

The questions adapt the scene descriptions and the current design to reading a conversation. Targets and relevant event selections are evaluation choices. The 49 open surveys have no answer key. In particular, scene 24 asks about teasing and brevity separately, so both interpretations can apply.

The default development split has 42 cases across 34 scenes. Save `read_cases(split="reserved")` for final verification. It contains nine surveys across eight scenes, grouped by shared exchanges about Carol joining the chat (34, 53, 54), the sandwich argument (42, 44, 52) and competing requests in the design team (48, 55). These splits were chosen for this evaluation. The reserved cases have no predetermined social outcomes.

## Source decisions

- Individual scene tabs mark 42 scenes approved, matching the published count. The index still lists 49 and 52–55 as under review. The individual tabs determine inclusion. Scene 51 was discarded.
- Scene numbers and event IDs are preserved. Each scene gets its own room so repeated channel names never join histories. The fixture names serve as participant IDs. Room descriptions omit evaluation instructions and later outcomes.
- UTC timestamps use each transcript’s time origin and signed offsets. Two explicit reaction annotations become a reaction and a `reacts_to` link. The emoji remains the content. Written mentions stay in the original message text. The transcripts supply no separate mention lists.
- Only the dialogue, room context, cast and timing enter the conversation inputs. Scene 24 includes two long player traces pasted by Hermes as dialogue. Historical execution settings, generated readings and evaluation commentary are excluded.

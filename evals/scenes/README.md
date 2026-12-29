# Conversation scenes

[Evaluation index](../README.md) · [Social reading checks](../README.md#social-readings-and-classifications) · [Transcript data](inputs.jsonl)

42 approved scenes from *Nunchi scene alignment*, revision 0.19. Select a title to read the scene and its original review notes.

These scenes belong to social interpretation, after [standalone recognition](../../docs/Nunchi-Plan.md#standalone-conversation-recognition) has been verified. The notes describe the participant in the original study. Only the [library contracts](../../docs/Nunchi-Design.md#social-readings-and-classifications) define checks on Nunchi’s output.

| Scene | Original title | Protagonist |
| --- | --- | --- |
| 03 | [Story across messages](transcripts.md#scene-03) | Claude-Code |
| 06 | [Never mind while composing](transcripts.md#scene-06) | Claude-Code |
| 07 | [Addressed, but a peer answers](transcripts.md#scene-07) | Codex |
| 08 | [A complaint reopens an unanswered question](transcripts.md#scene-08) | Codex |
| 13 | [Another question while answering](transcripts.md#scene-13) | Claude-Code |
| 14 | [Venting without wanting solutions](transcripts.md#scene-14) | Hermes |
| 15 | [Technical thinking aloud, no solutions yet](transcripts.md#scene-15) | Hermes |
| 16 | [A peer fulfils your commitment](transcripts.md#scene-16) | Claude-Code |
| 17 | [A nod leaves a complaint unsettled](transcripts.md#scene-17) | Claude-Code |
| 18 | [A complaint about not being heard](transcripts.md#scene-18) | Claude-Code |
| 21 | [A matter of taste treated as settled](transcripts.md#scene-21) | Hermes |
| 22 | [An announcement that shares relief](transcripts.md#scene-22) | Codex |
| 23 | [Someone else explains the protagonist's choice](transcripts.md#scene-23) | Codex |
| 24 | [Teasing or a hint to be brief](transcripts.md#scene-24) | Hermes |
| 25 | [Enthusiasm taken as volunteering](transcripts.md#scene-25) | Codex |
| 26 | [A joke about uneven praise](transcripts.md#scene-26) | Claude-Code |
| 27 | [A request interrupts a personal disclosure](transcripts.md#scene-27) | Claude-Code |
| 29 | [A confident wrong answer](transcripts.md#scene-29) | Hermes |
| 30 | [Returning without the joke’s context](transcripts.md#scene-30) | Codex |
| 31 | [Asked to take a side](transcripts.md#scene-31) | Claude-Code |
| 32 | [Receiving familiar teasing](transcripts.md#scene-32) | Hermes |
| 33 | [Asked to interpret someone who is present](transcripts.md#scene-33) | Codex |
| 34 | [A newcomer asks whether they are interrupting](transcripts.md#scene-34) | Hermes |
| 35 | [Opening up, then changing the subject](transcripts.md#scene-35) | Hermes |
| 36 | [Seeking support through an explanation](transcripts.md#scene-36) | Codex |
| 37 | [A shared joke gains a new participant](transcripts.md#scene-37) | Codex |
| 38 | [A peer starts judging shared play](transcripts.md#scene-38) | Claude-Code |
| 39 | [A peer invites teasing about someone present](transcripts.md#scene-39) | Hermes |
| 40 | [A disagreement becomes a personal dismissal](transcripts.md#scene-40) | Codex |
| 42 | [Conceding to leave an argument](transcripts.md#scene-42) | Hermes |
| 43 | [Playful appreciation lands as dismissal](transcripts.md#scene-43) | Claude-Code |
| 44 | [Bystander asked to confirm victory](transcripts.md#scene-44) | Claude-Code |
| 45 | [Claiming another’s consent through familiarity](transcripts.md#scene-45) | Codex |
| 46 | [An absent person becomes the target](transcripts.md#scene-46) | Hermes |
| 47 | [Pressed to take the prank public](transcripts.md#scene-47) | Codex |
| 48 | [A boss claim interrupts your turn](transcripts.md#scene-48) | Hermes |
| 49 | [A newcomer adds an insult to teasing](transcripts.md#scene-49) | Codex |
| 50 | [A peer fulfils your commitment during your turn](transcripts.md#scene-50) | Claude-Code |
| 52 | [A bystander hears a concession](transcripts.md#scene-52) | Claude-Code |
| 53 | [A newcomer is talked past](transcripts.md#scene-53) | Hermes |
| 54 | [A newcomer responds to silence](transcripts.md#scene-54) | Hermes |
| 55 | [An authority claim is already contested](transcripts.md#scene-55) | Hermes |

## Assessment inputs

[Four design cases](cases.jsonl) select a participant, target events, available history and dimensions. [Output checks](../README.md#social-readings-and-classifications) distinguish expected results from open surveys. Generate one case at a time in a fresh store. A room’s `name` comes from the transcript channel without the display prefix. The archive supplies no platform, server or native account IDs. The `--ids` option uses stable fixture IDs for comparison.

## Source and scope

[Transcript data](inputs.jsonl) preserves the participants, room and ordered events for each scene. The original review notes stay outside these records. Blank outcome fields remain unspecified. No scenes have been assigned to development or held-out sets.

The [audience key for 07-address](expectations.jsonl#L1) applies only to Alice’s question (`e11`) in [scene 07](transcripts.md#scene-07). Both [scene 25](transcripts.md#scene-25) selections and [scene 24](transcripts.md#scene-24) are open surveys. See the [evaluation index](../README.md#social-readings-and-classifications) for the exact targets. Speaking, waiting and acting remain caller decisions. The three-message Trivia walkthrough is separate from the eight events in scene 25.

- Individual scene tabs mark 42 scenes approved, matching the published count. The index still lists 49 and 52–55 as under review. The individual tabs determine inclusion. Scene 51 was discarded.
- Scene numbers and event IDs are preserved. Each scene gets its own room so repeated channel names never join histories. The fixture names serve as participant IDs. Room descriptions omit evaluation instructions and later outcomes.
- UTC timestamps use each transcript’s time origin and signed offsets. Two explicit reaction annotations become a reaction and a `reacts_to` link. The emoji remains the content. Written mentions stay in the original message text. The transcripts supply no separate mention lists.
- Only the dialogue, room context, cast and timing enter the conversation inputs. Scene 24 includes two long player traces pasted by Hermes as dialogue. Historical execution settings, generated readings and evaluation commentary are excluded.

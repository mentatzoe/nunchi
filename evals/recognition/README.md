# Conversation recognition

[Current cases](../README.md#recognition-cases) · [Event fixtures](events.jsonl) · [Expected categories](expectations.jsonl) · [Export a request sequence](../README.md#exporting-a-case)

Use `events.jsonl` for `recognise`. Each row supplies a room, profiles and one event. The exporter sends the event reference to `recognise` after recording that event. The case ID and expected result remain outside the calls.

## Preliminary study

[Recognition contract cases](../README.md#recognition-cases) · [Study index](#study-cases) · [Evidence variants](cases.md) · [Platform results](platforms.md)

Can the same words be a status notice in one event and a conversational reply in another? A preliminary study on 18 December 2026 varied which evidence two AI reviewers saw. Run `python evals/recognition/report.py` from the repository root to reproduce the counts from the saved judgements.

| Question | Result |
| --- | --- |
| Did both reviewers recognise a constructed notice with high confidence from its text alone? | 1 of 16 |
| With the supplied action or source field? | 16 of 16 |
| Did both reviewers distinguish both members of a matched notice and reply pair with high confidence? | 7 of 12 |

These are historical reviewer judgements. A reference records the origin of the example, which a reduced view can hide. For example, [P31](cases.md#p31) comes from a pin notice. Only the full view identifies “Did it work?” as preview text. The text-only view cannot be scored against that hidden field.

The [current cases](../README.md#recognition-cases) use separate inputs. Assess each variant using only its visible fields. Keep all views of one event together when reserving data.

## Data

- [Inputs](inputs.jsonl) contains 56 constructed cases with 192 views. Each view contains only the information available to the reviewers. For example, K01 keeps the text and reply link constant while varying the event that produced the message. The view name and case ID belong to the experiment.
- [Observations](observations.jsonl) contains reference codes and reviewer decisions by case and view. Keep this file separate from judge inputs.
- [Platform results](platform-results.jsonl) preserves the review outcomes for 52 selected items across eight platforms. The source messages, handles and private links are excluded from this public extract.

`C` means conversation, `N` means notice, `?` leaves the answer open and `X` marks an unresolved reference. `I` means the reviewer abstained. Suffixes `H` and `L` denote high and low reported confidence. Neither reviewer confidence nor agreement establishes accuracy in production.

## Evidence fields

Study views use experimental fields. The public event uses `content`, `source`, `trigger.kind` and typed `links`. Supply a room and event ID. A text-only case can then supply just `content`. Leave unavailable evidence absent. See the [current cases](../README.md#recognition-cases). No historical label is transferred to the new fixtures.

## Study cases

[Notices and requested replies](#notices-and-requested-replies) · [Status updates with a message](#status-updates-with-a-message) · [Progress reports](#progress-reports) · [Status fields and system events](#status-fields-and-system-events) · [Short replies and reactions](#short-replies-and-reactions) · [Conversational messages](#conversational-messages) · [Text quoted in notices](#text-quoted-in-notices)

### Notices and requested replies

| Case | Message |
| --- | --- |
| [K01](cases.md#k01) | Build 276 passed. |
| [K02](cases.md#k02) | The backup finished at 02:14. |
| [K03](cases.md#k03) | Gateway is online. |
| [K04](cases.md#k04) | Pat joined the room. |
| [K05](cases.md#k05) | No changes. |
| [K06](cases.md#k06) | There are 4 people waiting. |
| [K07](cases.md#k07) | All clear. |
| [K08](cases.md#k08) | Meeting ended at 15:30 UTC. |
| [K09](cases.md#k09) | Last deployment failed. |
| [K10](cases.md#k10) | 42 |
| [K11](cases.md#k11) | Tu pedido ha salido. |
| [K12](cases.md#k12) | The meeting name is ‘Planning’. |

### Status updates with a message

| Case | Message |
| --- | --- |
| [K13](cases.md#k13) | Build 277 failed. Could someone revert that last change? |
| [K14](cases.md#k14) | Zara joined the room. Zara, want a tour? |
| [K15](cases.md#k15) | No updates. I agree with you about revisiting this tomorrow. |
| [K16](cases.md#k16) | The gateway is down. Don’t resubmit the form. |
| [K17](cases.md#k17) | It’s fixed. Thanks for flagging that, Sam. |
| [K18](cases.md#k18) | The meeting has ended. Please send me your notes. |

### Progress reports

| Case | Message |
| --- | --- |
| [K19](cases.md#k19) | ✅ Checked 12 files in 6.8 s |
| [K20](cases.md#k20) | 2 of 10 tasks complete |
| [K21](cases.md#k21) | Preparing attachment… |
| [K22](cases.md#k22) | Retry in 3 seconds |
| [K23](cases.md#k23) | Synchronising contacts… |
| [K24](cases.md#k24) | Still working on it… |

### Status fields and system events

| Case | Message |
| --- | --- |
| [P01](cases.md#p01) | Out for lunch |
| [P02](cases.md#p02) | On a call |
| [P03](cases.md#p03) | Back at 3 |
| [P04](cases.md#p04) | En una reunión |
| [P05](cases.md#p05) | Almost there! |
| [P06](cases.md#p06) | Just a moment… |
| [P07](cases.md#p07) | Busy |
| [P08](cases.md#p08) | I’m ready |
| [P09](cases.md#p09) | Restarting gateway |
| [P10](cases.md#p10) | Updating skill |
| [P11](cases.md#p11) | Pat left the chat |
| [P12](cases.md#p12) | 📌 |

### Short replies and reactions

| Case | Message |
| --- | --- |
| [P13](cases.md#p13) | OK |
| [P14](cases.md#p14) | 7 |
| [P15](cases.md#p15) | 👍 |
| [P16](cases.md#p16) | 😕 |
| [P17](cases.md#p17) | Half seven. |
| [P18](cases.md#p18) | No changes |
| [P19](cases.md#p19) | Blue |
| [P20](cases.md#p20) | Restarted |

### Conversational messages

| Case | Message |
| --- | --- |
| [P21](cases.md#p21) | Restarting gateway. Can everyone hear me? |
| [P22](cases.md#p22) | Deployment failed again. Anyone know what changed? |
| [P23](cases.md#p23) | Build #178 failed. Please roll it back. |
| [P24](cases.md#p24) | ERROR 504. anyone else seeing this |
| [P25](cases.md#p25) | Mina joined the group. Welcome, Mina! |
| [P26](cases.md#p26) | That wasn’t the right room. |
| [P27](cases.md#p27) | No me llega el código, ¿me ayudas? |
| [P28](cases.md#p28) | Restarting gateway now, as you asked. |

### Text quoted in notices

| Case | Message |
| --- | --- |
| [P29](cases.md#p29) | Can you hear me now? |
| [P30](cases.md#p30) | Please approve before Friday |
| [P31](cases.md#p31) | Did it work? |
| [P32](cases.md#p32) | Thanks for checking! |

[Study index](#study-cases) · [Evaluation index](../README.md)

## Platform results

[52 historical review records](platforms.md) · Source messages excluded

| Platform | Records |
| --- | --- |
| [Google Chat](platforms.md#google-chat) | 8 |
| [IRC](platforms.md#irc) | 8 |
| [Matrix](platforms.md#matrix) | 4 |
| [Microsoft Teams](platforms.md#microsoft-teams) | 5 |
| [Slack](platforms.md#slack) | 6 |
| [Telegram](platforms.md#telegram) | 7 |
| [WhatsApp](platforms.md#whatsapp) | 10 |
| [iMessage](platforms.md#imessage) | 4 |

[Study index](#study-cases) · [Evaluation index](../README.md)

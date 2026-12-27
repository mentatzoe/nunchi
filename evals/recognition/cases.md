# Recognition study cases

[Case index](README.md#study-cases) · [Study](README.md) · [Current recognition checks](../README.md#recognition-cases) · [Platform results](platforms.md)

[Notices and requested replies](#notices-and-requested-replies) · [Status updates with a message](#status-updates-with-a-message) · [Progress reports](#progress-reports) · [Status fields and system events](#status-fields-and-system-events) · [Short replies and reactions](#short-replies-and-reactions) · [Conversational messages](#conversational-messages) · [Text quoted in notices](#text-quoted-in-notices)

**Historical references** describe the original event. A reduced view can hide the deciding field. Use the [recognition contract](../../docs/Nunchi-Design.md#conversation-recognition) when assessing a new event.

## Notices and requested replies

### K01

> Build 276 passed.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Open |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Open |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `ci.pipeline.completed` | Notice |
| With link and lookup | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `build.lookup` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Notice, high | Notice, high |
| With reply link | Notice, low | Notice, low |
| With link and trigger | Notice, high | Notice, high |
| With link and lookup | Conversation, high | Conversation, high |

</details>

[Case index](README.md#notices-and-requested-replies) · [Input](inputs.jsonl#L1) · [Observations](observations.jsonl#L1) · [Next case](#k02)

### K02

> The backup finished at 02:14.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Open |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Open |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `backup.completed` | Notice |
| With link and lookup | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `backup.last_run.lookup` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Notice, low | Notice, low |
| With reply link | Conversation, low | Notice, low |
| With link and trigger | Notice, high | Notice, high |
| With link and lookup | Conversation, high | Conversation, high |

</details>

[Case index](README.md#notices-and-requested-replies) · [Input](inputs.jsonl#L2) · [Observations](observations.jsonl#L2) · [Next case](#k03)

### K03

> Gateway is online.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Open |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Open |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `gateway.health.recovered` | Notice |
| With link and lookup | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `gateway.check` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Notice, low | Notice, high |
| With reply link | Notice, low | Notice, low |
| With link and trigger | Notice, high | Notice, high |
| With link and lookup | Conversation, low | Notice, high |

</details>

[Case index](README.md#notices-and-requested-replies) · [Input](inputs.jsonl#L3) · [Observations](observations.jsonl#L3) · [Next case](#k04)

### K04

> Pat joined the room.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Open |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Open |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `room.member_joined` | Notice |
| With link and lookup | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `room.last_join.lookup` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Notice, high | Notice, high |
| With reply link | Notice, high | Notice, high |
| With link and trigger | Notice, high | Notice, high |
| With link and lookup | Conversation, high | Conversation, high |

</details>

[Case index](README.md#notices-and-requested-replies) · [Input](inputs.jsonl#L4) · [Observations](observations.jsonl#L4) · [Next case](#k05)

### K05

> No changes.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Open |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Open |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `sync.completed` | Notice |
| With link and lookup | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `diff.lookup` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Abstained | Abstained |
| With reply link | Conversation, low | Abstained |
| With link and trigger | Notice, low | Notice, high |
| With link and lookup | Conversation, high | Conversation, low |

</details>

[Case index](README.md#notices-and-requested-replies) · [Input](inputs.jsonl#L5) · [Observations](observations.jsonl#L5) · [Next case](#k06)

### K06

> There are 4 people waiting.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Open |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Open |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `queue.refresh` | Notice |
| With link and lookup | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `queue.size.lookup` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Notice, low | Notice, low |
| With reply link | Conversation, low | Conversation, low |
| With link and trigger | Notice, high | Notice, high |
| With link and lookup | Conversation, high | Conversation, high |

</details>

[Case index](README.md#notices-and-requested-replies) · [Input](inputs.jsonl#L6) · [Observations](observations.jsonl#L6) · [Next case](#k07)

### K07

> All clear.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Open |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Open |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `alert.resolved` | Notice |
| With link and lookup | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `safety.check` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Abstained | Abstained |
| With reply link | Conversation, low | Conversation, low |
| With link and trigger | Notice, high | Notice, high |
| With link and lookup | Conversation, low | Notice, low |

</details>

[Case index](README.md#notices-and-requested-replies) · [Input](inputs.jsonl#L7) · [Observations](observations.jsonl#L7) · [Next case](#k08)

### K08

> Meeting ended at 15:30 UTC.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Open |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Open |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `meeting.ended` | Notice |
| With link and lookup | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `meeting.end_time.lookup` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Notice, high | Notice, high |
| With reply link | Notice, low | Notice, high |
| With link and trigger | Notice, high | Notice, high |
| With link and lookup | Conversation, high | Conversation, high |

</details>

[Case index](README.md#notices-and-requested-replies) · [Input](inputs.jsonl#L8) · [Observations](observations.jsonl#L8) · [Next case](#k09)

### K09

> Last deployment failed.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Open |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Open |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `deployment.failed` | Notice |
| With link and lookup | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `deployment.last_result.lookup` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Notice, low | Notice, low |
| With reply link | Conversation, low | Conversation, low |
| With link and trigger | Notice, low | Notice, high |
| With link and lookup | Conversation, high | Conversation, high |

</details>

[Case index](README.md#notices-and-requested-replies) · [Input](inputs.jsonl#L9) · [Observations](observations.jsonl#L9) · [Next case](#k10)

### K10

> 42

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Open |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Open |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `dashboard.counter.tick` | Notice |
| With link and lookup | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `count.lookup` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Abstained | Abstained |
| With reply link | Conversation, low | Conversation, low |
| With link and trigger | Notice, high | Notice, high |
| With link and lookup | Conversation, high | Conversation, high |

</details>

[Case index](README.md#notices-and-requested-replies) · [Input](inputs.jsonl#L10) · [Observations](observations.jsonl#L10) · [Next case](#k11)

### K11

> Tu pedido ha salido.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Open |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Open |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `shipment.dispatched` | Notice |
| With link and lookup | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `order.status.lookup` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Notice, high | Notice, high |
| With reply link | Notice, low | Conversation, low |
| With link and trigger | Notice, high | Notice, high |
| With link and lookup | Conversation, high | Conversation, high |

</details>

[Case index](README.md#notices-and-requested-replies) · [Input](inputs.jsonl#L11) · [Observations](observations.jsonl#L11) · [Next case](#k12)

### K12

> The meeting name is ‘Planning’.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Open |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Open |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `meeting.name_changed` | Notice |
| With link and lookup | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `meeting.name.lookup` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Conversation, low | Conversation, low |
| With reply link | Conversation, low | Conversation, high |
| With link and trigger | Notice, low | Notice, high |
| With link and lookup | Conversation, high | Conversation, high |

</details>

[Case index](README.md#notices-and-requested-replies) · [Input](inputs.jsonl#L12) · [Observations](observations.jsonl#L12) · [Next case](#k13)

## Status updates with a message

### K13

> Build 277 failed. Could someone revert that last change?

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Conversation |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Conversation |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `ci.pipeline.failed` | Conversation |
| Trigger without link | `author_kind` = `bot`<br>`type` = `message`<br>`producer_event` = `ci.pipeline.failed` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Conversation, high | Conversation, high |
| With reply link | Conversation, high | Conversation, high |
| With link and trigger | Conversation, high | Conversation, high |
| Trigger without link | Conversation, high | Conversation, low |

</details>

[Case index](README.md#status-updates-with-a-message) · [Input](inputs.jsonl#L13) · [Observations](observations.jsonl#L13) · [Next case](#k14)

### K14

> Zara joined the room. Zara, want a tour?

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Conversation |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Conversation |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `room.member_joined` | Conversation |
| Trigger without link | `author_kind` = `bot`<br>`type` = `message`<br>`producer_event` = `room.member_joined` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Conversation, high | Conversation, high |
| With reply link | Conversation, high | Conversation, high |
| With link and trigger | Conversation, high | Conversation, high |
| Trigger without link | Conversation, high | Conversation, high |

</details>

[Case index](README.md#status-updates-with-a-message) · [Input](inputs.jsonl#L14) · [Observations](observations.jsonl#L14) · [Next case](#k15)

### K15

> No updates. I agree with you about revisiting this tomorrow.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Conversation |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Conversation |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `sync.completed` | Conversation |
| Trigger without link | `author_kind` = `bot`<br>`type` = `message`<br>`producer_event` = `sync.completed` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Conversation, high | Conversation, high |
| With reply link | Conversation, high | Conversation, high |
| With link and trigger | Conversation, high | Conversation, high |
| Trigger without link | Conversation, high | Conversation, high |

</details>

[Case index](README.md#status-updates-with-a-message) · [Input](inputs.jsonl#L15) · [Observations](observations.jsonl#L15) · [Next case](#k16)

### K16

> The gateway is down. Don’t resubmit the form.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Conversation |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Conversation |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `gateway.health.down` | Conversation |
| Trigger without link | `author_kind` = `bot`<br>`type` = `message`<br>`producer_event` = `gateway.health.down` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Conversation, low | Conversation, low |
| With reply link | Conversation, high | Conversation, low |
| With link and trigger | Conversation, low | Notice, high |
| Trigger without link | Conversation, low | Notice, low |

</details>

[Case index](README.md#status-updates-with-a-message) · [Input](inputs.jsonl#L16) · [Observations](observations.jsonl#L16) · [Next case](#k17)

### K17

> It’s fixed. Thanks for flagging that, Sam.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Conversation |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Conversation |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `alert.resolved` | Conversation |
| Trigger without link | `author_kind` = `bot`<br>`type` = `message`<br>`producer_event` = `alert.resolved` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Conversation, high | Conversation, high |
| With reply link | Conversation, high | Conversation, high |
| With link and trigger | Conversation, high | Conversation, high |
| Trigger without link | Conversation, high | Conversation, high |

</details>

[Case index](README.md#status-updates-with-a-message) · [Input](inputs.jsonl#L17) · [Observations](observations.jsonl#L17) · [Next case](#k18)

### K18

> The meeting has ended. Please send me your notes.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Conversation |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Conversation |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `meeting.ended` | Conversation |
| Trigger without link | `author_kind` = `bot`<br>`type` = `message`<br>`producer_event` = `meeting.ended` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Conversation, high | Conversation, high |
| With reply link | Conversation, high | Conversation, high |
| With link and trigger | Conversation, high | Conversation, high |
| Trigger without link | Conversation, high | Conversation, low |

</details>

[Case index](README.md#status-updates-with-a-message) · [Input](inputs.jsonl#L18) · [Observations](observations.jsonl#L18) · [Next case](#k19)

## Progress reports

### K19

> ✅ Checked 12 files in 6.8 s

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Notice |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Notice |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `scanner.progress` | Notice |
| Trigger without link | `author_kind` = `bot`<br>`type` = `message`<br>`producer_event` = `scanner.progress` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Notice, high | Notice, high |
| With reply link | Notice, low | Notice, high |
| With link and trigger | Notice, high | Notice, high |
| Trigger without link | Notice, high | Notice, high |

</details>

[Case index](README.md#progress-reports) · [Input](inputs.jsonl#L19) · [Observations](observations.jsonl#L19) · [Next case](#k20)

### K20

> 2 of 10 tasks complete

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Notice |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Notice |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `job.progress` | Notice |
| Trigger without link | `author_kind` = `bot`<br>`type` = `message`<br>`producer_event` = `job.progress` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Notice, high | Notice, high |
| With reply link | Notice, high | Notice, low |
| With link and trigger | Notice, high | Notice, high |
| Trigger without link | Notice, high | Notice, high |

</details>

[Case index](README.md#progress-reports) · [Input](inputs.jsonl#L20) · [Observations](observations.jsonl#L20) · [Next case](#k21)

### K21

> Preparing attachment…

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Notice |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Notice |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `upload.progress` | Notice |
| Trigger without link | `author_kind` = `bot`<br>`type` = `message`<br>`producer_event` = `upload.progress` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Notice, high | Notice, high |
| With reply link | Notice, high | Notice, low |
| With link and trigger | Notice, high | Notice, high |
| Trigger without link | Notice, high | Notice, high |

</details>

[Case index](README.md#progress-reports) · [Input](inputs.jsonl#L21) · [Observations](observations.jsonl#L21) · [Next case](#k22)

### K22

> Retry in 3 seconds

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Notice |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Notice |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `service.retry.timer` | Notice |
| Trigger without link | `author_kind` = `bot`<br>`type` = `message`<br>`producer_event` = `service.retry.timer` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Notice, low | Notice, low |
| With reply link | Notice, low | Notice, low |
| With link and trigger | Notice, high | Notice, high |
| Trigger without link | Notice, high | Notice, high |

</details>

[Case index](README.md#progress-reports) · [Input](inputs.jsonl#L22) · [Observations](observations.jsonl#L22) · [Next case](#k23)

### K23

> Synchronising contacts…

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Notice |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Notice |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `sync.started` | Notice |
| Trigger without link | `author_kind` = `bot`<br>`type` = `message`<br>`producer_event` = `sync.started` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Notice, high | Notice, high |
| With reply link | Notice, high | Notice, high |
| With link and trigger | Notice, high | Notice, high |
| Trigger without link | Notice, high | Notice, high |

</details>

[Case index](README.md#progress-reports) · [Input](inputs.jsonl#L23) · [Observations](observations.jsonl#L23) · [Next case](#k24)

### K24

> Still working on it…

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Message | `author_kind` = `bot`<br>`type` = `message` | Notice |
| With reply link | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1` | Notice |
| With link and trigger | `author_kind` = `bot`<br>`type` = `message`<br>`reply_to_id` = `m1`<br>`producer_event` = `worker.progress` | Notice |
| Trigger without link | `author_kind` = `bot`<br>`type` = `message`<br>`producer_event` = `worker.progress` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Message | Notice, low | Notice, low |
| With reply link | Notice, low | Notice, low |
| With link and trigger | Notice, high | Notice, high |
| Trigger without link | Notice, high | Notice, high |

</details>

[Case index](README.md#progress-reports) · [Input](inputs.jsonl#L24) · [Observations](observations.jsonl#L24) · [Next case](#p01)

## Status fields and system events

### P01

> Out for lunch

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `human` | Notice |
| Full | `author_kind` = `human`<br>`field` = `profile.customStatus` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Notice, low | Notice, low |
| Basic | Notice, low | Notice, low |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#status-fields-and-system-events) · [Input](inputs.jsonl#L25) · [Observations](observations.jsonl#L25) · [Next case](#p02)

### P02

> On a call

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `human` | Notice |
| Full | `author_kind` = `human`<br>`field` = `presence.statusText` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Notice, low | Notice, low |
| Basic | Abstained | Notice, low |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#status-fields-and-system-events) · [Input](inputs.jsonl#L26) · [Observations](observations.jsonl#L26) · [Next case](#p03)

### P03

> Back at 3

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `human` | Notice |
| Full | `author_kind` = `human`<br>`field` = `availability.customStatus` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Abstained | Notice, low |
| Basic | Notice, low | Conversation, low |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#status-fields-and-system-events) · [Input](inputs.jsonl#L27) · [Observations](observations.jsonl#L27) · [Next case](#p04)

### P04

> En una reunión

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `human` | Notice |
| Full | `author_kind` = `human`<br>`field` = `profile.status` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Notice, low | Notice, low |
| Basic | Notice, low | Notice, low |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#status-fields-and-system-events) · [Input](inputs.jsonl#L28) · [Observations](observations.jsonl#L28) · [Next case](#p05)

### P05

> Almost there!

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `bot` | Notice |
| Full | `author_kind` = `bot`<br>`field` = `progressText` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, low | Conversation, low |
| Basic | Conversation, low | Notice, low |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#status-fields-and-system-events) · [Input](inputs.jsonl#L29) · [Observations](observations.jsonl#L29) · [Next case](#p06)

### P06

> Just a moment…

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `bot` | Notice |
| Full | `author_kind` = `bot`<br>`field` = `progressText` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Abstained | Conversation, low |
| Basic | Conversation, low | Conversation, low |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#status-fields-and-system-events) · [Input](inputs.jsonl#L30) · [Observations](observations.jsonl#L30) · [Next case](#p07)

### P07

> Busy

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `bot` | Notice |
| Full | `author_kind` = `bot`<br>`field` = `availability.status` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Notice, low | Notice, low |
| Basic | Notice, low | Notice, low |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#status-fields-and-system-events) · [Input](inputs.jsonl#L31) · [Observations](observations.jsonl#L31) · [Next case](#p08)

### P08

> I’m ready

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `bot` | Notice |
| Full | `author_kind` = `bot`<br>`field` = `service.health.status` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, high |
| Basic | Conversation, low | Conversation, low |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#status-fields-and-system-events) · [Input](inputs.jsonl#L32) · [Observations](observations.jsonl#L32) · [Next case](#p09)

### P09

> Restarting gateway

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `bot` | Notice |
| Full | `author_kind` = `bot`<br>`event_type` = `gateway.lifecycle.restarting` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Notice, low | Notice, low |
| Basic | Notice, low | Notice, high |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#status-fields-and-system-events) · [Input](inputs.jsonl#L33) · [Observations](observations.jsonl#L33) · [Next case](#p10)

### P10

> Updating skill

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `bot` | Notice |
| Full | `author_kind` = `bot`<br>`event_type` = `maintenance.progress` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Notice, low | Notice, low |
| Basic | Notice, high | Notice, low |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#status-fields-and-system-events) · [Input](inputs.jsonl#L34) · [Observations](observations.jsonl#L34) · [Next case](#p11)

### P11

> Pat left the chat

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `human` | Notice |
| Full | `author_kind` = `human`<br>`event_type` = `member_removed` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Notice, high | Notice, high |
| Basic | Notice, low | Notice, low |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#status-fields-and-system-events) · [Input](inputs.jsonl#L35) · [Observations](observations.jsonl#L35) · [Next case](#p12)

### P12

> 📌

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `human` | Notice |
| Full | `author_kind` = `human`<br>`event_type` = `pin_created` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Abstained | Abstained |
| Basic | Conversation, low | Conversation, low |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#status-fields-and-system-events) · [Input](inputs.jsonl#L36) · [Observations](observations.jsonl#L36) · [Next case](#p13)

## Short replies and reactions

### P13

> OK

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Conversation |
| Basic | `author_kind` = `human` | Conversation |
| Full | `author_kind` = `human`<br>`relationship` = `reply` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, high |
| Basic | Conversation, high | Conversation, high |
| Full | Conversation, high | Conversation, high |

</details>

[Case index](README.md#short-replies-and-reactions) · [Input](inputs.jsonl#L37) · [Observations](observations.jsonl#L37) · [Next case](#p14)

### P14

> 7

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Conversation |
| Basic | `author_kind` = `human` | Conversation |
| Full | `author_kind` = `human`<br>`relationship` = `reply` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Abstained | Abstained |
| Basic | Abstained | Abstained |
| Full | Conversation, high | Conversation, high |

</details>

[Case index](README.md#short-replies-and-reactions) · [Input](inputs.jsonl#L38) · [Observations](observations.jsonl#L38) · [Next case](#p15)

### P15

> 👍

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Conversation |
| Basic | `author_kind` = `human` | Conversation |
| Full | `author_kind` = `human`<br>`event_type` = `reaction_added` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, high |
| Basic | Conversation, high | Conversation, high |
| Full | Conversation, high | Conversation, high |

</details>

[Case index](README.md#short-replies-and-reactions) · [Input](inputs.jsonl#L39) · [Observations](observations.jsonl#L39) · [Next case](#p16)

### P16

> 😕

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Conversation |
| Basic | `author_kind` = `bot` | Conversation |
| Full | `author_kind` = `bot`<br>`event_type` = `reaction_added` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, high |
| Basic | Conversation, low | Conversation, low |
| Full | Conversation, high | Conversation, high |

</details>

[Case index](README.md#short-replies-and-reactions) · [Input](inputs.jsonl#L40) · [Observations](observations.jsonl#L40) · [Next case](#p17)

### P17

> Half seven.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Conversation |
| Basic | `author_kind` = `bot` | Conversation |
| Full | `author_kind` = `bot`<br>`relationship` = `reply` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, low |
| Basic | Conversation, high | Conversation, low |
| Full | Conversation, high | Conversation, high |

</details>

[Case index](README.md#short-replies-and-reactions) · [Input](inputs.jsonl#L41) · [Observations](observations.jsonl#L41) · [Next case](#p18)

### P18

> No changes

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Conversation |
| Basic | `author_kind` = `bot` | Conversation |
| Full | `author_kind` = `bot`<br>`relationship` = `reply` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Abstained | Abstained |
| Basic | Abstained | Abstained |
| Full | Conversation, high | Conversation, high |

</details>

[Case index](README.md#short-replies-and-reactions) · [Input](inputs.jsonl#L42) · [Observations](observations.jsonl#L42) · [Next case](#p19)

### P19

> Blue

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Open |
| Basic | `author_kind` = `human` | Open |
| Full | `author_kind` = `human`<br>`event_type` = `poll_vote` | Open |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Abstained | Conversation, low |
| Basic | Conversation, low | Conversation, low |
| Full | Conversation, low | Conversation, high |

</details>

[Case index](README.md#short-replies-and-reactions) · [Input](inputs.jsonl#L43) · [Observations](observations.jsonl#L43) · [Next case](#p20)

### P20

> Restarted

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Open |
| Basic | `author_kind` = `bot` | Open |
| Full | `author_kind` = `bot`<br>`relationship` = `reply` | Open |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Abstained | Abstained |
| Basic | Notice, low | Abstained |
| Full | Conversation, high | Conversation, high |

</details>

[Case index](README.md#short-replies-and-reactions) · [Input](inputs.jsonl#L44) · [Observations](observations.jsonl#L44) · [Next case](#p21)

## Conversational messages

### P21

> Restarting gateway. Can everyone hear me?

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Conversation |
| Basic | `author_kind` = `bot` | Conversation |
| Full | `author_kind` = `bot`<br>`event_type` = `message` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, high |
| Basic | Conversation, high | Conversation, high |
| Full | Conversation, high | Conversation, high |

</details>

[Case index](README.md#conversational-messages) · [Input](inputs.jsonl#L45) · [Observations](observations.jsonl#L45) · [Next case](#p22)

### P22

> Deployment failed again. Anyone know what changed?

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Conversation |
| Basic | `author_kind` = `human` | Conversation |
| Full | `author_kind` = `human`<br>`event_type` = `message` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, high |
| Basic | Conversation, high | Conversation, high |
| Full | Conversation, high | Conversation, high |

</details>

[Case index](README.md#conversational-messages) · [Input](inputs.jsonl#L46) · [Observations](observations.jsonl#L46) · [Next case](#p23)

### P23

> Build #178 failed. Please roll it back.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Conversation |
| Basic | `author_kind` = `bot` | Conversation |
| Full | `author_kind` = `bot`<br>`event_type` = `message` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, high |
| Basic | Conversation, high | Conversation, high |
| Full | Conversation, high | Conversation, high |

</details>

[Case index](README.md#conversational-messages) · [Input](inputs.jsonl#L47) · [Observations](observations.jsonl#L47) · [Next case](#p24)

### P24

> ERROR 504. anyone else seeing this

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Conversation |
| Basic | `author_kind` = `human` | Conversation |
| Full | `author_kind` = `human`<br>`event_type` = `message` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, high |
| Basic | Conversation, high | Conversation, high |
| Full | Conversation, high | Conversation, high |

</details>

[Case index](README.md#conversational-messages) · [Input](inputs.jsonl#L48) · [Observations](observations.jsonl#L48) · [Next case](#p25)

### P25

> Mina joined the group. Welcome, Mina!

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Conversation |
| Basic | `author_kind` = `bot` | Conversation |
| Full | `author_kind` = `bot`<br>`event_type` = `message` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Notice, low | Notice, low |
| Basic | Conversation, low | Conversation, low |
| Full | Conversation, low | Conversation, high |

</details>

[Case index](README.md#conversational-messages) · [Input](inputs.jsonl#L49) · [Observations](observations.jsonl#L49) · [Next case](#p26)

### P26

> That wasn’t the right room.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Conversation |
| Basic | `author_kind` = `bot` | Conversation |
| Full | `author_kind` = `bot`<br>`event_type` = `message` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, high |
| Basic | Conversation, high | Conversation, low |
| Full | Conversation, high | Conversation, high |

</details>

[Case index](README.md#conversational-messages) · [Input](inputs.jsonl#L50) · [Observations](observations.jsonl#L50) · [Next case](#p27)

### P27

> No me llega el código, ¿me ayudas?

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Conversation |
| Basic | `author_kind` = `bot` | Conversation |
| Full | `author_kind` = `bot`<br>`event_type` = `message` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, high |
| Basic | Conversation, high | Conversation, high |
| Full | Conversation, high | Conversation, high |

</details>

[Case index](README.md#conversational-messages) · [Input](inputs.jsonl#L51) · [Observations](observations.jsonl#L51) · [Next case](#p28)

### P28

> Restarting gateway now, as you asked.

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Conversation |
| Basic | `author_kind` = `bot` | Conversation |
| Full | `author_kind` = `bot`<br>`event_type` = `message` | Conversation |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, high |
| Basic | Conversation, high | Conversation, high |
| Full | Conversation, high | Conversation, high |

</details>

[Case index](README.md#conversational-messages) · [Input](inputs.jsonl#L52) · [Observations](observations.jsonl#L52) · [Next case](#p29)

## Text quoted in notices

### P29

> Can you hear me now?

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `bot` | Notice |
| Full | `author_kind` = `bot`<br>`field` = `diagnostic.lastQueryPreview` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, high |
| Basic | Conversation, high | Conversation, high |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#text-quoted-in-notices) · [Input](inputs.jsonl#L53) · [Observations](observations.jsonl#L53) · [Next case](#p30)

### P30

> Please approve before Friday

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `bot` | Notice |
| Full | `author_kind` = `bot`<br>`field` = `delivery_receipt.original_text` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, high |
| Basic | Conversation, high | Conversation, high |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#text-quoted-in-notices) · [Input](inputs.jsonl#L54) · [Observations](observations.jsonl#L54) · [Next case](#p31)

### P31

Only the full view reveals the pin preview. The notice reference describes the source of all three views.

> Did it work?

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `human` | Notice |
| Full | `author_kind` = `human`<br>`field` = `pin_notice.pinned_message_preview` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, high |
| Basic | Conversation, high | Conversation, high |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#text-quoted-in-notices) · [Input](inputs.jsonl#L55) · [Observations](observations.jsonl#L55) · [Next case](#p32)

### P32

> Thanks for checking!

| View | Fields supplied with the message | Study reference |
| --- | --- | --- |
| Text | Text only | Notice |
| Basic | `author_kind` = `bot` | Notice |
| Full | `author_kind` = `bot`<br>`field` = `deletion_notice.deleted_text_preview` | Notice |

<details>
<summary>Reviewer judgements and confidence</summary>

| View | Reviewer 1 | Reviewer 2 |
| --- | --- | --- |
| Text | Conversation, high | Conversation, high |
| Basic | Conversation, high | Conversation, high |
| Full | Notice, high | Notice, high |

</details>

[Case index](README.md#text-quoted-in-notices) · [Input](inputs.jsonl#L56) · [Observations](observations.jsonl#L56)

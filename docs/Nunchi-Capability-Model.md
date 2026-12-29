# Nunchi business capability model

Agreed on 26 December 2026. Event management and social readings updated on 29 December 2026.

Nunchi helps applications interpret the social dynamics of shared conversations. **Social reading** distinguishes conversation from notices, identifies likely addressees and assesses tone and other conversational dimensions. **Room** maintains the original messages, participant roles and room norms that inform each reading. The caller interprets the combined evidence.

## Capability map

| Domain | Capability | What callers can do |
| --- | --- | --- |
| Social reading | [Recognise conversation](#recognise-conversation) | Distinguish conversation between participants from notices |
| Social reading | [Provide social readings](#provide-social-readings) | Identify likely addressees and assess tone and other dimensions in context |
| Social reading | [Configure judges](#configure-judges) | Set prompts, categories, models and limits for each assessment |
| Room | [Manage rooms](#manage-rooms) | Describe a room’s purpose, norms and place in the hierarchy |
| Room | [Manage participants](#manage-participants) | Record identities, memberships and roles |
| Room | [Manage events](#manage-events) | Record and import events, including edits and deletions |
| Room | [Fetch records](#fetch-records) | Look up records, search events and retrieve excerpts |

## When enthusiasm sounds like an offer

Charlie suggests a weekly trivia night and says someone could host the first round. Alice writes, “I can do it if nobody else wants to?” A second later, Codex replies, “Trivia night sounds great!”

Later, Alice asks, “Codex, are you hosting the first round then? What time?” From that question alone, a reader might assume the group had already agreed who would host.

A **social reading** for Codex returns the exchange in order. It might identify Codex as the addressee, classify Alice’s question as matter-of-fact and the exchange as enthusiastic. The caller can then consider whether Alice took enthusiasm as an offer.

## Social reading

The caller names a participant and selects the events. A **judge** assesses one question. Recognition examines the supplied event in isolation. Addressee and classification judges use the surrounding conversation. Judges have read-only access to the records.

### Recognise conversation

Assess each event in isolation, whether it comes from a person, an agent or another bot. Distinguish communication between participants, including messages and reactions, from non-conversational notices, status lines and system events.

Report a conversational or non-conversational result when the evidence permits. Distinguish an indeterminate judgement from a failed attempt.

### Provide social readings

Return a reading that identifies the room, participant and target events. Combine recognition, the requested assessments and supporting records. Express uncertainty in each assessment. For recognition and classification, report scores separately from confidence.

A participant’s role, relationships and involvement can change how a message comes across. Base differences on the supplied evidence. The same exchange may yield identical readings. Perspective can help resolve an ambiguous addressee, but naming a viewpoint never makes that participant the audience. Recognition is independent of perspective.

#### Interpretation

| Sub-capability | Result |
| --- | --- |
| Identify addressees | One or more participants, the room or an undetermined audience. Consider names, aliases, mentions and event relationships. A name can refer to someone other than the addressee. |
| Classify conversational dimensions | A category for each selected dimension, with the events assessed, records used and participant, if any. |

Assess tone by default for the selected messages together and for the full excerpt. Keep the participant’s own contributions in the conversation. Callers can combine dimensions such as intent or urgency with questions they define themselves. Report a separate result for each dimension. The same message can sound playful and irritated. Callers can also request classification independently of a reading.

#### Supporting records

Include the excerpt selected under the room’s rules, with event IDs and references to further records. Base each interpretation on the same events and excerpt. Identify which records informed the reading, including relevant room norms or participant roles.

Report known edits and deletion notices for each selected event, separately from the original evidence. Identify any changes that could not be checked. Also report the number of later events and the room’s latest event reference when available.

#### Partial results

- Callers can keep every target eligible for interpretation. When omission is enabled, omit only supported non-conversational results at or above the confidence minimum. A failed or inconclusive recognition still permits interpretation.
- Preserve each assessment that has its required evidence. Identify missing records and distinguish them from a successful lookup with no matches.
- Return completed results and available records. Identify each omission or failure. For provider failures indicate whether retrying unchanged could help, including when that is unknown.

### Configure judges

Set defaults and overrides for recognition, addressees and classifications globally, by room, by participant and by participant within a room.

- Define custom dimensions by their questions and allowed categories. Choose the default dimensions. Configure each assessment independently, even when several share a model request.
- Set prompts, endpoints, models and options for assessments that use a model. The caller configures the connection to a provider or gateway.
- Set time and input limits per judge. Report queue and execution timeouts separately. Configure whether supported notices can skip interpretation independently of the confidence minimum.

Reject credential names in judge options before saving them, including within nested data. The host supplies credentials separately from shared settings.

## Room

A room is a shared space such as a channel. Each room has its own events and can contain other rooms. Events include messages, reactions, joins and departures.

### Manage rooms

Create, update and delete supplied metadata for each room, including its purpose, norms, type and any rooms it contains.

### Manage participants

Create, update and delete supplied metadata for people, agents and other bots, including names, channel accounts, memberships and roles. Keep shared details with the participant and room-specific details with the corresponding membership.

### Manage events

Record each supplied event once in its room. Preserve its type, author or actor, time, content, mentions, source, trigger and relationships when supplied. Use the caller’s sequence to order events that share a timestamp. Preserve links such as replies, reactions and quotations.

Fill in earlier events in chronological order, including those from before a participant joined. Record supplied edits and deletions as separate events linked to the original. Preserve the original content and each supplied revision.

Allow callers to correct an import error without changing the event’s identity. Allow explicit permanent removal of a stored event and its revisions. Protect erased records against reimport under the same IDs. Treat both operations separately from the edits and deletion notices observed in a conversation.

### Fetch records

Callers can retrieve records independently of a reading.

- Fetch room metadata, participant metadata and events by reference. Return references to related records of all three kinds.
- List known rooms, rooms within a specified room and each room’s participants.
- Search a room’s events by time, author, text or position relative to another event, including events since a participant last spoke. Follow supplied relationships to fetch related events.
- Return a chronological excerpt ending at a specified event or time. Callers can also fetch events after a specified event or time.

Let callers choose deterministic selection rules and excerpt size limits. Count every event in a count-based window. Preserve the evidence supplied with each event. Keep the original search boundaries when a caller continues a paged search.

## System boundary

Nunchi works independently of the conversation channel, agent runtime and model provider. Applications supply the events, participant and room information, relationships and revisions. Nunchi uses a configured endpoint for assessments that require a model.

**Out of scope**

- Integrations with caller applications, including MCP bridges, agent plugins and agent runners.
- Connecting to channels, collecting events and delivering messages or reactions.
- Scheduling turns, choosing responses, coordinating participation, taking actions, maintaining private tasks and commitments, and moderating conversations.
- Starting and stopping the library process, authenticating callers, controlling access, and deciding which tools to register and expose.
- Evaluating and training judges, and archiving complete requests and readings.

## Library requirements

| Area | Requirement |
| --- | --- |
| Interfaces | Expose every capability through the documented API, command line and tool definitions. Hosts invoke tools through the API. A reference from any interface resolves against the same store. |
| Contracts | Define inputs, outputs, statuses, errors, recognition and classification score meanings and configuration precedence. |
| Storage | Keep records and settings in Nunchi’s own storage at a configurable default location. Instances using the same store share data. Define how concurrent updates behave. |
| Upgrades | Preserve records and settings across supported upgrades. Document changes to interfaces and behaviour. |
| Credentials | Send a credential only to its authorised provider endpoint. Exclude secrets from stored records, results and logs. |

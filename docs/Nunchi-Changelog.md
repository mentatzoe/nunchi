# Nunchi capability model changelog

This changelog records revisions to the capability model. Entries on the same date follow the order of revision.

## 29 December 2026

### Participant perspective and caller control

Clarified how perspective affects social readings and how names inform addressee selection. Callers can keep every target eligible. Readings report revisions per target and preserve assessments with sufficient evidence. Provider errors indicate whether a retry may help. Judge options reject credential names at any depth. The seven capabilities are unchanged.

### Social readings

Removed the situation summary from readings, judge settings and evaluation criteria. The caller draws conclusions from the original exchange, likely addressees and selected classifications. Tone still covers both the eligible targets together and the full excerpt. The model retains seven capabilities and two interpretation sub-capabilities.

### Correcting imports and erasing records

Manage events now includes explicit correction and erasure. A caller can repair an import without changing its identity or erase an event and its confirmed revisions while retaining the rest of the conversation. Recording channel edits and deletion notices still preserves the original. The capability count remains seven.

## 26 December 2026

### Application access and model configuration

The seven capabilities remain the same. The revised requirements replace caller-supplied live model connections with configured endpoints. Hosts start the library process and invoke selected tool definitions through its API. The host retains responsibility for messaging and participation.

### Conversation records and limits

The revision specifies the evidence preserved with events, caller-supplied ordering for timestamp ties, stable search boundaries and event counts for windows. It distinguishes time spent waiting from time spent executing a judgement.

Earlier editorial changes clarified the library’s social purpose, examples and terminology. The approval on 7 December applies to the earlier requirements.

### Assessment results and configuration

The revision clarifies that callers can combine standard and custom dimensions. Each assessment retains its settings and result whether it runs locally, uses its own model request or shares one with other assessments. The seven capabilities are unchanged.

### Caller application integrations

The system boundary now explicitly excludes integrations with caller applications, including MCP bridges, agent plugins and agent runners.

## 7 December 2026

### Proposal subtitle

The subtitle changed from *Proposal for review* to *Approved*.

## 27 November 2026

### Storage

The proposal shifted responsibility for storage from the adopting application to Nunchi. It gave Nunchi its own storage for records and settings, with a default location the adopter could change.

## 13 November 2026

### Reading excerpts and newer events

The model required judges to interpret the selected events together with the excerpt and use the same events across the package.

Each package referenced the latest event and counted newer events in the room at the time of return. Callers could fetch events after a specified event or time.

The room definition kept the channel example and dropped the thread example.

## 12 November 2026

### Capability structure and terms

The proposal and changelog credited Claude alongside Aleph. The proposal was dated 12 November 2026.

Operations on a single record and settings for a single configuration moved into capability descriptions. The map showed 2 domains, 8 capabilities and 8 sub-capabilities.

- *Manage room history* became *Manage events*, covering recording, imports, edits, deletions and known gaps.
- *Manage annotations* combined event annotations and retention settings. It also covered marking annotations as outdated.
- *Retrieve room context* became *Retrieve records*. *Look up records* covered listing and reading records, finding events and referencing further context. History excerpts became event excerpts.
- *Classify events* became *Recognise conversation* and included status reporting.
- *Provide social readings* absorbed supporting context and partial results.
- *Configure judges* covered prompts, classifications, models and limits. Reasoning effort became an example of a model option.

*Events* replaced *history* and *records* replaced *context*, except in the room definition. A *named participant* became a *specified participant*.

### Scope and reading structure

The opening explained why agents designed for one-to-one conversations might receive each message in isolation and respond to every one. A scope note followed.

The proposal removed the *Manage annotations* capability and all references to annotations. The map showed 2 domains, 7 capabilities and 5 sub-capabilities.

*Classify conversational dimensions* brought together tone, conversational intent and additional assessments. Judges classified tone by default and other dimensions on request or by configuration. *Summarise the situation* absorbed participant relevance.

*Retrieve records* became *Fetch records*. Callers could fetch any record by reference. *Manage events* described filling in earlier events, including those before a participant joined.

### Fetching and conversation recognition

*Fetch records* absorbed *Look up records* and *Select event excerpts* and explained the purpose of an excerpt. The map retained 2 domains and 7 capabilities, with 3 sub-capabilities.

The proposal reserved *recognise* for conversation and *classify* for dimensions. Both results included scores and confidence. Inconclusive recognition became *indeterminate*. Judge settings covered recognition and defined each dimension by its question and categories.

The proposal defined a room as a space where participants converse and an event as something that happens there. *Agent hosts* became *agent harnesses* and *revisions* became *versions*.

### Reading scope and event versions

Reading requests, packages and tone assessments could now cover multiple events. A reading became an *interpretation for a specified participant*, previously an *interpretation from a specified participant’s perspective*.

Packages had to omit interpretation of events confidently recognised as non-conversational. Omission had been optional.

Whether the author had more to say moved from the situation summary to the example dimensions. References to event versions disappeared from event management, packages and classification.

### Known gaps and command line

The map, *Manage events* and the description of application inputs dropped the recording of known gaps. *Fetch records* and the library-wide requirements added a command line alongside the API and tools.

## 11 November 2026

### Changes from the 10 November proposal

*Manage Room Context* and *Judge Room Events* became *Room* and *Social Reading*. Capabilities grew from 6 to 7 and sub-capabilities from 18 to 28.

- *Gates* became *judges*. Previously, gates and callers could both change records. Only callers could now change them. Judges had read access.
- *Retrieve Room Context* brought together listing, reading and finding records, producing deterministic history excerpts and referencing further context.
- *Classify Events* replaced *Filter Non-Conversational Events*. It distinguished non-conversation, uncertainty and failure. A non-conversational event could retain room context without interpretation.
- Three broad judgements gave way to a brief social account and assessments of message and conversation tone, addressees, conversational intent and participant relevance. Assessing expressed urgency was optional.
- Reading packages combined classification, available interpretation, a history excerpt, further references and availability information. Partial results included machine-readable status or errors and an explanation.
- *Room* could retain selected annotations on request or by configuration. Archiving every complete package remained outside scope.

New requirements covered concurrent updates, uncertainty, availability and consistency within packages. They separated records from interpretation and judge context limits from returned excerpt limits. The proposal retained adopter-selected shared storage and made credential protection explicit. Nunchi could neither store provider credentials nor include them in results or logs.

The standalone proposal added a fifth goal and a reading package table. This changelog replaced the *By / When / Notes* table.

### Editorial revision

The product definition, purpose and goals opened the proposal, followed by the map. Definitions moved beside capabilities. The proposal dropped the separate terms and goal coverage sections. Tables replaced sub-capability lists. Three capability names changed from *Maintain* to *Manage*.

*Provide Social Readings* absorbed package contents and incomplete results. *Integration responsibilities* grouped scope, exclusions and dependencies. *Requirements* became *Library-wide requirements*. Record and reading requirements moved to the relevant capabilities.

*Select History Excerpts* took over returned excerpt limits. *Configure Judges* retained time and context limits.

### Language and map

The map added every sub-capability. Headings and capability names switched to sentence case. *Metadata* replaced *details* for rooms and participants.

The package definition moved before the contents table. Uncertainty, context availability and partial results moved into the relevant descriptions.

### Rooms and events

Rooms gained their own histories and could contain other rooms. Each event belonged to a room. Messages, reactions, joins and departures could have several supplied relationships to other events.

Callers could list contained rooms and fetch related events. Excerpts preserved event relationships. Thread links moved into room metadata and identity links into participant metadata. The map retained 2 domains and 7 capabilities, with 26 sub-capabilities.

Reading requests specified a participant, room and event. Packages identified the event version and context used.

### Configurable assessments

*Assess additional dimensions* replaced *Assess expressed urgency*. Urgency remained an example. Callers could request assessments of one or more events independently or with a reading.

Conversational intent became an optional classification. The situation summary covered the communication’s function and meaning. Annotations identified assessed events, versions, supporting context and any participant perspective.

Prompts defined additional assessments and expected results. Classification settings determined which optional classifications and assessments ran by default.

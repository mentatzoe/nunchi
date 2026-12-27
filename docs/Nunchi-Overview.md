# Nunchi overview

Nunchi is a library that helps applications interpret the social dynamics of shared conversations. A **social reading** describes who is addressing whom, what tone the messages convey and what the exchange may mean for a particular participant.

The last time Hermes posted pages of logs, the group lost the thread of the discussion. Now Hermes offers to explain a finding. Charlie asks, “Are we getting the director’s cut again?” Charlie may be teasing Hermes. The joke may also be a request to keep the explanation short.

An application can distinguish conversation from notices, look up earlier events and request a reading. For example, it can decide whether an agent should participate even when nobody mentions it by name.

The application starts Nunchi locally and calls its JSON-RPC 2.0 API. It supplies the conversation, configures any model endpoints and controls participation.

Integrations with caller applications are **out of scope**. These include MCP bridges, agent plugins and agent runners.

## Development stages

| Stage | Outcome | Status |
| --- | --- | --- |
| [Capability model] | What the library must do and for whom | Agreed |
| [Design] | Public contracts, architecture and verification criteria | Agreed |
| [API contracts](../api/README.md) | JSON schemas and examples for all 21 operations | In review |
| [Technical design] | Python implementation and JSON-RPC call sequences | Agreed |
| [Implementation plan] | Tasks, dependencies, acceptance criteria and evaluations | Agreed |
| Build and verification | Evidence that the library works as intended | Implementation paused |

The [implementation plan] verifies [conversation recognition](../evals/README.md#recognition-cases) on isolated events first. Once that is verified, the first social reading uses the Trivia exchange to interpret Alice’s question.

Evaluation will determine which assessment methods and defaults to ship. The [changelog] records revisions to the capability model.

[capability model]: Nunchi-Capability-Model.md
[design]: Nunchi-Design.md
[technical design]: Nunchi-Technical-Design.md
[implementation plan]: Nunchi-Plan.md
[changelog]: Nunchi-Changelog.md

# Nunchi

[API schemas and examples](../api/README.md#operations) · [Identification and retries](../api/README.md#identifying-records) · [Recognition cases](../evals/README.md#recognition-cases) · [Verification checks](../evals/README.md#verification-checks) · [Original scenes](../evals/scenes/README.md)

Nunchi provides social readings of shared conversations. The calling application supplies events and decides how to use the results.

Integrations with caller applications are **out of scope**. These include MCP bridges, agent plugins and agent runners.

| Document | Purpose |
| --- | --- |
| [Overview](Nunchi-Overview.md) | Product and development status |
| [Capability model](Nunchi-Capability-Model.md) | Scope and requirements |
| [Design](Nunchi-Design.md) · [PDF](Nunchi-Design.pdf) | Behaviour, operations and acceptance criteria |
| [API contracts](../api/README.md) | Request and response schemas, examples for all 21 methods and [defaults and edge cases](../api/README.md#defaults-and-edge-cases) |
| [Technical design](Nunchi-Technical-Design.md) · [PDF](Nunchi-Technical-Design.pdf) | Python, JSON-RPC, storage, assessment and verification |
| [Implementation plan](Nunchi-Plan.md) | Dependencies, tasks and evaluation sequence |
| [Changelog](Nunchi-Changelog.md) | Capability model revisions |

The [recognition study](../evals/recognition/README.md) provides background for selecting cases. The [original scenes](../evals/scenes/README.md) are for later social evaluations. Treat history before the empty commit as recovery material only.

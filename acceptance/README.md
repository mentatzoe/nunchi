# Foundation acceptance tests

The [contract baseline](https://github.com/mentatzoe/nunchi/tree/e6f91524545c9cb136b1487a747ac0a6ccd73f44) is `e6f9152`. Run these commands from the checkout containing this suite with CPython 3.15 and its standard `venv` and `pip` support. The runner uses the schemas, examples, offline checks and exporter in **this checkout**. The candidate can be in a separate checkout. Record both revisions with the results.

## Run

Before the implementation is available, verify the baseline and test tools.

```sh
python3.15 -B acceptance/run.py --preflight
```

For acceptance, run both the installed product tests and the separate CI check. The two checks run independently so a product failure need not block workflow inspection.

```sh
git rev-parse HEAD
git -C /path/to/clean/candidate rev-parse HEAD
python3.15 -B acceptance/run.py --source /path/to/clean/candidate
python3.15 -B acceptance/run.py --actions /path/to/clean/candidate
```

Use `.` for a clean checkout containing both. The source run builds a wheel from the current Git index in a fresh directory, excluding local files, caches and history. For a build requiring Git metadata or a different build procedure, supply the resulting wheel directly.

```sh
python3.15 -B acceptance/run.py --wheel /path/to/candidate.whl
```

Both product modes run preflight, install the wheel and its dependencies into a second fresh environment, run `pip check`, then launch the installed `nunchi rpc` by absolute path outside the checkout. A missing package or command fails the run. Product modules are never imported by the tests. Temporary homes isolate saved configuration, logs, stores and working directories. The child environment includes only basic OS settings and explicit test inputs. Only synthetic credentials are used.

**Offline CI.** Provision dependencies before disconnecting. Stage the test wheels using the target Python and platform.

```sh
python3.15 -m pip download -r acceptance/requirements.txt -d /path/to/wheels
python3.15 -B acceptance/run.py --preflight --wheelhouse /path/to/wheels
```

For product runs, include the candidate's runtime dependencies and, for source builds, its build dependencies in the same directory. Add `--wheelhouse /path/to/wheels` to either acceptance command to disable package indexes. Without this option pip can download dependencies during setup. Use CI network isolation to deny external egress while allowing loopback. One test watches a temporary local port for unexpected connections. No judge, real provider, account or CI secret is needed.

The runner returns nonzero on failure. The 15-second pipe watchdog and five-minute subprocess limit are test safeguards. Review skips for permission-bit tests on Windows or privileged runners. A separate save failure test obstructs the file path on every platform.

## Requirements and tests

| Requirement at this stage | Executable evidence |
| --- | --- |
| [Clean environment and export](../docs/Nunchi-Plan.md#repository-and-environment-preparation) | [run.py](run.py) provisions isolated environments with fresh caches and runs the unchanged contract suite. [Baseline](test_preflight.py) validates the exported `build-lookup` setup, individual event and final request without executing them. |
| [Installation](../docs/Nunchi-Technical-Design.md#packaging-and-process-lifecycle) | [Installation](test_package.py) checks the installed command belongs to the candidate distribution, records dependency versions and checks Pydantic v2. It detects evaluation paths and byte-identical copies of evaluation files in the wheel. |
| [Push and pull request checks](../docs/Nunchi-Plan.md#evaluation-infrastructure) | [OfflineActions](test_actions.py) looks for both contract and implementation test commands on both events and flags explicit access to the live environment or evaluation key. |
| [JSON-RPC and shutdown](../docs/Nunchi-Technical-Design.md#protocol-behaviour) | [Protocol](test_rpc.py) checks UTF-8 lines, continued service after errors, IDs, notifications, mixed and empty batches, independent replies, cancellation, EOF drain and broken output. [The client](harness.py) validates every normal output frame and each reply, including protocol and application errors. |
| [Request IDs](../api/README.md#request-ids) | [Protocol](test_rpc.py) sends raw decimal, exponent, rounding and underflow cases as calls and cancellation targets. It checks rollback, mixed string and integer IDs, adjacent large integers and invalid batch entries. [Preflight](test_preflight.py) rejects float IDs on single and batch replies, including a decimal reply to an integer call. |
| [Startup and paths](../evals/README.md#start-up-and-store-paths) | [Startup](test_startup.py) checks platform defaults, relative paths, precedence, incomplete defaults, overridden selections, fatal sources and observable filesystem effects. A complete unresolved pair remains visible with a warning, blocks fallback, allows unrelated changes and can be repaired in the same process. Explicit reselection requires a match. |
| [Connections and saving](../api/README.md#connections) | [Configure](test_configure.py) checks all five protocol selectors, implicit field omission, trusted sources, whole replacements, missing credentials, process isolation, lazy store selection, explicit persistence, restart elsewhere, independent concurrent saves and rollback. |
| [Connection resolution](../evals/README.md#connection-resolution) | [ConnectionResolution](test_connections.py) checks exact selectors, shared gateways, moving a named connection, temporary and environment-only definitions, masked saved defaults, stale writers and competing saves. A rejected patch must return `1001 invalid_input` with the specified reason and pointer, preserve unsaved settings and leave the file byte-for-byte unchanged or absent. Tests check restart and recovery separately. |
| [Input recovery](../api/README.md#recovering-from-errors) | [Invalid changes](cases.py) and `Configure` distinguish `-32602` parameter failures from resolution and storage failures. Invalid names point to `/params/connections` without revealing the name. Field errors under valid names include the escaped name. Tests check redaction, rollback and correction. [PipeChecks](test_preflight.py) uses fixed bytes from examples to test the client itself. |

## What the results establish

- **CI evidence.** The plan specifies the events and checks. It leaves the offline CI provider, job names and commands open. `--actions` inspects GitHub Actions YAML for unfiltered events and direct Python unittest, pytest or suite invocations. Missing evidence returns nonzero. Wrappers, filters, reusable workflows, expressions and other providers may need separate review. Confirm from actual push and pull request runs that the right tests ran, failures propagated and no provider access was available. A declaration alone cannot establish that.
- **Configuration.** The [request schema](../api/requests/configure.schema.json) has no read-only call. State probes add an unrelated connection without saving it. An explicit selector must match exactly one local definition and keep its original name or URL. A matching definition suffices without a key or live provider. For conflicting fields the tests accept pointers to the implicated fields. Only prescribed reasons are compared literally. Diagnostic checks use patterns for source, reason and guidance. Review equivalent wording or unclear advice manually.
- **Concurrency.** There is no public way to hold `configure` pending. The ID tests allow sequential completion and check a duplicate or cancellation response when the race occurs. A separate two-process test checks that only one of two incompatible saves commits, in either order. The stale-writer test waits for another process to commit before trying its change. These checks cannot force a particular interleaving, establish lock internals, prove crash atomicity or observe read-only store opens.
- **Later deliverables.** No record, judge, individual CLI command or tool operation is invoked. Actual store access and compatibility, credential routing, effective protocol defaults, the private registry and injected internal failures need other evidence. The installation test reports APSW, its SQLite version and HTTPX when installed. The suite makes no release claim about absent later dependencies, repackaged evaluation content, other artifacts or untested Python and OS combinations.

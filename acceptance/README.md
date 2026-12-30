# Foundation acceptance tests

The baseline is `44f6277`. Run these commands from the checkout containing this suite with CPython 3.15 and its standard `venv` and `pip` support. The runner uses the schemas, examples, offline checks and exporter in **this checkout**. The candidate can be in a separate checkout.

## Run

Before the implementation is available, verify the baseline and test tools.

```sh
python3.15 -B acceptance/run.py --preflight
```

For acceptance, run both the installed product tests and the separate CI check.

```sh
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
| [Startup and paths](../evals/README.md#start-up-and-store-paths) | [Startup](test_startup.py) checks platform defaults, relative paths, precedence, incomplete defaults, overridden selections, fatal sources, diagnostics and observable filesystem effects. |
| [Connections and saving](../api/README.md#connections) | [Configure](test_configure.py) checks all five protocol selectors, implicit field omission, trusted sources, whole replacements, missing credentials, process isolation, lazy store selection, explicit persistence, restart elsewhere, independent concurrent saves and rollback. |
| [Input recovery](../api/README.md#recovering-from-errors) | [Invalid changes](cases.py) and `Configure` check rejection, preservation of active and saved state, reason codes, request-relative JSON Pointers, escaping, redaction and successful correction. [PipeChecks](test_preflight.py) uses fixed bytes from examples to test the client itself. |

## What the results establish

- **CI evidence.** The plan specifies the events and checks. It leaves the offline CI provider, job names and commands open. `--actions` inspects GitHub Actions YAML for unfiltered events and direct Python unittest, pytest or suite invocations. Missing evidence returns nonzero. Wrappers, filters, reusable workflows, expressions and other providers may need separate review. Confirm from actual push and pull request runs that the right tests ran, failures propagated and no provider access was available. A declaration alone cannot establish that.
- **Configuration.** The [request schema](../api/requests/configure.schema.json) has no read-only call. State probes add an unrelated connection without saving it. The contracts forbid guessing a binding for ambiguous or unknown selectors. They leave the precise point of refusal open. The suite checks that no definition or guessed selection appears. For a unique URL it accepts that URL or its unique name. For conflicting fields it accepts pointers to the implicated fields. Only prescribed reasons are compared literally. Human guidance and source diagnostics also need wording review.
- **Concurrency.** There is no public way to keep `configure` pending. The tests accept sequential completion and check the conflict or cancellation response when the race occurs. A passing run cannot prove that either race was won, that an in-flight operation retained its binding, or that shutdown released every resource. Filesystem comparisons detect observable changes. Read-only opens and crash atomicity remain unverified.
- **Later deliverables.** No record, judge, individual CLI command or tool operation is invoked. Actual store access and compatibility, credential routing, effective protocol defaults, the private registry and injected internal failures need other evidence. The installation test reports APSW, its SQLite version and HTTPX when installed. The suite makes no release claim about absent later dependencies, repackaged evaluation content, other artifacts or untested Python and OS combinations.

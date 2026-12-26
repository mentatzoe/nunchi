# Development evaluation

| Question | Run |
| --- | --- |
| Which messages survive the selected window? | `python -m evals.run` |
| Which notices would be omitted from interpretation? | [Recognition comparison](recognition/) |
| How fast is a 20-event excerpt during concurrent imports? | `python evals/benchmark_history.py` |

The [history benchmark](benchmark_history.py) creates a disposable million-event room. Allow at least 1 GB of temporary space. It measures warm calls to storage in process, excluding JSON-RPC. Setup uses batches of 1,000 events. Timed imports use the normal per-event commits.

Run from the repository root in an environment with the installed `nunchi` executable on `PATH`. The runner communicates through `nunchi rpc` over standard input and output. It never selects reserved cases.

## Check transcripts offline

```sh
python -m evals.run
python -m evals.run --case 25-hosting --window 1 --window 5 --window 8
python -m unittest evals.test_run evals.scenes.test_load
```

The first command checks all 42 development cases without requesting an assessment. Each case gets a temporary SQLite store containing only the history through its last target. The runner checks every recording status, then verifies the event order, authors, content and event types in the returned excerpt. An RPC error, failed recording or unexpected excerpt stops the run with a nonzero exit code.

The second command keeps Alice’s question (`e8`) as the target. A one-event window omits Codex’s earlier remark (`e4`). A five-event window includes it, and eight events include Charlie’s suggestion and Alice’s conditional offer too. Repeat `--case` or `--window` to compare selections. The default window includes every available event.

Each line of standard output is a JSON object for one case and window. `covered` counts how many of the `relevant` events appear, and `missing_relevant` lists the rest. A small window can legitimately omit relevant context. These counts measure coverage alone.

## Request readings explicitly

`--live` sends the selected conversations to a model. Set `NUNCHI_ENDPOINTS` to the approved JSON endpoint map, `NUNCHI_ENDPOINT` to a name in that map and `NUNCHI_MODEL` to the model identifier in the process environment. Keep credentials out of command arguments and result files. Without a case filter the flag requests readings for every development case. Each window requests a separate reading, which may involve several provider calls.

```sh
python -m evals.run --live --case 07-address --case 25-offer
python -m evals.run --live --case 24-teasing --case 24-brevity --window 3 --window 15
```

Live reports include the reading’s own coverage, recognition, addressees, classifications and summary. Check the individual statuses for omitted or failed parts. A successful process exit means the replay completed. Partial readings and incorrect assessments remain visible in the reports.

Only two labelled cases produce automatic checks. For scene 07, the runner compares the reported addressees of `e11` and asks a separate classification question about who answered. For scene 25, it asks whether `e4` explicitly offers to host. Each check reports `correct`, `incorrect` or `missing`. The expected answers stay local.

The two questions about scene 24 run independently. Charlie’s remark may tease Hermes and ask for brevity at the same time. These and all other open surveys have no automatic grade. Compare the returned assessments and summaries against the [case questions](scenes/cases.jsonl). See [scene preparation](scenes/README.md) for provenance and split choices.

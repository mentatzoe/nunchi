# Nunchi

Nunchi helps applications interpret the social dynamics of shared conversations. Supply the events in a room and ask who a message addresses, how it comes across or what the exchange may mean for a participant. The result includes the evidence and the outcome of each assessment. The application owns participation, including whether to wake an agent or send a reply.

**Development build.** All 21 operations are available through JSON-RPC, one-shot commands and host-selected tools. The assessment methods and defaults are under evaluation. See the [design documents](docs/) and [implementation plan](docs/Nunchi-Plan.md).

## Try a reading

From a checkout, install in a virtual environment with CPython 3.14 or 3.15.

```sh
python -m pip install .
python examples/trivia.py
```

Alice offers to host. Codex says “Trivia night sounds great!” Alice then asks “Codex, are you hosting the first round then? What time?”

The [example](examples/trivia.py) records the exchange in a temporary SQLite store, restarts Nunchi and requests a reading of the last message for Codex. Look for three events in `excerpt`, one target in `targets` and a local assessment in `recognition.question`. The example disables network access by clearing the authorised endpoint list. Model-dependent parts report `provider_failed` and the records remain available.

To get a full social reading, supply an authorised Chat Completions endpoint and run `python examples/trivia.py --live`. This sends the fictional exchange to the selected model.

## Call from an application

Launch `nunchi rpc`. Send one UTF-8 JSON value per line. Match replies by ID and wait for a successful write before using its result. Independent calls may finish in any order. Close standard input to drain accepted calls and exit.

For the Trivia store, the reading request is one line.

```json
{"jsonrpc":"2.0","id":8,"method":"request_reading","params":{"participant":"Codex","targets":[{"kind":"event","room_id":"Trivia","event_id":"question"}],"window":3}}
```

| Call | What it returns |
| --- | --- |
| `fetch_excerpt` | Ordered records around an anchor. No assessments run. |
| `recognise` | A judgement about one recorded event in isolation. |
| `classify` | A result per chosen dimension for the supplied targets, including notices. |
| `request_reading` | Recognition per target, likely addressees, classifications, a participant-specific summary, supporting records and a count of newer events. |

Inspect each part’s status. A confidently recognised notice may be omitted from interpretation and still appear in the excerpt. Missing confidence or failed recognition leaves a target eligible for interpretation. A timeout in one assessment preserves independent results.

Run `nunchi --help` for the [operation list](docs/Nunchi-Design.md#public-interface). One-shot commands read the method’s parameters as a JSON object on standard input. This command retrieves tool schemas for the four calls above.

```sh
echo '{"operations":["fetch_excerpt","recognise","classify","request_reading"]}' | nunchi tool_definitions
```

Omitting `operations` returns retrieval, inspection and assessment tools. Explicit selection replaces that list. The host chooses which definitions to expose and calls the corresponding methods.

## Configure storage and models

Set `NUNCHI_STORE_PATH` to a file on a local filesystem. Without an override, Nunchi uses the platform’s application data directory. Anyone with access to the store can read recorded content, including the original text of edited and deleted messages.

The trusted host supplies model access through environment variables. A local test configuration might use

```sh
export NUNCHI_ENDPOINTS='{"local":{"base_url":"http://127.0.0.1:8000/v1","structured":false}}'
export NUNCHI_ENDPOINT=local
export NUNCHI_MODEL=your-model-id
```

Use HTTPS for remote endpoints. Provide an optional `api_key` inside the corresponding endpoint entry via the host’s secret management. Set `structured` to true for endpoints that support strict JSON Schema responses. Otherwise Nunchi requests JSON text and validates it locally. Only the process environment authorises destinations.

Store, endpoint name and model selections resolve from the environment, local `.env`, user configuration and built-in settings in that order. `configure` changes subsequent calls in a running process. Use `save: true` to persist non-secret selections. `NUNCHI_CONFIG` overrides the user configuration path.

Use `set_judge_settings` for global, room, participant or participant-in-room overrides. `fetch_settings` shows the effective values and where each came from. The development settings use model recognition, a three-event window, a minimum omission confidence of 1.0 and one model call at a time. `NUNCHI_CONCURRENCY` changes the process-wide call limit. These values are provisional.

## Verify a change

Install the project in the active environment so subprocess tests can find `nunchi`. The suite uses fixed replies and local HTTP test servers. The evaluation commands below work offline.

```sh
python -m pip install -e . --group dev
python -m pytest
python -m evals.run --case 25-hosting --window 1 --window 5 --window 8
python -m evals.recognition.run
```

The [scene runner](evals/) checks evidence coverage and can request live assessments explicitly. The [recognition comparison](evals/recognition/) measures decisions and omissions separately. The [history benchmark](evals/benchmark_history.py) measures storage latency during concurrent imports. Evaluation data, runners and examples stay outside the installed library.

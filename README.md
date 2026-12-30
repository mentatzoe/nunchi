# Nunchi

Nunchi provides social readings of shared conversations. The calling application supplies events and decides how to use the results. See the [documentation](docs/README.md) and [API contracts](api/README.md).

**Status.** This version answers one of the 23 documented methods, [`configure`](api/README.md#connections). Every other method returns `-32601`. Nothing is recorded or assessed yet, and no store is created.

## Install

Nunchi needs CPython 3.14 or later. From a checkout:

```sh
python3 -m venv .venv
. .venv/bin/activate          # On Windows: .venv\Scripts\activate
python -m pip install .
```

## Run

`nunchi rpc` reads one JSON-RPC 2.0 request or batch per line from standard input and writes one reply per line to standard output. It exits once its input ends and every accepted call has its reply.

```sh
echo '{"jsonrpc":"2.0","id":1,"method":"configure","params":{"store_path":"trivia.sqlite"}}' | nunchi rpc
```

```json
{"jsonrpc":"2.0","id":1,"result":{"store_path":"/home/alice/project/trivia.sqlite","provider":null,"connections":{}}}
```

Add `"save": true` to keep a change for later processes. Without it, the change lasts as long as the process.

A default provider has to [match one defined connection](api/README.md#connection-checks), by name or exact base URL. A saved default also has to match after a restart, so save a new connection in the same call.

Settings come from the process environment, then `.env` in the starting directory, then the user's `config.toml`. The API documents the [settings](api/README.md#connections) and the [start-up rules](api/README.md#start-up-and-store-paths). Diagnostics go to standard error and never quote a rejected value.

| Exit status | Meaning |
| --- | --- |
| 0 | The input ended and every reply was written. |
| 1 | Standard input or output failed, for example because the caller closed the output early. |
| 2 | The command line or a configuration source is invalid. No request was read. |
| 130 | Interrupted from the keyboard. |

Saving creates `config.toml.lock` beside the user file so that processes take turns. It stays there and holds no settings.

## Develop

Install the package with the test and analysis tools, then run the checks. They need no model endpoint, credential or existing store.

```sh
python -m pip install --editable . --group dev --requirement api/checks/requirements.txt

python -m unittest discover -s api/checks    # The published contracts
python -m unittest discover -s tests         # The installed command
python evals/export.py build-lookup          # The requests for one recognition case
ruff check && ruff format --check src && mypy
```

The tests start the installed `nunchi` command with a temporary home directory, so your own settings neither affect them nor change. [Continuous integration](.github/workflows/ci.yml) runs the contract checks, tests and export on Linux, macOS and Windows against a regular, non-editable installation. Static analysis runs on Linux and also checks the types of the Windows code.

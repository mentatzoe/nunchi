"""Build the offline review from the API index, examples and schemas. Standard library only."""

import argparse
import json
import posixpath
import re
import subprocess
from collections import defaultdict
from html import escape
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
API = HERE.parent
README = (API / "README.md").read_text(encoding="utf-8")
TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null')


def files(pattern):
    return {path.relative_to(API).as_posix(): json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(API.glob(pattern))}


SCHEMAS = files("**/*.schema.json")
EXAMPLES = files("examples/**/*.json")


def anchor(path):
    return path.removesuffix(".json").removesuffix(".schema").replace("/", "-")


def operations():
    """Take groups and primary example paths from the operation tables."""
    groups, primary = {}, {}
    index = README.split("## Operations\n")[1].split("\n## ")[0]
    for line in index.splitlines():
        if line.startswith("### "):
            group = line[4:]
            groups[group] = []
        if line.startswith("| ["):
            method = re.search(r"\x60(\w+)\x60", line)[1]
            path = re.search(r"\((examples/[^)]+\.json)\)", line)[1]
            if EXAMPLES[path]["request"]["method"] != method or method in primary:
                raise ValueError(f"Check the operation row for {method}")
            primary[method] = path
            groups[group].append(method)
    return groups, primary


GROUPS, PRIMARY = operations()


def pretty(value, level=0):
    """Keep short references together and wrap nested objects."""
    raw = json.dumps(value, ensure_ascii=False)
    if not value or not isinstance(value, (list, dict)):
        return raw
    sequence = isinstance(value, list)
    items = value if sequence else value.values()
    if level and len(raw) < 64 and all(not isinstance(v, (list, dict)) for v in items):
        return raw
    indent = "  " * level
    if sequence:
        lines = [pretty(v, level + 1) for v in value]
    else:
        lines = [json.dumps(k, ensure_ascii=False) + ": " + pretty(v, level + 1)
                 for k, v in value.items()]
    body = ",\n".join(indent + "  " + line for line in lines)
    return ("[" if sequence else "{") + "\n" + body + "\n" + indent + ("]" if sequence else "}")


def highlight(value, path):
    text = pretty(value)
    definitions = SCHEMAS.get(path, {}).get("$defs", {})

    start = text.find('"$defs": {')

    def token(match):
        raw = match[0]
        label = escape(raw, quote=False)
        if text[max(0, match.start() - 8):match.start()] == '"$ref": ':
            other, _, pointer = json.loads(raw).partition("#")
            dest = posixpath.normpath(posixpath.join(posixpath.dirname(path), other)) if other else path
            key = anchor(dest)
            if pointer.startswith("/$defs/"):
                key += "--" + pointer.split("/")[2]
            return f'<a class="ref" href="#{escape(key)}">{label}</a>'
        prefix = ""
        if text[match.end():match.end() + 1] == ":":
            kind = "key"
            if (match.start() > start >= 0 and raw[1:-1] in definitions
                    and text[match.start() - 5:match.start()] == "\n    "):
                prefix = f'<i id="{anchor(path)}--{escape(raw[1:-1])}"></i>'
        else:
            kind = "str" if raw.startswith('"') else "num"
        return f'{prefix}<span class="{kind}">{label}</span>'

    # Outside string literals JSON contains only punctuation, numbers and whitespace.
    lines = TOKEN.sub(token, text).split("\n")
    return "\n".join(f'<span class="ln" style="--pad:{min(14, len(s)-len(s.lstrip())+2)}ch">{s}</span>'
                     for s in lines)


def block(path, label, value, field=""):
    return (f'<div class="block"><div class="cap"><strong>{label}</strong>'
            f'<button type="button" class="copy" aria-label="Copy {label} JSON">Copy</button></div>'
            f'<pre data-file="{escape(path)}" data-field="{field}" tabindex="0">'
            f'{highlight(value, path)}</pre></div>')


def exchange(path):
    pair = EXAMPLES[path]
    if "request" not in pair:
        return block(path, "Notification", pair)
    return ('<div class="pair">' + block(path, "Request", pair["request"], "request")
            + block(path, "Response", pair["response"], "response") + '</div>')


def details(path, label):
    schema = path in SCHEMAS
    body = block(path, "JSON Schema", SCHEMAS[path]) if schema else exchange(path)
    kind = "raw" if schema else "extra"
    return (f'<details id="{anchor(path)}" class="{kind}"><summary>{escape(label)}</summary>'
            f'{body}</details>')


def alternatives():
    groups = defaultdict(list)
    labels = {}
    for title, path in re.findall(r"\[([^\]]+)\]\((examples/[^)]+\.json)\)", README):
        if title not in ("JSON", "Trivia"):
            labels.setdefault(path, title)
    labels.update({
        "examples/variants/lookup.json": "Bot answering a lookup",
        "examples/variants/pipeline.json": "Automatic build notice",
        "examples/variants/trigger-missing.json": "Build result with no trigger",
        "examples/variants/reading-by-id.json": "Same reading by ID",
        "examples/variants/reading-by-account.json": "Reading by channel and account IDs",
        "examples/variants/recognition-only.json": "Recognition without interpretation",
        "examples/variants/partial-reading.json": "Excerpt tone times out",
        "examples/variants/room-disagreement.json": "Conflicting room IDs",
        "examples/variants/selector-not-found.json": "No matching message",
        "examples/variants/multiple-targets-ambiguous.json": "Second target is ambiguous",
        "examples/variants/search-empty.json": "Empty search result",
        "examples/variants/second-participant.json": "Register Codex in Trivia",
    })
    for path, pair in EXAMPLES.items():
        if path in PRIMARY.values():
            continue
        req = pair.get("request")
        method = req.get("method") if isinstance(req, dict) else None
        if path.endswith("/cancelled.json"):
            method = None
        if path.count("/") == 1:
            label = "Trivia · original ID example"
        else:
            label = labels.get(path, Path(path).stem.replace("-", " ").capitalize())
            if label.lower() in ("recognise", "1009 ambiguous_match"):
                label = Path(path).stem.replace("-", " ").capitalize()
        groups[method].append(details(path, label))
    return groups


def operation(method, variants):
    path = PRIMARY[method]
    req, res = (f"{folder}/{method}.schema.json" for folder in ("requests", "responses"))
    description = SCHEMAS[req]["description"] + " " + SCHEMAS[res]["description"]
    body = (f'<section class="method" id="{method}"><h2><code>{method}</code></h2>'
            f'<p class="desc">{inline(description)}</p>'
            f'<div class="primary" id="{anchor(path)}">{exchange(path)}</div>'
            f'<div class="schema-pair">{details(req, "Request schema")}'
            f'{details(res, "Response schema")}</div>')
    if variants:
        body += '<div class="variant"><h3>Other examples</h3>' + "".join(variants) + '</div>'
    return body + '</section>'


def inline(text):
    def link(match):
        return f'<a href="#{anchor(match[2])}">{match[1]}</a>'

    text = re.sub(r"\x60([^\x60]+)\x60", r"<code>\1</code>", escape(text))
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    return re.sub(r"\[([^]]+)\]\(([^)]+)\)", link, text)


def documentation(title):
    """Render the paragraphs and tables used in the API index."""
    source = README.split("# " + title + "\n", 1)[1].strip()
    source = re.split(r"\n#{1,3} ", source, 1)[0]
    output = []
    for part in re.findall(r"\x60{3}.*?\x60{3}|[^\n]+(?:\n[^\n]+)*", source.strip(), re.S):
        if part.startswith("\x60\x60\x60toml"):
            snippet = "\n".join(part.splitlines()[1:-1])
            output.append(f'<code style="display:block;white-space:pre-wrap">{escape(snippet)}</code>')
            continue
        if part.startswith("\x60\x60\x60"):
            continue
        if part.startswith("For example, these are"):
            continue
        if not part.startswith("|"):
            output.append(f"<p>{inline(part)}</p>")
            continue
        rows = [line.strip("| ").split(" | ") for line in part.splitlines()]
        heads = rows[0]
        output.append('<table class="choices"><thead><tr>')
        output.extend(f'<th>{escape(name)}</th>' for name in heads)
        output.append("</tr></thead><tbody>")
        for row in rows[2:]:
            output.append(f"<tr><th>{inline(row[0])}</th>")
            for name, cell in zip(heads[1:], row[1:], strict=True):
                output.append(f'<td data-label="{escape(name)}">{inline(cell)}</td>')
            output.append("</tr>")
        output.append("</tbody></table>")
    return "".join(output)



def navigation(groups):
    sections = {
        "Review": [("top", "Compare the calls"), ("capabilities", "Capability contracts"),
                   ("evidence", "Event evidence"), ("identification", "Identifying records"),
                   ("ambiguity", "Ambiguity and retries"), ("decisions", "Defaults and edge cases"),
                   ("assessments", "Interpreting assessment results"),
                   ("dimensions", "Selecting classification dimensions"), ("prevention", "Error prevention"), ("recovery", "Recovering from errors")],
        **{title: [(m, m) for m in methods] for title, methods in groups.items()},
        "Reference": [("connections", "Connections"), ("checks", "Connection checks"),
                      ("startup", "Start-up and store paths"),
                      ("supporting", "Supporting records"), ("events-admin", "Correcting and erasing events"),
                      ("updates", "Updating rooms and participants"),
                      ("imports", "Import failures"), ("cli", "CLI output"), ("protocol", "Request IDs, batches and cancellation"),
                      ("definitions", "Shared schemas")],
    }
    sidebar, menu = [], []
    for title, links in sections.items():
        sidebar.append(f'<div><h3>{escape(title)}</h3>')
        menu.append(f'<optgroup label="{escape(title)}">')
        for key, label in links:
            style = ' class="mono"' if key in PRIMARY else ""
            sidebar.append(f'<a href="#{key}"{style}>{escape(label)}</a>')
            menu.append(f'<option value="{key}">{escape(label)}</option>')
        sidebar.append("</div>")
        menu.append("</optgroup>")
    return "".join(sidebar), "".join(menu)


def introduction():
    def result(method):
        return EXAMPLES[PRIMARY[method]]["response"]["result"]

    room = result("set_room")
    names = {r["participant"]["participant_id"]: r["participant"]["names"][0]
             for r in result("list_participants")}
    messages = result("request_reading")["excerpt"]["events"]
    channel = f"{room['platform'].title()} / {room['server_name']} / #{room['name']}"
    conversation = "".join(
        f'<div class="message"><b>{escape(names[e["author_id"]])}</b>'
        f'<span>{escape(e["content"])}</span></div>' for e in messages
    )
    recognition = result("recognise")["assessment"]["value"]["category"]
    tone = result("classify")["classifications"][0]["assessment"]["value"]["category"]
    reading = result("request_reading")
    audience = reading["addressees"][0]["assessment"]["value"]["audience"]
    participants = ", ".join(names.get(p, p) for p in audience["participant_ids"])
    tones = {c["scope"]: c["assessment"]["value"]["category"].replace("_", " ")
             for c in reading["classifications"] if c["dimension"] == "tone"}
    return f"""
    <section id="top">
      <div class="kicker">Nunchi API · JSON-RPC 2.0</div>
      <h1>One question, three calls</h1>
      <p class="lead">Two Discord servers have a channel called #memes. The caller selects
      Games Night, then matches Alice’s message by author and text in the same request.</p>
      <div class="records">
        <a href="#set_room">Room and platform</a>
        <a href="#set_participant">Participant and account</a>
        <a href="#record_events">Recorded events</a>
      </div>
      <div class="exchange"><div class="channel">{escape(channel)}</div>{conversation}</div>
      <div class="compare">
        <a href="#recognise"><code>recognise</code><span>Is the message conversational?</span>
        <b>{escape(recognition)}</b></a>
        <a href="#request_reading"><code>request_reading</code><span>Who is addressed? How does the tone compare?</span>
        <b>{escape(participants)} · {escape(tones["targets"].capitalize())} question · {escape(tones["excerpt"].capitalize())} exchange</b></a>
        <a href="#classify"><code>classify</code><span>What is the message’s tone?</span>
        <b>{escape(tone)}</b></a>
      </div>
      <p class="fine">Illustrative assessments. <a href="#assessments">How to read the results</a> · <a href="#capabilities">Capabilities</a> ·
      <a href="#evidence">Event evidence</a> · <a href="#identification">Lookup options</a> ·
      <a href="#ambiguity">Ambiguity and retries</a> · <a href="#events-admin">Correction and erasure</a> · <a href="#checks">Connection checks</a> · <a href="#prevention">Error prevention</a> · <a href="#recovery">Recovering from errors</a> ·
      <a href="#examples-variants-reading-by-id">The same reading by ID</a></p>
    </section>"""


def revision():
    try:
        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=API, text=True, stderr=subprocess.DEVNULL
            ).strip()
        if not git("status", "--porcelain", "--", "."):
            return git("rev-parse", "HEAD")
    except (OSError, subprocess.CalledProcessError):
        pass
    return ""


def render():
    groups = dict(GROUPS)
    reading = "Recognition and social reading"
    groups = {reading: groups.pop(reading), **groups}
    sidebar, menu = navigation(groups)
    variants = alternatives()
    body = [introduction()]
    for title, methods in groups.items():
        if title != reading:
            body.append(f'<div class="group">{escape(title)}</div>')
        body.extend(operation(m, variants[m]) for m in methods)
        if title == reading:
            body.append(
                '<section id="capabilities"><h2>Capability contracts</h2>'
                + documentation("Capability contracts") + '</section>'
                '<section id="evidence"><h2>Event evidence</h2>'
                + documentation("Event evidence") + '</section>'
                '<section id="identification"><h2>Identifying records</h2>'
                '<p><a href="#request_reading">Full reading by name</a> · '
                '<a href="#examples-variants-reading-by-id">Same reading by ID</a> · '
                '<a href="#types-selectors">Selector schemas</a></p>'
                + documentation("Identifying records") + '</section>'
                '<section id="ambiguity"><h2>Ambiguity and retries</h2>'
                + documentation("Ambiguity and retries") + '<h3>Identification by operation</h3>'
                + documentation("Identification by operation") + '</section>'
                '<section id="decisions"><h2>Defaults and edge cases</h2>'
                + documentation("Defaults and edge cases") + '</section>'
            )
    for key, title in (("assessments", "Interpreting assessment results"),
                       ("dimensions", "Selecting classification dimensions"),
                       ("prevention", "Error prevention"), ("recovery", "Recovering from errors"), ("connections", "Connections"), ("checks", "Connection checks"),
                      ("startup", "Start-up and store paths"),
                       ("supporting", "Supporting records"), ("events-admin", "Correcting and erasing events"),
                       ("updates", "Updating rooms and participants"),
                       ("imports", "Import failures"), ("cli", "CLI output")):
        body.append(f'<section id="{key}"><h2>{title}</h2>' + documentation(title) + '</section>')
    body.append('<section id="protocol"><h2>Request IDs, batches and cancellation</h2>'
                + documentation("Request IDs")
                + '<p class="desc">Match replies by request ID. Cancellation receives no separate reply. For a stopped import, <a href="#imports">inspect the processed items</a> before resuming.</p>'
                + "".join(variants[None]) + '</section>')
    body.append('<section id="definitions"><h2>Shared schemas</h2>'
                '<p class="desc">Select a <code>$ref</code> to open its definition.</p>')
    for path, schema in SCHEMAS.items():
        if not path.startswith(("requests/", "responses/")):
            body.append(details(path, schema["title"].split(" · ")[-1]))
    body.append('</section>')
    sha = revision()
    source = (f'<a href="https://github.com/mentatzoe/nunchi/tree/{sha}/api">{sha[:7]}</a>'
              if sha else "Local checkout")
    body.append(f'<footer>{source} · {len(PRIMARY)} operations · {len(SCHEMAS)} schemas · '
                f'{len(EXAMPLES)} example files</footer>')

    def asset(name):
        return (HERE / name).read_text(encoding="utf-8")

    return Template(asset("page.html")).substitute(
        css=asset("style.css"), script=asset("interact.js"), version=sha[:7] or "Local",
        menu=menu, sidebar=sidebar, content="\n".join(body)
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?",
                        default=API.parent / "build" / "Nunchi-API-review.html")
    out = parser.parse_args().output
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(), encoding="utf-8")
    print(out)

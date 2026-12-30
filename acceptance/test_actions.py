"""Static evidence about CI subscriptions and explicit live-eval bindings."""

import os
import re
import unittest
from pathlib import Path

import yaml


def subscribed(workflow, event, *, unfiltered=False):
    on = workflow.get("on", {})
    if isinstance(on, str):
        return on == event
    if isinstance(on, list):
        return event in on
    if event not in on:
        return False
    # Filters, even ones collectively covering all refs, require inspection.
    return not unfiltered or not on[event]


def offline_jobs(workflow, event):
    if not subscribed(workflow, event):
        return
    for name, job in workflow.get("jobs", {}).items():
        condition = job.get("if", "")
        match = re.fullmatch(
            r"\s*(?:\$\{\{\s*)?github\.event_name\s*==\s*['\"](\w+)['\"]\s*(?:\}\})?\s*", condition
        )
        if condition == "false" or (match and match[1] != event):
            continue
        yield name, job


def live_binding(workflow, job):
    env = job.get("environment", "")
    if isinstance(env, dict):
        env = env.get("name")
    if env == "live-evals":
        return True
    return bool(
        re.search(r"secrets(?:\.|\[['\"])NUNCHI_EVAL_API_KEY\b", str([workflow.get("env"), job]), re.I)
    )


def check_commands(job):
    """Recognise direct invocations only. Unknown wrappers need run evidence."""
    if job.get("continue-on-error") == "true":
        return
    for step in job.get("steps", []):
        if step.get("if") == "false" or step.get("continue-on-error") == "true":
            continue
        for line in step.get("run", "").replace("\\\n", " ").splitlines():
            command = re.sub(r"^\s*(?:uv\s+run\s+)?", "", line)
            command = re.sub(r"^python[\d.]*\s+(?:-[BIEs]+\s+)*(?:-m\s+)?", "", command)
            if "||" in command:
                continue
            if re.match(r"(?:\./)?acceptance/run\.py\s.*--(?:wheel|source)\b", command):
                yield "contracts"
                yield "implementation"
            elif re.match(r"(?:unittest|pytest)(?:\s|$)", command):
                yield "contracts" if "api/checks" in command else "implementation"


class OfflineActions(unittest.TestCase):
    def test_push_and_pull_request_without_live_access(self):
        directory = Path(os.environ["ACCEPTANCE_REPOSITORY"]) / ".github/workflows"
        workflows = {}
        for path in sorted(directory.glob("*")):
            if path.suffix in (".yml", ".yaml"):
                # BaseLoader preserves the YAML key "on" as a string.
                workflows[path.name] = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        for event in ("push", "pull_request"):
            with self.subTest(event=event):
                evidence = set()
                for filename, workflow in workflows.items():
                    for name, job in offline_jobs(workflow, event):
                        label = f"{filename}/{name}"
                        self.assertFalse(live_binding(workflow, job), f"Live binding in {label}")
                        if subscribed(workflow, event, unfiltered=True):
                            evidence.update(check_commands(job))
                missing = {"contracts", "implementation"} - evidence
                self.assertFalse(
                    missing,
                    f"Unverified on {event}: {sorted(missing)}. "
                    "Review run evidence for wrappers, filters or other CI systems.",
                )

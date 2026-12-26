"""Coordinate recognition, interpretation and evidence without database access."""

import asyncio

import httpx

from .common import Fault
from .judge import Job, JudgePool, encode, failed
from .reading_evidence import Evidence, event_ref, references

PARTS = ("addressees", "classifications", "summary")
OMITTED = {
    "status": "omitted",
    "reason": "Supported non-conversational finding at or above minimum confidence",
}
UNREQUESTED = {"status": "unrequested"}


def _omit(result: dict, threshold: float) -> bool:
    return (
        result["status"] == "completed"
        and result["category"] == "non_conversational"
        and result["confidence"] is not None
        and result["confidence"] >= threshold
        and result["event"]["event_id"] in result["evidence_ids"]
    )


def _part(job: Job, evidence: dict, result: dict) -> dict:
    part = {
        **job.describe(evidence),
        "method": job.settings.get("method", "model"),
        **result,
    }
    if job.kind == "recognition":
        part.update(event=evidence["event"], references=[event_ref(evidence["event"])])
    else:
        part["participant_id"] = evidence["participant_id"]
    if "error" in result:
        part["error"] = {**result["error"], "part": job.kind}
    return part


def _plan(targets, eligible, dimensions, settings, parts, standalone):
    """Map each desired result position to a job, retaining non-running statuses."""
    positions = {}
    skipped = {}
    allowed = set(eligible)

    def add(key, job, requested=True):
        positions[key] = job
        if not requested:
            skipped[job] = UNREQUESTED
        elif not job.targets:
            skipped[job] = OMITTED

    if not standalone:
        for target in targets:
            job = Job("addressees", settings["addressees"], (target,))
            add(("addressees", target), job, "addressees" in parts)
            if target not in allowed:
                skipped.setdefault(job, OMITTED)

    for dimension in dimensions:
        scopes = ("targets", "excerpt") if dimension == "tone" and not standalone else ("targets",)
        for scope in scopes:
            job = Job(
                "classification",
                settings["classification"],
                eligible,
                scope,
                dimension,
                settings["dimensions"][dimension],
            )
            add((scope, dimension), job, "classifications" in parts)

    if not standalone:
        add("summary", Job("summary", settings["summary"], eligible), "summary" in parts)
    return positions, skipped


class Reader:
    def __init__(self, client: httpx.AsyncClient, limit: int):
        self.pool = JudgePool(client, limit)

    async def _recognise(self, event, cfg, endpoints):
        job = Job("recognition", cfg, (event["event_id"],))
        evidence = {"event": event}
        if len(encode(evidence).encode()) > cfg["input_limit"]:
            result = failed("limit_exceeded", "Event exceeds recognition input limit")
        else:
            result = (await self.pool.evaluate([job], evidence, endpoints))[job]
        return _part(job, evidence, result)

    async def run(
        self, method: str, params: dict, snapshot: dict, settings: dict, endpoints: dict
    ) -> dict:
        targets = snapshot["targets"]
        if not targets:
            raise Fault("invalid_input", "Supply at least one target")
        if any(e["room_id"] != targets[0]["room_id"] for e in targets):
            raise Fault("invalid_input", "Targets must belong to one room")
        if method == "recognise":
            return await self._recognise(targets[0], settings["recognition"], endpoints)

        requested = params.get("dimensions")
        dimensions = list(
            dict.fromkeys(settings["default_dimensions"] if requested is None else requested)
        )
        if any(d not in settings["dimensions"] for d in dimensions):
            raise Fault("invalid_input", "Unknown classification dimension")

        standalone = method == "classify"
        ids = tuple(event["event_id"] for event in targets)
        eligible = ids
        if not standalone:
            cfg = settings["recognition"]
            async with asyncio.TaskGroup() as group:
                tasks = {
                    event["event_id"]: group.create_task(self._recognise(event, cfg, endpoints))
                    for event in targets
                }
            recognition = {key: task.result() for key, task in tasks.items()}
            omissions = {
                key: OMITTED["reason"]
                for key in ids
                if _omit(recognition[key], cfg["minimum_confidence"])
            }
            eligible = tuple(key for key in ids if key not in omissions)

        parts = params.get("parts")
        positions, results = _plan(
            ids,
            eligible,
            dimensions,
            settings,
            PARTS if parts is None else parts,
            standalone,
        )
        selected = Evidence(
            snapshot,
            params.get("participant_id"),
            settings.get("reply_evidence", "link"),
        )
        pending = [job for job in positions.values() if job not in results]
        evidence, errors = selected.select(pending, endpoints)
        results.update(errors)
        runnable = [job for job in pending if job not in errors]
        if runnable:
            results.update(
                await self.pool.evaluate(
                    runnable, evidence, endpoints, settings.get("combine", False)
                )
            )

        def part(key):
            job = positions[key]
            return _part(job, evidence, results[job])

        classifications = {"targets": {d: part(("targets", d)) for d in dimensions}}
        package = {
            **evidence,
            "targets": targets,
            "window": snapshot["window"],
            "shortened": len(evidence["excerpt"]) < len(snapshot["excerpt"]),
            "references": references(evidence),
            "classifications": classifications,
        }
        if not standalone:
            classifications["excerpt"] = (
                {"tone": part(("excerpt", "tone"))} if "tone" in dimensions else {}
            )
            package.update(
                recognition=recognition,
                interpreted_events=list(eligible),
                omissions=omissions,
                addressees={key: part(("addressees", key)) for key in ids},
                summary=part("summary"),
            )
        return package

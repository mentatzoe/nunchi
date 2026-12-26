"""Select one shared interpretation excerpt without modifying the store snapshot."""

from .judge import Job, context_fits, encode, failed, provider_error


def _key(record: dict) -> tuple[str, str]:
    return record["room_id"], record["event_id"]


def event_ref(record: dict) -> dict:
    return {
        "kind": "event",
        "room_id": record["room_id"],
        "event_id": record["event_id"],
    }


def references(evidence: dict) -> list[dict]:
    return [
        {"kind": "room", "room_id": evidence["room"]["room_id"]},
        *(
            {"kind": "participant", "participant_id": p["participant_id"]}
            for p in evidence["participants"]
        ),
        *(event_ref(e) for e in evidence["excerpt"]),
        *(event_ref(e) for e in evidence["reply_evidence"]),
    ]


class Evidence:
    """Project a suffix plus only its own profiles, link states and reply details."""

    def __init__(self, snapshot: dict, participant_id: str | None, reply_mode: str):
        self.snapshot = snapshot
        self.participant_id = participant_id
        self.reply_mode = reply_mode
        self.events = snapshot["excerpt"]
        self.by_key = {_key(e): e for e in self.events}
        if reply_mode != "link":
            self.by_key.update({_key(e): e for e in snapshot.get("reply_originals", [])})
        self.missing = {_key(ref) for ref in snapshot.get("missing", [])}
        self.failures = {_key(item["reference"]): item for item in snapshot.get("failures", [])}

    def suffix(self, start: int) -> dict:
        excerpt = self.events[start:]
        room_id = self.snapshot["room"]["room_id"]
        included = {_key(event) for event in excerpt}
        people = {self.participant_id}
        links = {}
        replies = set()
        for event in excerpt:
            people.add(event.get("author_id"))
            people.add((event.get("trigger") or {}).get("actor_id"))
            people.update(event.get("mentions", []))
            for link in event.get("links", []):
                key = _key(link["target"])
                if key in included:
                    continue
                links[key] = link["target"]
                if link["relation"] == "replies_to" and key[0] == room_id:
                    replies.add(key)
        outside, missing, failures, supplemental = [], [], [], []
        for key, reference in links.items():
            if key in self.missing:
                missing.append(reference)
            elif key in self.failures:
                failures.append(self.failures[key])
            else:
                outside.append(reference)
                if self.reply_mode != "link" and key in replies and key in self.by_key:
                    original = self.by_key[key]
                    fields = {"room_id", "event_id", "author_id"}
                    if self.reply_mode == "text":
                        fields.add("content")
                    supplemental.append({k: v for k, v in original.items() if k in fields})
        participants = [p for p in self.snapshot["participants"] if p["participant_id"] in people]
        known = {p["participant_id"] for p in participants}
        participants.extend(
            {"participant_id": pid, "missing": True} for pid in sorted(people - known - {None})
        )
        return {
            "room": self.snapshot["room"],
            "participant_id": self.participant_id,
            "participants": participants,
            "excerpt": excerpt,
            "missing": missing,
            "outside": outside,
            "failures": failures,
            "reply_evidence": supplemental,
        }

    def select(self, jobs: list[Job], endpoints: dict) -> tuple[dict, dict[Job, dict]]:
        """Preserve the target interval. Tight limits only exclude jobs that cannot fit it."""
        full = self.suffix(0)
        if not jobs:
            return full, {}
        if self.snapshot.get("context_error") or full["failures"]:
            problem = failed("storage_unavailable", "Could not read required context")
            return full, dict.fromkeys(jobs, problem)
        indices = {_key(event): i for i, event in enumerate(self.events)}
        targets = [_key(event) for event in self.snapshot["targets"]]
        if any(key not in indices for key in targets):
            problem = failed("limit_exceeded", "The window excludes a target")
            return full, dict.fromkeys(jobs, problem)

        start = min(indices[key] for key in targets)
        minimum = self.suffix(start) if start else full
        failures = {}
        size = len(encode(minimum).encode())
        for job in jobs:
            if size > job.settings["input_limit"]:
                failures[job] = failed("limit_exceeded", "Required interval exceeds judge limit")
            elif error := provider_error(job, endpoints):
                failures[job] = error
            elif not context_fits([job], minimum, endpoints[job.settings["endpoint"]]):
                failures[job] = failed("limit_exceeded", "Required interval exceeds model context")
        remaining = [job for job in jobs if job not in failures]
        if not remaining or not start:
            return full, failures

        limit = min(job.settings["input_limit"] for job in remaining)

        def fits(evidence):
            return len(encode(evidence).encode()) <= limit and all(
                context_fits([job], evidence, endpoints[job.settings["endpoint"]])
                for job in remaining
            )

        # Search whole-event boundaries, retaining the largest common suffix.
        # Normally adding older records can only increase the encoded size.
        # With supplemental replies, including an original can replace both
        # its details and outside reference, so check those boundaries in order.
        if self.reply_mode != "link":
            for i in range(start - 1, -1, -1):
                earlier = self.suffix(i)
                if not fits(earlier):
                    break
                minimum = earlier
        else:
            if fits(full):
                return full, failures
            low, high = 0, start
            while low + 1 < high:
                middle = (low + high) // 2
                earlier = self.suffix(middle)
                if fits(earlier):
                    minimum, high = earlier, middle
                else:
                    low = middle
        return minimum, failures

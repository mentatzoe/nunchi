"""Answer contracts and local, event-only recognition candidates."""

from math import prod
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .common import Id, Params

Unit = Annotated[float, Field(ge=0, le=1)]


class Answer(Params):
    evidence: Id
    evidence_ids: list[Id]


class Classification(Answer):
    category: Id
    score: Unit | None
    confidence: Unit | None


class Recognition(Classification):
    category: Literal["conversational", "non_conversational", "indeterminate"]
    gaps: list[Id]


class Alternative(Params):
    audience: Literal["participants", "room"]
    participant_ids: list[Id]

    @model_validator(mode="after")
    def check_participants(self):
        if (self.audience == "participants") != bool(self.participant_ids):
            raise ValueError("Audience and participant IDs disagree")
        if len(self.participant_ids) != len(set(self.participant_ids)):
            raise ValueError("Duplicate participant")
        return self


class Addressees(Alternative, Answer):
    audience: Literal["participants", "room", "unknown"]
    alternatives: list[Alternative]

    @model_validator(mode="after")
    def check_alternatives(self):
        if self.audience != "unknown" and self.alternatives:
            raise ValueError("Alternatives require an unknown audience")
        keys = {(item.audience, frozenset(item.participant_ids)) for item in self.alternatives}
        if len(keys) != len(self.alternatives) or len(keys) == 1:
            raise ValueError("Supply multiple distinct alternatives or none")
        return self


class Summary(Answer):
    text: Id


ANSWERS = {
    "recognition": Recognition,
    "classification": Classification,
    "addressees": Addressees,
    "summary": Summary,
}


def validate_answer(kind: str, value: dict, evidence: dict, categories: list[str] | None) -> dict:
    """Apply the same checks to generated JSON text and structured provider output."""
    answer = ANSWERS[kind].model_validate(value)
    records = (
        [evidence["event"]]
        if kind == "recognition"
        else [*evidence["excerpt"], *evidence["reply_evidence"]]
    )
    ids = {event["event_id"] for event in records}
    cited = set(answer.evidence_ids)
    if not answer.evidence.strip() or not cited or not cited <= ids:
        raise ValueError("Evidence must refer to supplied events")
    if len(cited) != len(answer.evidence_ids):
        raise ValueError("Duplicate evidence")
    if categories is not None and answer.category not in categories:
        raise ValueError("Unknown category")
    if isinstance(answer, Summary) and not answer.text.strip():
        raise ValueError("Empty summary")
    if isinstance(answer, Addressees):
        participants = {p["participant_id"] for p in evidence["participants"]}
        participants.update(
            e["author_id"] for e in evidence["reply_evidence"] if e.get("author_id")
        )
        for audience in [answer, *answer.alternatives]:
            if not set(audience.participant_ids) <= participants:
                raise ValueError("Unknown addressee")
    return answer.model_dump()


def _signals(event: dict):
    """Yield illustrative likelihood ratios in favour of conversation.

    These weights are hand-set for comparison on development cases. No dataset
    was used to fit them. The probabilistic candidate makes no confidence claim.
    """
    kind = event.get("type")
    trigger = (event.get("trigger") or {}).get("kind")
    source = event.get("source")
    relations = {link["relation"] for link in event.get("links", [])}
    if trigger == "lookup_requested":
        yield 32, "A requested lookup prompted the event."
    if trigger == "pipeline_completed":
        yield 1 / 32, "Pipeline completion prompted the event."
    if source in {"preview", "availability"}:
        yield 1 / 32, f"The text appeared in a {source} field."
    if kind in {"join", "departure", "notice", "status", "deletion"}:
        yield 1 / 32, f"The event type is {kind}."
    if kind == "reaction" and "reacts_to" in relations:
        yield 32, "A reaction targets a recorded event reference."
    if kind in {"message", "edit"} and (event.get("content") or "").strip():
        if source == "body" or event.get("mentions"):
            yield 4, "The message has body text or explicit mentions."
        elif "replies_to" not in relations:
            yield 2, "The event supplies message text."


def local_recognition(event: dict, method: str) -> dict:
    signals = list(_signals(event))
    strong = {ratio > 1 for ratio, _ in signals if ratio >= 32 or ratio <= 1 / 32}
    gaps = []
    score = confidence = None
    category = "indeterminate"
    if len(strong) > 1:
        gaps.append("The event has contradictory source, type or trigger signals.")
    elif not signals:
        gaps.append("The event lacks a decisive communication signal.")
    elif method == "probabilistic":
        odds = prod(ratio for ratio, _ in signals)
        if odds >= 2 or odds <= 0.5:
            category = "conversational" if odds > 1 else "non_conversational"
            score = max(1.0, odds) / (1 + odds)
        else:
            gaps.append("The weighted signals are inconclusive.")
    elif strong:
        category = "conversational" if True in strong else "non_conversational"
        # Deterministic test policy for explicitly typed events, not empirical accuracy.
        confidence = 1.0
    else:
        category = "conversational"
        gaps.append("Message text alone does not establish the trigger.")
    return Recognition(
        category=category,
        score=score,
        confidence=confidence,
        evidence=" ".join(reason for _, reason in signals) or "Insufficient event evidence.",
        evidence_ids=[event["event_id"]],
        gaps=gaps,
    ).model_dump()

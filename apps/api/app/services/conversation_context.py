"""Resolve short follow-up references using the previous successful chat turn."""

import re

from pydantic import BaseModel, Field

from app.services.question_understanding import search_terms


class ConversationTurn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    answer: str = Field(max_length=4000)


_ORDINALS = {"first": 0, "second": 1, "third": 2, "fourth": 3, "fifth": 4,
             "last": -1}
_REFERENCE = re.compile(
    r"\b(?:the\s+)?(first|second|third|fourth|fifth|last)\s+"
    r"(?:one|courses?|programs?|options?|items?|products?|services?|departments?|faculties|"
    r"applications?|results?|articles?|entries|videos?|lessons?|modules?)\b"
    r"(?:\s+(?:on|in|from)\s+(?:the\s+)?(?:list|results?)(?:\s+(?:above|below))?)?",
    re.I,
)
_ITEM = re.compile(r"^\s*(?:[•*\-]|\d+[.)])\s+(.+?)\s*$", re.M)
_PRONOUN = re.compile(r"\b(?:this|that)\s+(?:course|program|product|service|item|option|one)\b|\b(?:its|it)\b", re.I)
_CONTINUATION = re.compile(r"^\s*(?:and\b|what about\b|how about\b|also\b)", re.I)


def resolve_follow_up(
    message: str, previous: ConversationTurn | None, history: list[ConversationTurn] | None = None
) -> tuple[str, bool]:
    """Return a standalone query and whether clarification is needed."""
    turns = ([previous] if previous else []) + list(reversed(history or []))
    reference = _REFERENCE.search(message)
    if reference:
        items = next((_ITEM.findall(turn.answer) for turn in turns if _ITEM.search(turn.answer)), [])
        index = _ORDINALS[reference.group(1).casefold()]
        if not items or index >= len(items):
            return message, True
        item = items[index].strip().rstrip(".")
        if not item or len(item) > 160:
            return message, True
        return message[:reference.start()] + item + message[reference.end():], False
    pronoun = _PRONOUN.search(message)
    if pronoun:
        if not turns:
            return message, True
        last = turns[0]
        items = list(dict.fromkeys(item.strip().rstrip(".") for item in _ITEM.findall(last.answer)))
        if len(items) > 1:
            return message, True
        if items:
            subject = items[0]
        else:
            topic = last.question.split(" (Previous topic: ", 1)[0]
            ignored = {"price", "prices", "cost", "costs", "fee", "fees", "tuition", "much", "pay",
                       "course", "courses", "program", "programs", "product", "products", "service",
                       "services", "list", "offered", "available", "long", "duration"}
            terms = [term for term in search_terms(topic) if term not in ignored]
            if not terms or len(terms) > 5:
                return message, True
            subject = " ".join(terms)
        if len(subject) > 160:
            return message, True
        return message[:pronoun.start()] + subject + message[pronoun.end():], False
    if turns and _CONTINUATION.search(message):
        # Carry the original topic forward without growing the history each turn.
        for turn in turns:
            topic = turn.question.split(" (Previous topic: ", 1)[-1].rstrip(")")
            if topic and not _PRONOUN.search(topic):
                return f"{message} (Previous topic: {topic[:600]})", False
        return message, True
    return message, False

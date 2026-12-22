"""Resolve short follow-up references using the previous successful chat turn."""

import re

from pydantic import BaseModel, Field


class ConversationTurn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    answer: str = Field(max_length=4000)


_ORDINALS = {"first": 0, "second": 1, "third": 2, "fourth": 3, "fifth": 4,
             "last": -1}
_REFERENCE = re.compile(r"\b(?:the\s+)?(first|second|third|fourth|fifth|last)\s+(?:one|course|program|option|item)\b", re.I)
_ITEM = re.compile(r"^\s*(?:[•*\-]|\d+[.)])\s+(.+?)\s*$", re.M)
_PRONOUN = re.compile(r"\b(?:its|it|that one|this one)\b", re.I)


def resolve_follow_up(message: str, previous: ConversationTurn | None) -> tuple[str, bool]:
    """Return a standalone query and whether clarification is needed."""
    reference = _REFERENCE.search(message)
    if reference:
        items = _ITEM.findall(previous.answer) if previous else []
        index = _ORDINALS[reference.group(1).casefold()]
        if not items or index >= len(items):
            return message, True
        item = items[index].strip().rstrip(".")
        if not item or len(item) > 160:
            return message, True
        return message[:reference.start()] + item + message[reference.end():], False
    if previous and _PRONOUN.search(message):
        # Carry the original topic forward without growing the history each turn.
        topic = previous.question.split(" (Previous topic: ", 1)[-1].rstrip(")")
        if topic and not _PRONOUN.search(topic):
            return f"{message} (Previous topic: {topic[:600]})", False
    return message, False

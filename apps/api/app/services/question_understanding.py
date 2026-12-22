"""Normalize common visitor phrasing for local search and answer extraction."""

import re

_REPLACEMENTS = (
    (r"\b(?:i'd like|i would like|i'm looking|i am looking)\b", "I want"),
    (r"\b(?:what(?:'s| is) the (?:cost|price) of|what do you (?:charge|pay) for)\b", "price"),
    (r"\bwhat will (.{1,35}?) (?:cost|set me back)\b", r"\1 price"),
    (r"\bhow much (?:does|would|will|do)\b", "price"),
    (r"\bhow much (?:is|are)\b", "price"),
    (r"\b(?:what(?:'s| is) the (?:fee|tuition) for|how much money (?:is|for))\b", "price"),
    (r"\bhow long (?:does|will|is|are)\b", "duration"),
    (r"\bhow (?:many|long) (?:weeks|months|years)\b", "duration"),
    (r"\b(?:where (?:are you|are (?:you|they) (?:located|based)|is (?:the|your) (?:school|hub|office))|your whereabouts)\b", "location"),
    (r"\b(?:where can I find you|where are you based|where are you located)\b", "location"),
    (r"\b(?:get in touch|reach you|contact you|talk to someone)\b", "contact"),
    (r"\b(?:when are you open|what time (?:do you|does the (?:hub|school)) (?:open|close)|opening times|business hours)\b", "opening hours"),
    (r"\b(?:sign up|register for|enrol for|enroll for|join a)\b", "enroll"),
    (r"\b(?:build(?:ing)?|mak(?:e|ing)|creat(?:e|ing)) (?:an? )?(?:websites?|web sites?)\b", "web development"),
    (r"\b(?:coding in python|python coding)\b", "python programming"),
    (r"\b(?:designing graphics|graphics design)\b", "graphic design"),
)

_STOP_WORDS = {
    "a", "about", "are", "at", "can", "could", "do", "does", "for", "from", "give",
    "how", "i", "in", "into", "is", "it", "me", "of", "on", "please", "tell", "that",
    "the", "their", "them", "there", "this", "to", "what", "when", "where", "which",
    "who", "why", "with", "would", "you", "your", "want", "learn", "learning",
    "study", "studying", "interested", "interest", "take", "taking", "join", "joining",
    "start", "starting", "begin", "beginning", "will", "should", "explain", "teach", "like",
    "information", "details", "know", "more", "about",
}


def normalize_question(question: str) -> str:
    """Expand familiar paraphrases while preserving the rest of the question."""
    normalized = question.replace("’", "'")
    for pattern, replacement in _REPLACEMENTS:
        normalized = re.sub(pattern, replacement, normalized, flags=re.IGNORECASE)
    return normalized


def search_terms(question: str) -> list[str]:
    normalized = normalize_question(question).casefold().replace("c++", "cpp")
    return list(dict.fromkeys(
        token for token in re.findall(r"[a-z0-9]+", normalized) if token not in _STOP_WORDS
    ))


def retrieval_terms(question: str) -> list[str]:
    terms = search_terms(question)
    equivalents = (
        {"location", "located", "address", "based", "find", "directions"},
        {"contact", "phone", "telephone", "email"},
        {"hours", "opening", "open", "close", "closing"},
        {"price", "cost", "costs", "fee", "fees", "tuition", "charge"},
        {"duration", "long", "weeks", "months"},
        {"enroll", "enrol", "registration", "register", "admission"},
        {"vc", "vice", "chancellor"},
        {"founder", "founded", "established", "founding"},
        {"remote", "online", "virtual", "distance"},
        {"campus", "campuses", "site"},
        {"deadline", "closing", "closes", "due"},
        {"refund", "refunds", "reimbursement"},
        {"requirements", "requirement", "eligibility", "qualifications"},
    )
    expanded = list(terms)
    for group in equivalents:
        if group.intersection(terms):
            expanded.extend(sorted(group))
    return list(dict.fromkeys(expanded))

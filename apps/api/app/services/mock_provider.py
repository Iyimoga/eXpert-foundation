"""Deterministic local provider for tests and offline development."""

import re

from app.services.contracts import GenerationRequest, GenerationResult

QUESTION_FILLER = {
    "a", "about", "are", "can", "could", "do", "does", "for", "from", "give",
    "how", "i", "is", "it", "me", "of", "on", "please", "tell", "that", "the",
    "their", "them", "there", "this", "to", "what", "when", "where", "which", "who",
    "why", "with", "would", "you", "your", "course", "courses", "class", "classes",
    "training", "program", "programs", "much", "many", "cost", "costs", "price", "prices",
    "fee", "fees", "charge", "charges",
}
PRICE_QUESTION = re.compile(r"\b(?:price|prices|cost|costs|fee|fees|charge|charges|tuition)\b|how\s+much", re.I)
PRICE_VALUE = re.compile(r"(?P<currency>₦|NGN|N)\s*(?P<amount>\d[\d,]*(?:\.\d{1,2})?)", re.I)
COURSE_LIST_QUESTION = re.compile(
    r"\b(?:courses?\s+offered|what\s+courses?|which\s+courses?|list\s+(?:of\s+)?courses?|"
    r"available\s+courses?|course\s+offerings?)\b",
    re.I,
)
COURSE_HEADER = re.compile(
    r"\b(?:\d+\s+(?i:weeks?|months?|years?)|"
    r"(?i:one|two|three|four|five|six|seven|eight|nine|ten|twelve)\s+(?i:weeks?|months?|years?))"
    r"\s+(?P<name>[A-Z][A-Za-z0-9&+/#-]*(?:\s+[A-Z][A-Za-z0-9&+/#-]*)?)"
)


def _question_terms(question: str) -> list[str]:
    return [
        term
        for term in re.findall(r"[a-z0-9]+", question.lower())
        if term not in QUESTION_FILLER
    ]


def _answer_price_question(request: GenerationRequest, terms: list[str]) -> tuple[str, str] | None:
    if not terms:
        return None
    topic_pattern = re.compile(r"\b" + r"[\W_]+".join(map(re.escape, terms)) + r"\b", re.I)
    for evidence in request.evidence:
        topic = topic_pattern.search(evidence.content)
        if not topic:
            continue
        price = PRICE_VALUE.search(evidence.content, topic.end())
        if not price:
            continue
        currency = "₦" if price.group("currency").upper() in {"N", "NGN"} else price.group("currency")
        amount = price.group("amount").replace(",", "")
        if "." in amount:
            whole, fraction = amount.split(".", 1)
            amount = f"{int(whole):,}.{fraction}"
        else:
            amount = f"{int(amount):,}"
        topic_label = " ".join(terms).title()
        return f"The {topic_label} course costs {currency}{amount} per course.", evidence.source_id
    return None


def _focused_excerpt(request: GenerationRequest, terms: list[str]) -> tuple[str, str] | None:
    if not terms:
        return None
    candidates: list[tuple[int, str, str]] = []
    for evidence in request.evidence:
        sentences = re.split(r"(?<=[.!?])\s+", evidence.content)
        for sentence in sentences:
            sentence_terms = set(re.findall(r"[a-z0-9]+", sentence.lower()))
            overlap = sum(term in sentence_terms for term in set(terms))
            if overlap:
                candidates.append((overlap, sentence.strip(), evidence.source_id))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    best_score, best_sentence, source_id = candidates[0]
    required_overlap = min(2, len(set(terms)))
    if best_score < required_overlap:
        return None
    return best_sentence[:600], source_id


def _course_list(request: GenerationRequest) -> tuple[str, tuple[str, ...]] | None:
    courses: dict[str, str] = {}
    source_ids: list[str] = []
    for evidence in request.evidence:
        found_course = False
        for match in COURSE_HEADER.finditer(evidence.content):
            name = " ".join(match.group("name").split())
            normalized = name.casefold()
            if normalized not in courses:
                courses[normalized] = name
            found_course = True
        if found_course:
            source_ids.append(evidence.source_id)
    if not courses:
        return None
    names = list(courses.values())
    answer = "The courses offered are:\n" + "\n".join(f"• {name}" for name in names)
    return answer, tuple(dict.fromkeys(source_ids))


class MockLLMProvider:
    provider_name = "mock"
    model_name = "deterministic-evidence-v1"

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        if not request.evidence:
            return GenerationResult(
                answer=(
                    "I could not verify that from the approved information available. "
                    "Please contact the organization directly."
                ),
                abstained=True,
                provider=self.provider_name,
                model=self.model_name,
            )

        if COURSE_LIST_QUESTION.search(request.question):
            catalog = _course_list(request)
            if catalog is not None:
                answer, source_ids = catalog
                return GenerationResult(
                    answer=answer,
                    cited_source_ids=source_ids,
                    provider=self.provider_name,
                    model=self.model_name,
                )

        terms = _question_terms(request.question)
        if PRICE_QUESTION.search(request.question):
            focused = _answer_price_question(request, terms)
        else:
            focused = _focused_excerpt(request, terms)
        if focused is None:
            return GenerationResult(
                answer=(
                    "I could not find a specific answer in the approved information. "
                    "Please contact the organization directly."
                ),
                abstained=True,
                provider=self.provider_name,
                model=self.model_name,
            )

        answer, source_id = focused
        return GenerationResult(
            answer=answer,
            cited_source_ids=(source_id,),
            provider=self.provider_name,
            model=self.model_name,
        )

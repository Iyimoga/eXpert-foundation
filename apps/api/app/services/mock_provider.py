"""Deterministic local provider for tests and offline development."""

import re
from dataclasses import dataclass, replace
from difflib import SequenceMatcher

from app.services.contracts import GenerationRequest, GenerationResult
from app.services.page_structure import (
    answer_named_list, answer_page_link, answer_record_price, answer_structured_list,
)
from app.services.question_understanding import normalize_question, retrieval_terms, search_terms

QUESTION_FILLER = {
    "want", "learn", "learning", "study", "studying", "interested", "in", "join", "take",
    "explain", "teach", "like", "information", "details", "know", "more",
    "a", "about", "are", "can", "could", "do", "does", "for", "from", "give",
    "how", "i", "is", "it", "me", "of", "on", "please", "tell", "that", "the",
    "their", "them", "there", "this", "to", "what", "when", "where", "which", "who",
    "why", "with", "would", "you", "your", "course", "courses", "class", "classes",
    "training", "program", "programs", "much", "many", "cost", "costs", "price", "prices",
    "fee", "fees", "charge", "charges",
}
PRICE_QUESTION = re.compile(r"\b(?:price|prices|cost|costs|fee|fees|charge|charges|tuition)\b|how\s+much", re.I)
PRICE_VALUE = re.compile(r"(?P<currency>₦|NGN|N)\s*(?P<amount>\d[\d,]*(?:\.\d{1,2})?)", re.I)
GENERAL_AMOUNT = re.compile(
    r"(?:[₦$£€₹]|\b(?:NGN|USD|GBP|EUR|GHS|KES|ZAR)\b)\s*\d[\d,]*(?:\.\d{1,2})?"
    r"|\b\d[\d,]*(?:\.\d{1,2})?\s*(?:NGN|USD|GBP|EUR|GHS|KES|ZAR)\b", re.I
)
_NUMBER_WORD = r"(?:\d{1,4}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)"
_COUNT_QUESTION = re.compile(r"\b(?:how many|number of|total number of|total count of)\b", re.I)
_COUNT_FILLER = {"have", "has", "there", "total", "number", "count", "many", "our", "their"}


def _word_forms(word: str) -> set[str]:
    if word == "faculty" or word == "faculties":
        return {"faculty", "faculties"}
    if word.endswith("ies") and len(word) > 4:
        return {word, word[:-3] + "y"}
    if word.endswith("s") and len(word) > 3:
        return {word, word[:-1]}
    return {word, word + "s"}


def _count_excerpt(request: GenerationRequest) -> tuple[str, tuple[str, ...]] | None:
    """Return a count only when the source explicitly associates it with the subject."""
    subjects = [word for word in search_terms(request.question) if word not in _COUNT_FILLER]
    if not subjects:
        return None
    forms = set().union(*(_word_forms(word) for word in subjects))
    subject_pattern = "|".join(re.escape(word) for word in forms)
    pattern = re.compile(
        rf"\b{_NUMBER_WORD}\s+(?:[a-z]+\s+){{0,2}}(?:{subject_pattern})\b"
        rf"|\b(?:{subject_pattern})\s+(?:in total\s+)?(?:are|is|number|total|totals)"
        rf"\s*(?:of\s+|\s+)?{_NUMBER_WORD}\b", re.I
    )
    for evidence in request.evidence:
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", evidence.content):
            if pattern.search(sentence):
                return sentence.strip()[:600], (evidence.reference_id,)
    return None
COURSE_LIST_QUESTION = re.compile(
    r"\b(?:courses?\s+offered|what\s+(?:(?:technology|tech|training)\s+)?(?:courses?|training\s+programs?)|"
    r"which\s+.{0,35}\bcourses?\b|list\b.{0,35}\bcourses?\b|"
    r"show\b.{0,35}\bcourses?\b|full\s+course\s+catalog|course\s+catalog|"
    r"available\s+courses?|course\s+offerings?|which\s+classes?\s+.{0,25}available)\b",
    re.I,
)
COURSE_HEADER = re.compile(
    r"\b(?P<duration>\d+\s+(?i:weeks?|months?|years?)|"
    r"(?i:one|two|three|four|five|six|seven|eight|nine|ten|twelve)\s+(?i:weeks?|months?|years?))"
    r"\s+(?P<name>[A-Z][A-Za-z0-9&+/#-]*(?:\s+[A-Z][A-Za-z0-9&+/#-]*)?)"
)
COURSE_LIST_WITH_NAMED_ITEMS = re.compile(r"\b(?:do you (?:teach|offer|have)|courses?\s+(?:like|such as))\b.*\b(?:and|or)\b", re.I)
COURSE_PRICE_LIST = re.compile(r"\b(?:all|each|every)\b.{0,50}\bcourses?\b|\bcourses?\b.{0,50}\b(?:all|each|every)\b", re.I)
PRICE_CHANGE_REQUEST = re.compile(r"\b(?:discount|scholarship|changed|change|recently|promotion|special offer|refund)\b", re.I)
INSTALLMENT_REQUEST = re.compile(r"\b(?:install?ments?|instalments?)\b", re.I)
_DETAIL_QUALIFIERS = (
    (r"\b(?:discounts?|promotions?|special offers?)\b", r"\b(?:discounts?|promotions?|special offers?)\b"),
    (r"\b(?:scholarships?|bursar(?:y|ies))\b", r"\b(?:scholarships?|bursar(?:y|ies))\b"),
    (r"\b(?:guarantee[ds]?|guaranteed)\b", r"\bguarantee[ds]?\b"),
    (r"\b(?:exact date|next cohort|next intake|start date)\b", r"\b(?:date|starts? on|commences? on)\b"),
    (r"\b(?:refunds?|refund policy)\b", r"\brefunds?\b"),
    (r"\b(?:accredit(?:ed|ation)|certification|certificates?)\b", r"\b(?:accredit(?:ed|ation)|certification|certificates?)\b"),
    (r"\b(?:class|opening|current class) hours\b", r"\b(?:class hours|class schedule|timetable)\b"),
    (r"\b(?:how many students|enrollment count)\b", r"\b(?:students enrolled|enrollment count)\b"),
    (r"\b(?:admission deadline|application deadline)\b", r"\b(?:admission|application) deadline\b"),
    (r"\b(?:my payment|my application|my status)\b", r"\b(?:payment status|application status)\b"),
)

COURSE_ALIASES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("JavaScript Development", ("javascript development", "javascript", "js development")),
    ("C++ Programming", ("c++ programming", "c plus plus", "c++", "cpp")),
    ("Artificial Intelligence", ("artificial intelligence", "ai")),
    ("Machine Learning", ("machine learning", "ml")),
    ("Python Programming", ("python programming", "python")),
    ("Web Development", ("website development", "web development", "web dev", "website dev")),
    ("Data Science", ("data science",)),
    ("Graphic Design", ("graphic design", "design")),
    ("Java Programming", ("java programming", "java")),
)


@dataclass(frozen=True)
class CourseSection:
    name: str
    duration: str | None
    content: str
    source_id: str


def _question_terms(question: str) -> list[str]:
    return [
        term
        for term in re.findall(r"[a-z0-9]+", question.lower())
        if term not in QUESTION_FILLER
    ]


def _course_sections(request: GenerationRequest) -> list[CourseSection]:
    """Split retrieved course catalog text into duration/title/description/price sections."""
    sections: dict[str, CourseSection] = {}
    for evidence in request.evidence:
        # Catalog cards often put the title before the duration.
        for block in re.split(r"(?m)^## ", evidence.content)[1:]:
            title, _, body = block.partition("\n")
            duration = re.search(
                r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|twelve)\s+"
                r"(?:weeks?|months?|years?)\b", body, re.I,
            )
            if (not title.strip() or not duration or len(title) > 100
                or len(title.split()) > 6 or re.search(r"[—.!?]|\b(?:courses|skills|catalog|offered|training)\b", title, re.I)
                or not re.search(r"\b(?:duration|lasts|weeks?|months?|years?)\b", body.split("\n")[0], re.I)):
                continue
            name = title.strip()
            sections.setdefault(name.casefold(), CourseSection(
                name=name, duration=duration.group(), content=block.strip(),
                source_id=evidence.reference_id,
            ))
        header_matches = list(COURSE_HEADER.finditer(evidence.content))
        candidates = [
            (match.start(), " ".join(match.group("name").split()), " ".join(match.group("duration").split()))
            for match in header_matches
        ]
        candidates.sort(key=lambda item: item[0])

        for index, (start, name, duration) in enumerate(candidates):
            end = candidates[index + 1][0] if index + 1 < len(candidates) else len(evidence.content)
            section = CourseSection(
                name=name,
                duration=duration,
                content=evidence.content[start:end].strip(),
                source_id=evidence.reference_id,
            )
            key = name.casefold()
            previous = sections.get(key)
            score = (bool(section.duration), bool(PRICE_VALUE.search(section.content)), len(section.content))
            previous_score = (
                (bool(previous.duration), bool(PRICE_VALUE.search(previous.content)), len(previous.content))
                if previous
                else (False, False, 0)
            )
            if previous is None or score > previous_score:
                sections[key] = section
    return list(sections.values())


def _course_mentions(question: str, sections: list[CourseSection]) -> list[CourseSection]:
    found: dict[str, CourseSection] = {}
    for canonical, aliases in COURSE_ALIASES:
        section = next((item for item in sections if item.name.casefold() == canonical.casefold()), None)
        if section is None:
            continue
        for alias in aliases:
            if re.search(r"(?<![\w])" + re.escape(alias) + r"(?![\w])", question, re.I):
                found[canonical.casefold()] = section
                break
    for section in sections:
        if re.search(r"(?<!\w)" + re.escape(section.name) + r"(?!\w)", question, re.I):
            found[section.name.casefold()] = section
    return [item for item in sections if item.name.casefold() in found]


def _format_price(match: re.Match[str]) -> str:
    currency = "₦" if match.group("currency").upper() in {"N", "NGN"} else match.group("currency")
    amount = match.group("amount").replace(",", "")
    if "." in amount:
        whole, fraction = amount.split(".", 1)
        amount = f"{int(whole):,}.{fraction}"
    else:
        amount = f"{int(amount):,}"
    return f"{currency}{amount}"


def _section_price(section: CourseSection) -> str | None:
    match = PRICE_VALUE.search(section.content)
    return _format_price(match) if match else None


def _price_from_question(question: str) -> int | None:
    value = PRICE_VALUE.search(question)
    if value:
        return int(value.group("amount").replace(",", "").split(".", 1)[0])
    shorthand = re.search(r"\b(\d+(?:\.\d+)?)\s*k\b", question, re.I)
    if shorthand:
        return int(float(shorthand.group(1)) * 1000)
    return None


def _answer_price_question(request: GenerationRequest, question: str) -> tuple[str, tuple[str, ...]] | None:
    if PRICE_CHANGE_REQUEST.search(question):
        return None
    sections = _course_sections(request)
    if not sections:
        return None

    if INSTALLMENT_REQUEST.search(question):
        for evidence in request.evidence:
            match = re.search(r"[^.·\n]*\binstal?ments?\b[^.·\n]*", evidence.content, re.I)
            if match:
                return match.group(0).strip(), (evidence.reference_id,)

    prices = [(section, _section_price(section)) for section in sections]
    available_prices = [(section, price) for section, price in prices if price]
    requested_amount = _price_from_question(question)
    if (
        requested_amount is not None
        and not _course_mentions(question, sections)
        and not re.search(r"\b(?:all|each|every)\b", question, re.I)
    ):
        matching = [(section, price) for section, price in available_prices if int(re.sub(r"\D", "", price)) == requested_amount]
        if matching:
            answer = "Courses at this price: " + "; ".join(
                f"{section.name} ({price} per course)" for section, price in matching
            ) + "."
            return answer, tuple(dict.fromkeys(section.source_id for section, _ in matching))

    requested = _course_mentions(question, sections)
    if re.search(r"\ball\b", question, re.I) and requested_amount is not None:
        priced = [(section, price) for section, price in available_prices]
        exceptions = [
            (section, price)
            for section, price in priced
            if int(re.sub(r"\D", "", price)) != requested_amount
        ]
        if not exceptions:
            expected = next((price for _, price in priced), f"₦{requested_amount:,}")
            return f"Yes. Each listed course costs {expected} per course.", tuple(
                dict.fromkeys(section.source_id for section, _ in priced)
            )
        expected_text = f"₦{requested_amount:,}"
        exception_text = "; ".join(f"{section.name} costs {price}" for section, price in exceptions)
        return f"No. The exceptions are {exception_text}; the other listed courses cost {expected_text} per course.", tuple(
            dict.fromkeys(section.source_id for section, _ in priced)
        )

    if COURSE_PRICE_LIST.search(question) or re.search(r"\b(?:list|show|give me)\b.{0,45}\b(?:fees?|prices?)\b", question, re.I):
        answer = "Course fees listed on the approved page:\n" + "\n".join(
            f"• {section.name}: {price} per course"
            for section, price in available_prices
        )
        if answer.endswith("page:\n"):
            return None
        return answer, tuple(dict.fromkeys(section.source_id for section, _ in available_prices))

    if len(requested) >= 2 and re.search(r"\b(?:compare|more|less|cheaper|difference|and|versus|vs\.?|than)\b", question, re.I):
        selected = [(section, _section_price(section)) for section in requested]
        selected = [(section, price) for section, price in selected if price]
        if len(selected) < 2:
            return None
        comparison = "; ".join(f"{section.name} costs {price}" for section, price in selected)
        if re.search(r"\b(?:does|is)\b.*\bmore than\b", question, re.I):
            first_value = int(re.sub(r"\D", "", selected[0][1]))
            second_value = int(re.sub(r"\D", "", selected[1][1]))
            relation = "Yes" if first_value > second_value else "No"
            comparison = f"{relation}. " + comparison
        return comparison + " per course.", tuple(dict.fromkeys(section.source_id for section, _ in selected))

    if re.search(r"\ball\b", question, re.I) and requested:
        selected = [(section, _section_price(section)) for section in sections]
        selected = [(section, price) for section, price in selected if price]
        amounts = {price for _, price in selected}
        if len(amounts) == 1:
            return f"Yes. Each listed course costs {next(iter(amounts))} per course.", tuple(dict.fromkeys(section.source_id for section, _ in selected))
        return "No. Course fees vary: " + "; ".join(
            f"{section.name}: {price}" for section, price in selected
        ) + ".", tuple(dict.fromkeys(section.source_id for section, _ in selected))

    if len(requested) == 1:
        section = requested[0]
        price = _section_price(section)
        if price is None:
            return None
        if requested_amount is not None:
            actual_amount = int(re.sub(r"\D", "", price))
            if re.search(r"\b(?:is|does|do)\b", question, re.I):
                relation = "Yes" if actual_amount == requested_amount else "No"
                return f"{relation}. The {section.name} course costs {price} per course.", (section.source_id,)
        return f"The {section.name} course costs {price} per course.", (section.source_id,)
    return None


def _focused_excerpt(request: GenerationRequest, terms: list[str]) -> tuple[str, str] | None:
    if not terms:
        return None
    expanded = set(retrieval_terms(request.question))
    subjects = set(search_terms(request.question)) - _COUNT_FILLER
    if subjects - {"name", "current", "present", "details"}:
        subjects -= {"name", "current", "present", "details"}
    general_terms = {
        "course", "courses", "offered", "offer", "offers", "program", "programs",
        "information", "details", "list", "available", "about", "faculty", "department",
    }
    specific = subjects - general_terms
    required = min(2, len(subjects))
    if not required:
        return None
    candidates: list[tuple[int, str, str]] = []
    for evidence in request.evidence:
        sentences = re.split(r"(?<=[.!?])\s+|\n+", evidence.content)
        for sentence in sentences:
            if sentence.strip().startswith(("Link:", "Link listed on ", "## Page links")):
                continue
            sentence_terms = set(re.findall(r"[a-z0-9]+", sentence.lower()))
            overlap = len(sentence_terms & expanded) + sum(term in sentence_terms for term in set(terms))
            def matches_subject(word: str) -> bool:
                return bool(set(retrieval_terms(word)) & sentence_terms) or (
                    len(word) >= 5 and any(
                        len(candidate) >= 5 and SequenceMatcher(None, word, candidate).ratio() >= 0.8
                        for candidate in sentence_terms
                    )
                )
            subject_hits = sum(
                matches_subject(word) for word in subjects
            )
            specific_hit = not specific or any(matches_subject(word) for word in specific)
            if overlap and subject_hits >= required and specific_hit:
                cleaned = re.sub(r"^#+\s*", "", sentence.strip())
                if cleaned:
                    candidates.append((overlap, cleaned, evidence.reference_id))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    best_score, best_sentence, source_id = candidates[0]
    required_overlap = 1
    if best_score < required_overlap:
        return None
    return best_sentence[:600], source_id


def _general_price_excerpt(request: GenerationRequest) -> tuple[str, tuple[str, ...]] | None:
    """Find a stated price for a named subject in any kind of source."""
    subject = set(search_terms(request.question)) - {
        "price", "prices", "cost", "costs", "fee", "fees", "charge", "charges",
        "much", "pay", "payment", "course", "courses", "product", "products",
        "service", "services", "per", "each", "amount",
    }
    if not subject:
        return None
    matches: list[tuple[int, str, str]] = []
    for evidence in request.evidence:
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", evidence.content):
            words = set(re.findall(r"[a-z0-9]+", sentence.casefold()))
            overlap = len(subject & words)
            if overlap and GENERAL_AMOUNT.search(sentence):
                matches.append((overlap, sentence.strip(), evidence.reference_id))
    if not matches:
        return None
    matches.sort(key=lambda item: item[0], reverse=True)
    _, sentence, source_id = matches[0]
    return sentence[:600], (source_id,)


def _focused_course_excerpt(
    question: str, terms: list[str], sections: list[CourseSection]
) -> tuple[str, str] | None:
    requested = _course_mentions(question, sections)
    if not requested:
        return None
    if len(requested) == 1 and re.search(r"\b(?:build|building|cover|covers|covered|taught|teach)\b", question, re.I):
        section = requested[0]
        if re.search(r"\b(?:build|building)\b", question, re.I):
            for sentence in re.split(r"(?<=[.!?])\s+", section.content):
                if re.search(r"\b(?:build|building|developing|create|creating)\b", sentence, re.I):
                    return sentence.strip()[:600], section.source_id
        if re.search(r"\b(?:what|which)\b", question, re.I) and re.search(
            r"\b(?:cover|covers|covered|taught|teach)\b", question, re.I
        ):
            description = COURSE_HEADER.sub("", section.content, count=1).strip()
            description = PRICE_VALUE.split(description, maxsplit=1)[0].strip(" /·.")
            if description and not re.fullmatch(r"(?:fee|price|course)", description, re.I):
                return description[:600], section.source_id
    if re.search(r"\bbeginner\b", question, re.I):
        for section in requested:
            sentence = next(
                (part.strip() for part in re.split(r"(?<=[.!?])\s+", section.content)
                 if re.search(r"from zero|beginner|no experience", part, re.I)),
                None,
            )
            if sentence:
                return sentence[:600], section.source_id

    filler = QUESTION_FILLER | {"web", "development", "website", "python", "programming", "java", "javascript", "data", "science", "machine", "learning", "artificial", "intelligence", "graphic", "design", "c", "cpp", "ai", "ml"}
    focused_terms = [term for term in terms if term not in filler]
    if not focused_terms:
        section = requested[0]
        details: list[str] = []
        if section.duration:
            details.append(f"a {section.duration.lower()} course")
        price = _section_price(section)
        if price:
            details.append(f"the fee is {price}")
        if details:
            answer = f"Great choice! We offer {section.name}: " + " and ".join(details) + "."
            answer += " Would you like to know what the course covers?"
        else:
            answer = f"Great choice! {section.name} is one of our courses. What would you like to know about it?"
        return answer, section.source_id

    candidates: list[tuple[int, str, str]] = []
    for section in requested:
        for sentence in re.split(r"(?<=[.!?])\s+", section.content):
            sentence_terms = set(re.findall(r"[a-z0-9]+", sentence.casefold()))
            overlap = sum(term in sentence_terms for term in set(focused_terms))
            if overlap:
                candidates.append((overlap, sentence.strip(), section.source_id))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    best_score, sentence, source_id = candidates[0]
    if focused_terms and best_score < min(2, len(set(focused_terms))):
        return None
    return sentence[:600], source_id


def _course_list(request: GenerationRequest) -> tuple[str, tuple[str, ...]] | None:
    sections = _course_sections(request)
    if len(sections) < 2:
        return None
    requested = _course_mentions(request.question, sections)
    if re.search(r"\bprogramming\b", request.question, re.I) and not requested:
        programming_names = {"python programming", "web development", "java programming", "javascript development", "c++ programming"}
        requested = [section for section in sections if section.name.casefold() in programming_names]
    if not requested:
        requested = sections
    answer = "Courses listed in the available information include:\n" + "\n".join(f"• {section.name}" for section in requested)
    source_ids = tuple(dict.fromkeys(section.source_id for section in requested))
    return answer, source_ids


def _specific_course_confirmation(question: str, sections: list[CourseSection]) -> tuple[str, str] | None:
    if not re.search(r"\b(?:do you (?:have|teach|offer)|is .+ one of your courses|can i (?:take|enroll in))\b", question, re.I):
        return None
    requested = _course_mentions(question, sections)
    if len(requested) != 1:
        return None
    section = requested[0]
    return f"Yes. {section.name} is one of the courses offered.", section.source_id


def _answer_course_duration(question: str, sections: list[CourseSection]) -> tuple[str, tuple[str, ...]] | None:
    requested = _course_mentions(question, sections)
    if re.search(r"\ball\b|\beach\b|\bevery\b", question, re.I):
        selected = [section for section in sections if section.duration]
        if selected:
            answer = "Course durations listed on the approved page:\n" + "\n".join(
                f"• {section.name}: {section.duration}" for section in selected
            )
            return answer, tuple(dict.fromkeys(section.source_id for section in selected))
    if len(requested) == 1 and requested[0].duration:
        section = requested[0]
        return f"The {section.name} course lasts {section.duration.lower()}.", (section.source_id,)
    return None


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

        question = normalize_question(request.question)
        if _COUNT_QUESTION.search(question):
            count = _count_excerpt(request)
            if count is None:
                return GenerationResult(
                    answer="I could not verify the count from the approved information available.",
                    abstained=True, provider=self.provider_name, model=self.model_name,
                )
            answer, source_ids = count
            return GenerationResult(
                answer=answer, cited_source_ids=source_ids,
                provider=self.provider_name, model=self.model_name,
            )
        structured_answer = answer_page_link(request) or answer_structured_list(request) or answer_named_list(request)
        if structured_answer is not None:
            answer, source_ids = structured_answer
            return GenerationResult(
                answer=answer, cited_source_ids=source_ids,
                provider=self.provider_name, model=self.model_name,
            )
        # A course name alone cannot establish a separate claim about its terms.
        for requested_detail, evidence_detail in _DETAIL_QUALIFIERS:
            if re.search(requested_detail, question, re.I) and not any(
                re.search(evidence_detail, item.content, re.I) for item in request.evidence
            ):
                return GenerationResult(
                    answer=(
                        "I could not verify that detail from the approved information. "
                        "Please contact the organization directly."
                    ),
                    abstained=True,
                    provider=self.provider_name,
                    model=self.model_name,
                )
        if not PRICE_CHANGE_REQUEST.search(question) and not re.search(
            r"\b(?:compare|cheaper|more than|less than|versus|vs)\b", question, re.I
        ):
            record_price = answer_record_price(request)
            if record_price:
                answer, source_ids = record_price
                return GenerationResult(
                    answer=answer, cited_source_ids=source_ids,
                    provider=self.provider_name, model=self.model_name,
                )
        terms = _question_terms(question)
        sections = _course_sections(request)
        if PRICE_QUESTION.search(question) or PRICE_VALUE.search(question) or INSTALLMENT_REQUEST.search(question):
            focused = _answer_price_question(request, question)
            if focused is None and not PRICE_CHANGE_REQUEST.search(question) and not INSTALLMENT_REQUEST.search(question):
                focused = _general_price_excerpt(request)
        elif re.search(r"\b(?:how long|duration|how many (?:weeks|months))\b", question, re.I):
            focused = _answer_course_duration(question, sections)
            if focused is None:
                focused = _focused_excerpt(request, terms)
        elif COURSE_LIST_QUESTION.search(question) or COURSE_LIST_WITH_NAMED_ITEMS.search(question):
            qualifier = re.search(
                r"\b(?:courses?|programs?)\b.*?\b(?:at|in|for|of)\s+(.+?)[?.!]*$",
                question, re.I,
            )
            catalog_request = request
            if qualifier:
                words = set(search_terms(qualifier.group(1)))
                source_words: dict[str, set[str]] = {}
                for item in request.evidence:
                    source_words.setdefault(item.source_id, set()).update(
                        search_terms(f"{item.title} {item.content}")
                    )
                matching = [item for item in request.evidence if words and words.issubset(source_words[item.source_id])]
                catalog_request = replace(request, evidence=matching)
            catalog = _course_list(catalog_request)
            if catalog is not None:
                answer, source_ids = catalog
                return GenerationResult(
                    answer=answer,
                    cited_source_ids=source_ids,
                    provider=self.provider_name,
                    model=self.model_name,
                )
            focused = None
        else:
            confirmation = _specific_course_confirmation(question, sections)
            if confirmation:
                answer, source_id = confirmation
                return GenerationResult(
                    answer=answer,
                    cited_source_ids=(source_id,),
                    provider=self.provider_name,
                    model=self.model_name,
                )
            focused = _focused_course_excerpt(question, terms, sections)
            if focused is None and not _course_mentions(question, sections):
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

        answer, source_ids = focused
        return GenerationResult(
            answer=answer,
            cited_source_ids=(source_ids,) if isinstance(source_ids, str) else source_ids,
            provider=self.provider_name,
            model=self.model_name,
        )

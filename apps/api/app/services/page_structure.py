"""Preserve readable page structure for answers across different kinds of sites."""

import re

from bs4 import BeautifulSoup

from app.services.contracts import GenerationRequest
from app.services.question_understanding import search_terms


def navigation_label(label: str) -> bool:
    """Identify interface navigation labels that carry no subject information."""
    return bool(re.fullmatch(
        r"\s*(?:skip to (?:main )?content|skip navigation|home|menu|search|back|next|previous|read more|click here)\s*",
        label, re.I,
    ))


def structured_page_text(soup: BeautifulSoup) -> str:
    """Keep headings and list items visible after HTML is converted to text."""
    for element in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "li", "p"]):
        if element.name == "p" and element.find_parent("li"):
            continue
        if element.name.startswith("h"):
            marker = "HEADING"
        elif element.name == "li":
            marker = "ITEM"
        else:
            marker = "PARAGRAPH"
        element.insert_before(f" EXPRSTART{marker} ")
        element.insert_after(" EXPREND ")
    text = soup.get_text(" ", strip=True)
    text = re.sub(r"\s*EXPRSTARTHEADING\s*", "\n## ", text)
    text = re.sub(r"\s*EXPRSTARTITEM\s*", "\n• ", text)
    text = re.sub(r"\s*EXPRSTARTPARAGRAPH\s*", "\n", text)
    text = re.sub(r"\s*EXPREND\s*", "\n", text)
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def _words(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.casefold())
    return {word[:-3] + "y" if word.endswith("ies") else
            word[:-1] if word.endswith("s") and len(word) > 3 else word for word in words}


def list_target(question: str) -> str | None:
    if re.search(r"\b(?:how much|price|prices|cost|costs|fees?|tuition|duration|how long)\b", question, re.I):
        return None
    target = re.search(r"\b(?:list|names?)\s+(?:of\s+)?(?:the\s+)?(\w+)", question, re.I)
    if not target:
        target = re.search(r"\b(\w+)\s+(?:offered|available|are offered|are available)\b", question, re.I)
    if not target:
        target = re.search(r"\b(?:what|which)\s+([\w-]+s)\b", question, re.I)
    if not target:
        target = re.fullmatch(r"\s*([a-z][a-z-]{2,}s)\s*", question, re.I)
    return target.group(1) if target else None


def list_page_score(target: str, title: str, contents: list[str]) -> tuple[int, int, int]:
    """Rank pages by evidence of the requested list, using all retrieved fragments."""
    wanted = _words(target)
    title_match = int(bool(wanted & _words(title)))
    headings = sum(
        bool(wanted & _words(line[3:]))
        for content in contents for line in content.splitlines() if line.startswith("## ")
    )
    names = sum(len(re.findall(r"\b(?:weeks?|months?|years?)\s+[A-Z][\w+#/-]*", content))
                for content in contents) if "course" in wanted else 0
    bullet_count = sum(
        line.startswith("• ") for content in contents for line in content.splitlines()
    ) if headings or title_match else 0
    return int(bool(names or bullet_count)), min(names + bullet_count, 20), title_match


def answer_structured_list(request: GenerationRequest) -> tuple[str, tuple[str, ...]] | None:
    """Extract a list under the heading requested by the visitor."""
    target = list_target(request.question)
    if not target:
        return None
    wanted = _words(target)
    groups: dict[tuple[str, str], list[str]] = {}
    for item in request.evidence:
        heading = item.title
        for line in item.content.splitlines():
            line = line.strip()
            if line.startswith("## "):
                heading = line[3:]
            elif line.startswith("• "):
                heading_words = set(re.findall(r"[a-z0-9]+", heading.casefold()))
                plural_heading = any(word.endswith("s") and _words(word) & wanted for word in heading_words)
                if plural_heading or heading.casefold().strip() == target.casefold():
                    entries = groups.setdefault((item.reference_id, heading.casefold()), [])
                    entry = line[2:].strip()
                    if entry and entry not in entries:
                        entries.append(entry)
    candidates = [(entries, source) for (source, _), entries in groups.items() if len(entries) >= 2]
    if not candidates:
        return None
    entries, source = max(candidates, key=lambda candidate: len(candidate[0]))
    return "The listed items are:\n" + "\n".join(f"• {entry}" for entry in entries), (source,)


def answer_named_list(request: GenerationRequest) -> tuple[str, tuple[str, ...]] | None:
    """Find repeated named entities in prose when the page has no bullet list."""
    target = list_target(request.question)
    if not target:
        return None
    singular = next(iter(_words(target)))
    if singular in {"faculty", "department", "college", "school", "division", "campus"}:
        pattern = re.compile(
            rf"\b(?i:{re.escape(singular)})\s+(?:of\s+)?"
            r"(?!(?:Faculty|Department|College|School|Division|Campus)\b)"
            r"[A-Z][\w/-]*(?:\s+(?:(?:and|of|&)\s+)?"
            r"(?!(?:Faculty|Department|College|School|Division|Campus|The|The Faculties)\b)[A-Z][\w/-]*)*"
            r"(?:\s+\([A-Z]{2,10}\))?"
        )
    else:
        return None
    names: dict[str, tuple[str, str]] = {}
    for item in request.evidence:
        for match in pattern.finditer(item.content):
            name = match.group().strip()
            key = re.sub(r"\s+\([A-Z]{2,10}\)$", "", name).casefold()
            key = re.sub(rf"^{singular}\s+of\s+", f"{singular} ", key)
            names.setdefault(key, (name, item.reference_id))
    if len(names) < 2:
        return None
    # Page headings sometimes abbreviate a name also given in full in the prose.
    names = {
        key: value for key, value in names.items()
        if not any(other.startswith(key + " ") for other in names if other != key)
    }
    return (
        "The following are listed in the available information:\n" +
        "\n".join(f"• {name}" for name, _ in names.values()),
        tuple(dict.fromkeys(source for _, source in names.values())),
    )


def answer_page_link(request: GenerationRequest) -> tuple[str, tuple[str, ...]] | None:
    """Return an explicitly indexed link when its label matches the requested destination."""
    if not re.search(r"\b(?:portal|link|website|url|page)\b", request.question, re.I):
        return None
    wanted = set(search_terms(request.question)) - {"link", "website", "url", "page", "access"}
    if not wanted:
        return None
    matches = []
    for item in request.evidence:
        for line in item.content.splitlines():
            match = re.fullmatch(r"Link: (.+?) — (https://\S+)", line.strip())
            if not match:
                match = re.fullmatch(r"Link listed on .*?: (.+?)\. Destination: (https://\S+)", line.strip())
            if match and not navigation_label(match.group(1)) and wanted.issubset(_words(match.group(1))):
                matches.append((len(_words(match.group(1))), match.group(1), match.group(2), item.reference_id))
    if not matches:
        return None
    _, label, url, source = min(matches)
    return f"{label}: {url}", (source,)


_PRICE_REQUEST = re.compile(r"\b(?:price|prices|cost|costs|fee|fees|tuition|charge|how much)\b", re.I)
_AMOUNT = re.compile(
    r"(?:[₦$£€₹]|\b(?:NGN|USD|GBP|EUR|GHS|KES|ZAR)\b)\s*\d[\d,]*(?:\.\d{1,2})?"
    r"|\b\d[\d,]*(?:\.\d{1,2})?\s*(?:NGN|USD|GBP|EUR|GHS|KES|ZAR)\b", re.I
)


def answer_record_price(request: GenerationRequest) -> tuple[str, tuple[str, ...]] | None:
    """Read a price from the matching named section of a structured page."""
    if not _PRICE_REQUEST.search(request.question):
        return None
    ignored = {"price", "prices", "cost", "costs", "fee", "fees", "tuition", "charge", "much", "pay"}
    query_words = _words(" ".join(search_terms(request.question))) - ignored
    matches = []
    for item in request.evidence:
        heading = ""
        for line in item.content.splitlines():
            line = line.strip()
            if line.startswith("## "):
                heading = line[3:].strip()
                continue
            words = _words(heading) - {"the", "of", "a"}
            if words and words.issubset(query_words) and _AMOUNT.search(line):
                matches.append((len(words), heading, line, item.reference_id))
    if not matches:
        return None
    _, heading, line, source = max(matches, key=lambda match: match[0])
    return f"{heading}: {line}", (source,)

"""Preserve readable page structure for answers across different kinds of sites."""

import re

from bs4 import BeautifulSoup

from app.services.contracts import GenerationRequest
from app.services.question_understanding import search_terms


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


def _list_target(question: str) -> str | None:
    target = re.search(r"\b(?:list|names?)\s+(?:of\s+)?(?:the\s+)?(\w+)", question, re.I)
    if not target:
        target = re.search(r"\b(\w+)\s+(?:offered|available|are offered|are available)\b", question, re.I)
    return target.group(1) if target else None


def answer_structured_list(request: GenerationRequest) -> tuple[str, tuple[str, ...]] | None:
    """Extract a list under the heading requested by the visitor."""
    target = _list_target(request.question)
    if not target:
        return None
    wanted = _words(target)
    candidates = []
    for item in request.evidence:
        heading = item.title
        entries: list[str] = []

        def collect() -> None:
            heading_words = set(re.findall(r"[a-z0-9]+", heading.casefold()))
            plural_heading = any(word.endswith("s") and _words(word) & wanted for word in heading_words)
            if len(entries) >= 2 and (plural_heading or heading.casefold().strip() == target.casefold()):
                candidates.append((len(wanted & _words(heading)), list(entries), item.reference_id))

        for line in item.content.splitlines():
            line = line.strip()
            if line.startswith("## "):
                collect()
                heading = line[3:]
                entries = []
            elif line.startswith("• "):
                entries.append(line[2:].strip())
            elif entries:
                collect()
                entries = []
        collect()
    if not candidates:
        return None
    _, entries, source = max(candidates, key=lambda candidate: (candidate[0], len(candidate[1])))
    return "The listed items are:\n" + "\n".join(f"• {entry}" for entry in entries), (source,)


def answer_named_list(request: GenerationRequest) -> tuple[str, tuple[str, ...]] | None:
    """Find repeated named entities in prose when the page has no bullet list."""
    target = _list_target(request.question)
    if not target:
        return None
    singular = next(iter(_words(target)))
    if singular in {"faculty", "department", "college", "school", "division", "campus"}:
        pattern = re.compile(
            rf"\b(?i:{re.escape(singular)})\s+(?:of\s+)?"
            r"[A-Z][\w/-]*(?:\s+(?:(?:and|of|&)\s+)?[A-Z][\w/-]*)*"
            r"(?:\s+\([A-Z]{2,10}\))?"
        )
    else:
        return None
    names: dict[str, tuple[str, str]] = {}
    for item in request.evidence:
        for match in pattern.finditer(item.content):
            name = match.group().strip()
            key = re.sub(r"\s+\([A-Z]{2,10}\)$", "", name).casefold()
            names.setdefault(key, (name, item.reference_id))
    if len(names) < 2:
        return None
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
            if match and wanted.issubset(_words(match.group(1))):
                matches.append((len(_words(match.group(1))), match.group(1), match.group(2), item.reference_id))
    if not matches:
        return None
    _, label, url, source = min(matches)
    return f"{label}: {url}", (source,)

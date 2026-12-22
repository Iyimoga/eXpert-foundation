"""Fetch and chunk administrator-approved public web pages with SSRF protections."""

import asyncio
import hashlib
import ipaddress
import re
import socket
from dataclasses import dataclass, field
from urllib.parse import quote, urljoin, urlsplit

import aiohttp
from aiohttp.abc import AbstractResolver
from bs4 import BeautifulSoup

from app.services.page_structure import navigation_label, structured_page_text

MAX_PAGE_BYTES = 2 * 1024 * 1024
MAX_TEXT_CHARS = 120_000
MAX_REDIRECTS = 4
CHUNK_SIZE = 1200
CHUNK_OVERLAP = 160


class UnsafeSourceURL(ValueError):
    """Raised when a URL could access a private or unsupported network target."""


@dataclass(frozen=True)
class FetchedPage:
    url: str
    title: str
    text: str
    content_hash: str
    links: tuple[tuple[str, str], ...] = field(default_factory=tuple)
    section_anchors: tuple[tuple[str, str], ...] = field(default_factory=tuple)


def heading_anchors(soup: BeautifulSoup, url: str) -> tuple[tuple[str, str], ...]:
    """Keep only fragment identifiers actually present on page headings."""
    anchors = []
    for heading in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
        child = heading.find("a", attrs={"name": True})
        identifier = heading.get("id") or (child.get("name") if child else None)
        label = heading.get_text(" ", strip=True)
        if identifier and label:
            anchors.append((label, url.split("#", 1)[0] + "#" + quote(str(identifier), safe="")))
    return tuple(anchors)


def attributed_chunks(page: FetchedPage) -> list[tuple[str, str]]:
    """Associate each chunk with its actual heading destination when available."""
    anchors = dict(page.section_anchors)
    sections = re.split(r"(?m)(?=^## )", page.text)
    result = []
    for section in sections:
        if not section.strip():
            continue
        heading = section.split("\n", 1)[0][3:].strip() if section.startswith("## ") else ""
        destination = anchors.get(heading)
        if not destination:
            destination = (page.url.split("#", 1)[0] + "#:~:text=" + quote(heading, safe="")) if heading else page.url
        result.extend((chunk, destination) for chunk in chunk_text(section))
    return result


def validate_source_url(url: str) -> str:
    parsed = urlsplit(url.strip())
    if parsed.scheme.lower() != "https":
        raise UnsafeSourceURL("Use a public HTTPS website address.")
    if parsed.query:
        raise UnsafeSourceURL("Website addresses with query parameters are not supported yet.")
    if not parsed.hostname or parsed.username or parsed.password:
        raise UnsafeSourceURL("Enter a valid public website address.")
    if parsed.port not in (None, 443):
        raise UnsafeSourceURL("Website addresses must use the standard HTTPS port.")
    host = parsed.hostname.rstrip(".").encode("idna").decode("ascii").lower()
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local", ".internal")):
        raise UnsafeSourceURL("Private and local network addresses are not allowed.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise UnsafeSourceURL("Enter a public website hostname, not an IP address.")
    return parsed._replace(netloc=host, fragment="").geturl()


class PublicOnlyResolver(AbstractResolver):
    """Resolve at connection time and return only globally routable addresses."""

    async def resolve(self, host: str, port: int = 0, family: int = socket.AF_INET) -> list[dict]:
        try:
            literal = ipaddress.ip_address(host)
        except ValueError:
            loop = asyncio.get_running_loop()
            entries = await loop.getaddrinfo(host, port, family=family, type=socket.SOCK_STREAM)
            addresses = {entry[4][0] for entry in entries}
        else:
            addresses = {str(literal)}

        if not addresses:
            raise OSError("Website host did not resolve")
        parsed_addresses = [ipaddress.ip_address(address) for address in addresses]
        if any(not address.is_global for address in parsed_addresses):
            raise UnsafeSourceURL("Website host resolves to a private or restricted address.")

        return [
            {
                "hostname": host,
                "host": str(address),
                "port": port,
                "family": socket.AF_INET6 if address.version == 6 else socket.AF_INET,
                "proto": 0,
                "flags": 0,
            }
            for address in parsed_addresses
        ]

    async def close(self) -> None:
        return None


async def _fetch_public_page(client: aiohttp.ClientSession, url: str) -> FetchedPage:
    current_url = validate_source_url(url)
    for redirect_count in range(MAX_REDIRECTS + 1):
        current_url = validate_source_url(current_url)
        async with client.get(current_url, allow_redirects=False) as response:
            if response.status in {301, 302, 303, 307, 308}:
                location = response.headers.get("Location")
                if not location or redirect_count == MAX_REDIRECTS:
                    raise ValueError("Website redirected too many times or gave an invalid redirect.")
                current_url = validate_source_url(urljoin(current_url, location))
                continue
            if response.status != 200:
                raise ValueError(f"Website returned HTTP {response.status}.")
            content_type = response.headers.get("Content-Type", "").split(";", 1)[0].lower()
            if content_type not in {"text/html", "application/xhtml+xml", "text/plain"}:
                raise ValueError("The address did not return a web page or plain text.")
            if response.content_length is not None and response.content_length > MAX_PAGE_BYTES:
                raise ValueError("The web page is larger than the 2 MB limit.")
            chunks: list[bytes] = []
            total_bytes = 0
            async for block in response.content.iter_chunked(32 * 1024):
                total_bytes += len(block)
                if total_bytes > MAX_PAGE_BYTES:
                    raise ValueError("The web page is larger than the 2 MB limit.")
                chunks.append(block)
            raw = b"".join(chunks)
            decoded = raw.decode(response.charset or "utf-8", errors="replace")
            links: list[tuple[str, str]] = []
            anchors = ()
            if content_type == "text/plain":
                title, text = current_url, decoded
            else:
                soup = BeautifulSoup(decoded, "html.parser")
                anchors = heading_anchors(soup, current_url)
                title = soup.title.get_text(" ", strip=True) if soup.title else current_url
                for anchor in soup.select("a[href]"):
                    href = anchor.get("href", "").strip()
                    if href:
                        links.append((urljoin(current_url, href), anchor.get_text(" ", strip=True)))
                for element in soup(["script", "style", "noscript", "nav", "footer", "header", "svg"]):
                    element.decompose()
                text = structured_page_text(soup)
                readable_links = list(dict.fromkeys(
                    (label, link) for link, label in links
                    if label and not navigation_label(label) and link.startswith("https://") and not link.endswith("#")
                ))[:100]
                if readable_links:
                    text += "\n## Page links\n" + "\n".join(
                        f"Link: {label} — {link}" for label, link in readable_links
                    )
            normalized_text = "\n".join(" ".join(line.split()) for line in text.splitlines() if line.strip())
            if len(normalized_text) < 40:
                raise ValueError("The page does not contain enough readable content to index.")
            if len(normalized_text) > MAX_TEXT_CHARS:
                raise ValueError("The readable page content is larger than the 120,000 character limit.")
            return FetchedPage(
                url=current_url,
                title=title[:500],
                text=normalized_text,
                content_hash=hashlib.sha256(normalized_text.encode("utf-8")).hexdigest(),
                links=tuple(links),
                section_anchors=anchors,
            )
    raise ValueError("Could not fetch the approved website.")


async def fetch_public_page(url: str) -> FetchedPage:
    """Fetch one administrator-approved HTTPS page."""
    timeout = aiohttp.ClientTimeout(total=20, connect=5, sock_read=10)
    connector = aiohttp.TCPConnector(resolver=PublicOnlyResolver(), use_dns_cache=False, limit=2)
    headers = {
        "User-Agent": "eXpertKnowledgeBot/0.1 (+https://example.invalid/crawler-info)",
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9",
        "Accept-Encoding": "gzip, deflate",
    }
    async with aiohttp.ClientSession(
        connector=connector, timeout=timeout, headers=headers, trust_env=False, auto_decompress=True
    ) as client:
        return await _fetch_public_page(client, url)


async def fetch_public_site(url: str, max_pages: int = 10) -> list[FetchedPage]:
    """Fetch the approved page and a bounded set of links on the same hostname."""
    root_url = validate_source_url(url)
    root_host = urlsplit(root_url).hostname
    timeout = aiohttp.ClientTimeout(total=20, connect=5, sock_read=10)
    connector = aiohttp.TCPConnector(resolver=PublicOnlyResolver(), use_dns_cache=False, limit=2)
    headers = {
        "User-Agent": "eXpertKnowledgeBot/0.1 (+https://example.invalid/crawler-info)",
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9",
        "Accept-Encoding": "gzip, deflate",
    }
    pages: list[FetchedPage] = []
    seen = {root_url}
    queue = [root_url]
    try:
        async with aiohttp.ClientSession(
            connector=connector, timeout=timeout, headers=headers, trust_env=False, auto_decompress=True
        ) as client, asyncio.timeout(60):
            while queue and len(pages) < max(1, max_pages):
                current = queue.pop(0)
                try:
                    page = await _fetch_public_page(client, current)
                except (UnsafeSourceURL, ValueError, aiohttp.ClientError, TimeoutError, OSError):
                    if not pages:
                        raise
                    continue
                if urlsplit(page.url).hostname != root_host:
                    if not pages:
                        raise UnsafeSourceURL("The approved website redirected to a different hostname.")
                    continue
                pages.append(page)
                candidates: list[tuple[int, str]] = []
                for link, label in page.links:
                    try:
                        normalized = validate_source_url(link)
                    except UnsafeSourceURL:
                        continue
                    parsed = urlsplit(normalized)
                    if parsed.hostname != root_host or normalized in seen:
                        continue
                    if parsed.path.lower().endswith((".pdf", ".png", ".jpg", ".jpeg", ".zip", ".doc", ".docx")):
                        continue
                    seen.add(normalized)
                    priority = 0 if re.search(
                        r"course|program|training|learn|academy|class", f"{label} {parsed.path}", re.I
                    ) else 1
                    candidates.append((priority, normalized))
                candidates.sort(key=lambda item: item[0])
                queue.extend(link for _, link in candidates)
    except TimeoutError:
        if not pages:
            raise
    if not pages:
        raise ValueError("Could not fetch the approved website.")
    return pages


def chunk_text(content: str) -> list[str]:
    if "## " in content or "• " in content:
        chunks: list[str] = []
        lines: list[str] = []
        heading = ""
        for line in content.splitlines():
            if line.startswith("## "):
                if lines:
                    chunks.append("\n".join(lines))
                heading = line
                lines = [line]
            elif len(line) > CHUNK_SIZE:
                if lines:
                    chunks.append("\n".join(lines))
                chunks.extend(chunk_text(line))
                lines = [heading] if heading else []
            elif len("\n".join(lines)) + len(line) + 1 > CHUNK_SIZE:
                chunks.append("\n".join(lines))
                lines = ([heading] if heading else []) + [line]
            else:
                lines.append(line)
        if lines:
            chunks.append("\n".join(lines))
        return chunks
    chunks = []
    start = 0
    while start < len(content):
        end = min(start + CHUNK_SIZE, len(content))
        if end < len(content):
            boundary = content.rfind(" ", start, end)
            if boundary > start:
                end = boundary
        chunk = content[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(content):
            break
        start = max(end - CHUNK_OVERLAP, start + 1)
    return chunks

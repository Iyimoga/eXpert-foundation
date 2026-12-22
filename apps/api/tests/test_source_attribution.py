from bs4 import BeautifulSoup

from app.services.public_web_ingestion import FetchedPage, attributed_chunks, heading_anchors


def test_section_citations_use_existing_heading_ids():
    soup = BeautifulSoup('<h2 id="fees">Fees</h2><h2>Contact</h2>', "html.parser")
    url = "https://example.edu/admissions"
    anchors = heading_anchors(soup, url)
    page = FetchedPage(url, "Admissions", "## Fees\nFee information.\n## Contact\nContact us.", "hash",
                       section_anchors=anchors)
    chunks = attributed_chunks(page)
    assert any("Fee information" in text and destination == url + "#fees" for text, destination in chunks)
    assert any("Contact us" in text and destination == url + "#:~:text=Contact" for text, destination in chunks)

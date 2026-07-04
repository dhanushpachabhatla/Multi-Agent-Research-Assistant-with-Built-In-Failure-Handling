from __future__ import annotations

"""Small deterministic source corpus used for reproducible evaluation.

These snippets stand in for web pages or API responses. Keeping them local lets
the harness prove failure handling without needing network access or API keys.
"""

from state import SourceSnippet


CORPUS: dict[str, list[SourceSnippet]] = {
    "spacex": [
        SourceSnippet(
            source_id="space-a",
            title="Company Registry: SpaceX",
            url="https://example.org/company/spacex",
            snippet="Space Exploration Technologies Corp. was founded by Elon Musk in 2002.",
            reliability=5,
        ),
        SourceSnippet(
            source_id="space-b",
            title="Space Industry Almanac",
            url="https://example.org/almanac/spacex",
            snippet="SpaceX, founded in 2002 by Elon Musk, develops launch vehicles and spacecraft.",
            reliability=4,
        ),
    ],
    "water boiling point": [
        SourceSnippet(
            source_id="water-a",
            title="Chemistry Reference",
            url="https://example.org/chemistry/water",
            snippet="At 1 atmosphere of pressure, pure water boils at 100 degrees Celsius.",
            reliability=5,
        ),
        SourceSnippet(
            source_id="water-b",
            title="School Lab Handbook",
            url="https://example.org/lab/water-boiling",
            snippet="Water's normal boiling point is 100 C at sea level.",
            reliability=4,
        ),
    ],
    "australia capital": [
        SourceSnippet(
            source_id="aus-a",
            title="Government Facts: Australia",
            url="https://example.org/gov/australia",
            snippet="Canberra is the capital city of Australia.",
            reliability=5,
        ),
        SourceSnippet(
            source_id="aus-b",
            title="Geography Desk",
            url="https://example.org/geography/australia",
            snippet="Australia's national capital is Canberra, while Sydney is its largest city.",
            reliability=4,
        ),
    ],
    "japan population": [
        SourceSnippet(
            source_id="japan-a",
            title="Demographic Review",
            url="https://example.org/demographics/japan",
            snippet="Japan's population was about 124 million in 2023 and has been declining for years.",
            reliability=4,
        ),
        SourceSnippet(
            source_id="japan-b",
            title="World Population Notes",
            url="https://example.org/population/japan",
            snippet="Recent estimates put Japan near 124 million people, with a downward trend.",
            reliability=4,
        ),
    ],
    "battery recycling": [
        SourceSnippet(
            source_id="battery-a",
            title="Battery Recycling Safety Brief",
            url="https://example.org/energy/battery-recycling",
            snippet="Lithium battery recycling risks include fire, toxic exposure, and inconsistent collection streams.",
            reliability=4,
        ),
        SourceSnippet(
            source_id="battery-b",
            title="Circular Energy Review",
            url="https://example.org/recycling/lithium",
            snippet="Recycling can reduce mineral demand, but facilities must manage thermal runaway and chemical hazards.",
            reliability=4,
        ),
    ],
    "photosynthesis": [
        SourceSnippet(
            source_id="photo-a",
            title="Biology Primer",
            url="https://example.org/biology/photosynthesis",
            snippet="Photosynthesis converts light energy, carbon dioxide, and water into glucose and oxygen.",
            reliability=5,
        ),
        SourceSnippet(
            source_id="photo-b",
            title="Plant Science Notes",
            url="https://example.org/plants/photosynthesis",
            snippet="Plants use chlorophyll to capture light and produce sugars during photosynthesis.",
            reliability=4,
        ),
    ],
}


def match_topic(query: str) -> str | None:
    """Map a natural-language query to one of the local corpus topics."""

    q = query.lower()
    if "spacex" in q:
        return "spacex"
    if "boiling" in q or "water" in q:
        return "water boiling point"
    if "australia" in q or "canberra" in q or "sydney" in q:
        return "australia capital"
    if "japan" in q or "population" in q:
        return "japan population"
    if "battery" in q or "lithium" in q:
        return "battery recycling"
    if "photosynthesis" in q:
        return "photosynthesis"
    return None

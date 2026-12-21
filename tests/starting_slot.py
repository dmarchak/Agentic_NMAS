"""A page's starting slot, asked as the browser asks it (C3166).

The device page opened at an action's card (`?op=deploy`, `?op=retire`, `?op=rekey`, Reload,
Capture, Restore intent) draws that card's starting slot: the card's heading over a busy line,
whose `hx-get` the browser sends once the page has drawn (`hx-trigger="load"`), swapping the
answer in the slot's place (`#device-op`, outerHTML). These read the slot from the page and
send its request with the headers htmx sends, so a test reads the card the person sees, and
nothing typed from memory. The batch preview pages (Devices › Plan a deploy, Monitoring's
Apply) draw theirs the same way, as `#apply-preview` (`APPLY`).
"""

import html
import re

#: The slots' ids: a device page's card, and a batch preview page's region.
CARD, APPLY = "device-op", "apply-preview"


def slot(page_html: str, target: str = CARD):
    """The starting slot's start tag on *page_html*, or None when the page draws none (a card
    drawn at once, or no card)."""
    m = re.search(r'<section\b[^>]*\bid="%s"[^>]*>' % re.escape(target), page_html, re.S)
    tag = m.group(0) if m else None
    return tag if tag and 'hx-trigger="load"' in tag and 'aria-busy="true"' in tag else None


def url(page_html: str, target: str = CARD) -> str:
    """The address the slot asks once the page has drawn; the page must draw a slot."""
    tag = slot(page_html, target)
    assert tag is not None, "the page draws no starting slot"
    return html.unescape(re.search(r'\bhx-get="([^"]+)"', tag).group(1))


def follow(client, page_html: str, target: str = CARD):
    """The slot's request sent as htmx sends it (`HX-Request`, its target *target*):
    ``(response, body)``."""
    r = client.get(url(page_html, target), headers={"HX-Request": "true", "HX-Target": target})
    return r, r.get_data(as_text=True)


def drawn(client, page_html: str, target: str = CARD) -> str:
    """*page_html* as the person sees it once the slot has answered: the slot's whole section
    swapped for its request's answer (htmx's outerHTML). A page that draws no slot is
    returned as it is."""
    if slot(page_html, target) is None:
        return page_html
    r, body = follow(client, page_html, target)
    assert r.status_code == 200, (r.status_code, body[:600])
    return swap(page_html, body, target)


def swap(page_html: str, answer: str, target: str = CARD) -> str:
    """*page_html* with its slot's whole section replaced by *answer* (htmx's outerHTML), for a
    test that sends the slot's request itself (`url`); the page must draw a slot."""
    tag = slot(page_html, target)
    assert tag is not None, "the page draws no starting slot"
    start = page_html.index(tag)
    end = page_html.index("</section>", start) + len("</section>")
    return page_html[:start] + answer + page_html[end:]

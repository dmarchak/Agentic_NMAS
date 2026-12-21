"""A device page's starting slot, asked as the browser asks it (C3166).

The device page opened at an action's card (`?op=deploy`, `?op=retire`, `?op=rekey`, Reload,
Capture, Restore intent) draws that card's starting slot: the card's heading over a busy line,
whose `hx-get` the browser sends once the page has drawn (`hx-trigger="load"`), swapping the
answer in the slot's place (`#device-op`, outerHTML). These read the slot from the page and
send its request with the headers htmx sends, so a test reads the card the person sees, and
nothing typed from memory.
"""

import html
import re

_SLOT = re.compile(r'<section\b[^>]*\bid="device-op"[^>]*>', re.S)


def slot(page_html: str):
    """The starting slot's start tag on *page_html*, or None when the page draws none (a card
    drawn at once, or no card)."""
    m = _SLOT.search(page_html)
    tag = m.group(0) if m else None
    return tag if tag and 'hx-trigger="load"' in tag and 'aria-busy="true"' in tag else None


def url(page_html: str) -> str:
    """The address the slot asks once the page has drawn; the page must draw a slot."""
    tag = slot(page_html)
    assert tag is not None, "the page draws no starting slot"
    return html.unescape(re.search(r'\bhx-get="([^"]+)"', tag).group(1))


def follow(client, page_html: str):
    """The slot's request sent as htmx sends it (`HX-Request`, its target `device-op`):
    ``(response, body)``."""
    r = client.get(url(page_html), headers={"HX-Request": "true", "HX-Target": "device-op"})
    return r, r.get_data(as_text=True)

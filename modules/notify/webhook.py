"""The webhooks (docs/HEAL_TO_INTENT.md section 10): the generic signed one, and Slack's,
Teams' and PagerDuty's own shapes (C2387).

A POST of JSON (`message.payload`: the incident's id, network, device, kind, outcome, step
summary and link), masked, with two headers a receiver checks:

- ``X-Mercury-Timestamp``: the send's time, whole seconds since the epoch;
- ``X-Mercury-Signature: sha256=<hex>``: HMAC-SHA256, keyed by the webhook's signing secret,
  over the timestamp, a full stop, and the body's exact bytes (``f"{ts}.".encode() + body``).

A receiver recomputes it over the bytes it received, compares in constant time, and refuses
a timestamp more than `TOLERANCE_S` (5 minutes) from its clock, so a captured request cannot
be replayed later (`verify`, the receiver's side, is here for a receiver to copy and for the
tests). The secret is typed by a person and held by the credential store under the
webhook's reference; it is read only here, at the send, and never sent (the signature is a
one-way function of it). Redirects are not followed: the body goes to the URL a person
verified, or nowhere. https, or http only to this host's loopback; IPv6 as IPv4.

The three receivers' formats (`FORMATS`) carry the same facts in the shape each receiver
reads, masked and checked for a held secret as the generic body is, and are not signed:
their receivers check no signature, and the secret is the URL itself (Slack's, Teams') or the
routing key (PagerDuty's), typed by a person and never drawn back.

- **Slack-compatible:** an incoming webhook's `text` (the subject, for a notification) and
  blocks: the message's text as one section, and Open in Mercury as a button.
- **Teams-compatible:** a message card: the subject as its title and summary, the text, and
  Open in Mercury as its action.
- **PagerDuty Events v2:** an incident event is a `trigger`, deduplicated by the incident's
  id, so its later events update the one alert; healed and cleared are its `resolve`. The
  routing key is held by the credential store under the webhook's reference and joins the
  body only after the body is checked, since the Events API reads it there. The URL is
  PagerDuty's when none is typed (`PAGERDUTY_URL`).
"""

import hashlib
import hmac
import json
import time

import requests

from modules.notify import message

#: The receiver's window on the timestamp (section 10: older than 5 minutes is refused).
TOLERANCE_S = 300
#: What a send posts with, a module attribute so a test hands in a fake.
POST = requests.post
USER_AGENT = "Mercury-notify/1"
#: The formats a webhook posts in (section 10's four): Mercury's own signed JSON, and three
#: receivers' shapes.
FORMATS = ("generic", "slack", "teams", "pagerduty")
#: The formats whose secret a person types (a signing secret, a routing key); Slack's and
#: Teams' secret is their URL.
NEEDS_SECRET = ("generic", "pagerduty")
#: Each format's typed secret, in words, for a refusal.
SECRET_WORDS = {"generic": "signing secret", "pagerduty": "routing key"}
#: PagerDuty's Events API v2 endpoint, used when a PagerDuty webhook's URL is left empty.
PAGERDUTY_URL = "https://events.pagerduty.com/v2/enqueue"
#: The events that resolve a PagerDuty alert (section 10: "a resolve on clear"); every other
#: event is a trigger on the incident's one alert.
PD_RESOLVE = ("healed", "cleared")
#: The events PagerDuty is told are critical; a test and a code are info, the rest warning.
PD_CRITICAL = ("cant_fix", "halted", "heal_blind", "rollout_stopped", "ci_disagrees",
               "sdn_unanswered", "sdn_auto_off")
PD_INFO = ("test", "verification")
#: PagerDuty's bound on a summary (the Events API v2: 1024 characters).
PD_SUMMARY_MAX = 1024
#: Slack's bound on a section's text is 3000 characters; the text is cut below it.
SLACK_TEXT_MAX = 2900


class Refused(ValueError):
    """A webhook send refused before anything left, and why."""


def body_bytes(payload: dict) -> bytes:
    """The body exactly as sent and signed: compact JSON, keys sorted, UTF-8."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def signature(secret: str, timestamp: str, body: bytes) -> str:
    """``sha256=<hex>``: HMAC-SHA256 keyed by *secret* over ``<timestamp>.<body>``."""
    mac = hmac.new(secret.encode("utf-8"), f"{timestamp}.".encode("ascii") + body,
                   hashlib.sha256)
    return "sha256=" + mac.hexdigest()


def verify(secret: str, timestamp: str, body: bytes, header: str, *, now: float = None,
           tolerance: int = TOLERANCE_S) -> tuple:
    """The receiver's check: ``(ok, why)``. Refuses a timestamp that is not whole seconds or
    is more than *tolerance* seconds from *now*, then compares the signature in constant
    time."""
    now = time.time() if now is None else now
    if not str(timestamp or "").isdigit():
        return False, f"the timestamp {timestamp!r} is not whole seconds"
    age = now - int(timestamp)
    if abs(age) > tolerance:
        return False, (f"the timestamp is {int(age)} s from the receiver's clock, past the "
                       f"{tolerance} s window")
    if not hmac.compare_digest(signature(secret, str(timestamp), body), str(header or "")):
        return False, "the signature does not match the body and timestamp"
    return True, ""


def _slack_escaped(words: str) -> str:
    """Slack's three control characters escaped, so a fact never reads as a link or mention."""
    return words.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _slack(facts: dict, url: str) -> dict:
    text = _slack_escaped(message.text(facts))
    if len(text) > SLACK_TEXT_MAX:
        text = text[:SLACK_TEXT_MAX].rstrip() + "…"
    blocks = [{"type": "section", "text": {"type": "mrkdwn", "text": text}}]
    if url:
        blocks.append({"type": "actions", "elements": [
            {"type": "button", "text": {"type": "plain_text", "text": "Open in Mercury"},
             "url": url}]})
    return {"text": message.subject(facts), "blocks": blocks}


def _teams(facts: dict, url: str) -> dict:
    subject = message.subject(facts)
    # A message card's text is Markdown, where one line break joins two lines: each is its own
    # paragraph.
    card = {"@type": "MessageCard", "@context": "https://schema.org/extensions",
            "summary": subject, "title": subject,
            "text": "\n\n".join(x for x in message.text(facts).split("\n") if x.strip())}
    if url:
        card["potentialAction"] = [{"@type": "OpenUri", "name": "Open in Mercury",
                                    "targets": [{"os": "default", "uri": url}]}]
    return card


def _pagerduty(facts: dict, url: str) -> dict:
    event = facts["event"]
    out = {"event_action": "resolve" if event in PD_RESOLVE else "trigger",
           "dedup_key": f"mercury-{facts['incident']}"}
    if out["event_action"] == "trigger":
        detail = {"summary": message.subject(facts)[:PD_SUMMARY_MAX],
                  "source": facts.get("device") or facts.get("network") or "Mercury",
                  "severity": ("critical" if event in PD_CRITICAL else
                               "info" if event in PD_INFO else "warning"),
                  "custom_details": message.payload(facts)}
        for key, fact in (("component", "device"), ("group", "network"), ("class", "kind")):
            if facts.get(fact):
                detail[key] = facts[fact]
        out["payload"] = detail
        if url:
            out["links"] = [{"href": url, "text": "Open in Mercury"}]
    return out


def body_of(fmt: str, facts: dict) -> dict:
    """What a webhook of *fmt* posts for *facts*, unmasked (`request` masks it): the generic
    JSON (`message.payload`), or the receiver's own shape."""
    if fmt == "generic":
        return message.payload(facts)
    url, _why = message.link_url(facts.get("link", ""))
    # A button's link is absolute or absent: Slack refuses a whole message whose button
    # carries a path, and the text already says the path and why it has no address.
    url = url if url.startswith(("https://", "http://")) else ""
    return {"slack": _slack, "teams": _teams, "pagerduty": _pagerduty}[fmt](facts, url)


def request(dest: dict, facts: dict, *, event: str, now: float = None) -> tuple:
    """``(url, body, headers)`` for one send of *facts* in the webhook's format, the generic
    one signed; refused (`Refused`) for a format not built, a typed secret not set, or bytes
    that would carry a held secret."""
    from modules import credentials
    from modules.notify import addresses

    fmt = dest.get("format") or "generic"
    if fmt not in FORMATS:
        raise Refused(f"the webhook format {fmt!r} is not one of {', '.join(FORMATS)}, so "
                      "nothing was sent")
    typed = dest.get("url", "") or (PAGERDUTY_URL if fmt == "pagerduty" else "")
    url = addresses.check_webhook_url(typed)
    secret = credentials.get_notify_secret(dest.get("secret_ref", "")) \
        if dest.get("secret_ref") else ""
    if fmt in NEEDS_SECRET and not secret:
        raise Refused(f"the webhook's {SECRET_WORDS[fmt]} is not set, so nothing was sent")
    shaped = message.mask(body_of(fmt, facts))
    body = body_bytes(shaped)
    # Slack's and Teams' URL is their secret, so the body may carry it no more than a key.
    held = [s for s in (secret, url if fmt in ("slack", "teams") else "") if s]
    if message.carries_secret(body, held):
        raise Refused("the body carried the webhook's secret, so it was not sent")
    headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT,
               "X-Mercury-Event": event}
    if fmt == "pagerduty":
        # The Events API reads its routing key in the body: joined after the body is checked.
        body = body_bytes(dict(shaped, routing_key=secret))
    if fmt == "generic":
        ts = str(int(time.time() if now is None else now))
        headers.update({"X-Mercury-Timestamp": ts,
                        "X-Mercury-Signature": signature(secret, ts, body)})
    return url, body, headers


def send(dest: dict, facts: dict, *, event: str, timeout: float, now: float = None) -> int:
    """POST one event in the webhook's format; the HTTP status on a 2xx, else raises naming
    the status."""
    url, body, headers = request(dest, facts, event=event, now=now)
    resp = POST(url, data=body, headers=headers, timeout=timeout, allow_redirects=False)
    if not 200 <= resp.status_code < 300:
        raise requests.HTTPError(f"the receiver answered HTTP {resp.status_code}")
    return resp.status_code

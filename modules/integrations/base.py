"""integrations/base.py

Shared base for every external-tool client.

Provides config load/save, a ``requests.Session`` with retry and timeout, a TLS
verify toggle, and a uniform ``{"ok": bool, "error": str, ...}`` result shape
matching the convention the rest of the codebase uses.

Constraint: every integration is optional. An unconfigured or unreachable tool
returns ``{"ok": False, "error": ...}``; it never raises into a request handler.
Nothing here is network-specific — all endpoints come from Settings.
"""

import logging

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from modules.secrets_store import get_secret
from modules.settings_schema import get_setting

log = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 5.0
#: The longest a service's own words for a refusal are kept (board E3).
DETAIL_LIMIT = 500


def _refusal_words(r) -> str:
    """The service's own words for a 4xx or 5xx, so a caller can say why: a JSON answer's
    `error` (Prometheus's form for a query it refused, board E3), else a plain-text answer's
    first line (Loki's form, C821: "HTTP 400" alone named no reason). An HTML page (a proxy's
    error page) says nothing a person can act on, and is left out. Masked on the way out, as
    every answer carrying a service's text is, BEFORE it is cut: a secret cut in two would
    escape a mask by value. "" when there are none."""
    from modules.redact import redact_text

    try:
        body = r.json()
    except Exception:                                 # noqa: BLE001 - no JSON: its text
        body = None
    kind = ((getattr(r, "headers", None) or {}).get("Content-Type") or "").lower()
    if isinstance(body, dict):
        words = body.get("error") if isinstance(body.get("error"), str) else ""
    elif body is None and "html" not in kind:
        text = getattr(r, "text", "") or ""
        words = next((line.strip() for line in str(text).splitlines() if line.strip()), "")
    else:
        words = ""
    return redact_text(words)[:DETAIL_LIMIT] if words else ""


def error_words(r: dict) -> str:
    """A failed call's answer (`_get`'s ``{"ok": False, "error", "detail"?}``) in words: its
    error, and the service's own reason in brackets when it gave one (C821, C966: "HTTP 400"
    alone names no reason). The one place a caller says it, so every caller says it alike."""
    detail = r.get("detail")
    return f"{r.get('error')}" + (f" ({detail})" if detail else "")


def timed_out(exc) -> bool:
    """Whether *exc* (requests' exception) is a read or connect that ran out of time, read
    through what requests wraps: a `requests.Timeout`, or a ConnectionError whose urllib3
    MaxRetryError's reason (in its args, as requests passes it) or whose cause is a timeout.
    A refused, reset or unreachable connection is not."""
    import socket

    from urllib3.exceptions import MaxRetryError, NewConnectionError
    from urllib3.exceptions import TimeoutError as Urllib3Timeout

    seen = 0
    while exc is not None and seen < 8:
        if isinstance(exc, NewConnectionError):
            # Refused or unreachable: urllib3 2 derives it from ConnectTimeoutError.
            return False
        if isinstance(exc, (requests.exceptions.Timeout, Urllib3Timeout, socket.timeout,
                            TimeoutError)):
            return True
        inner = exc.args[0] if getattr(exc, "args", None) else None
        if isinstance(exc, MaxRetryError):
            exc = exc.reason
        elif isinstance(inner, MaxRetryError):
            exc = inner.reason
        else:
            exc = exc.__cause__ or exc.__context__
        seen += 1
    return False


class IntegrationClient:
    """Base class for an external-tool client.

    Subclasses set :attr:`name`, :attr:`label`, :attr:`url_key`, and the
    ``*_KEYS`` tuples, then implement :meth:`test_connection`.
    """

    #: settings-key prefix, e.g. "prometheus"
    name: str = ""
    #: human-readable name for the UI
    label: str = ""
    #: settings key holding the base URL
    url_key: str = ""
    #: settings keys holding secrets (masked in the UI, encrypted at rest)
    secret_keys: tuple = ()
    #: non-secret settings keys this integration owns
    plain_keys: tuple = ()

    def __init__(self, timeout: float = DEFAULT_TIMEOUT, list_name: str = ""):
        self.timeout = timeout
        self._session = None
        #: The network this client is FOR (P.8 step 3): its settings resolve through
        #: `list_settings`. Empty is the installation's values, as before P.8.
        self.list_name = list_name or ""

    # ── configuration ───────────────────────────────────────────────────────

    def _setting(self, key: str, default=None):
        """A setting FOR this client's network: the one way a client reads its settings
        (tests/test_integrations_read_for_a_list.py refuses a direct read)."""
        if not self.list_name:
            # Built for no list: the global file, which is the Default network's layer (P.8
            # decision 1). Steps 5 and 8 build each client for its list.
            return get_setting(key, default)
        from modules import list_settings

        return list_settings.value(self.list_name, key, default)

    def _secret(self, key: str, default: str = "") -> str:
        """A secret FOR this client's network, decrypted."""
        if not self.list_name:
            return get_secret(key, default)
        from modules import list_settings

        return list_settings.secret(self.list_name, key) or default

    @property
    def url(self) -> str:
        return (self._setting(self.url_key, "") or "").rstrip("/")

    @property
    def verify_tls(self) -> bool:
        return bool(self._setting(f"{self.name}_verify_tls", True))

    def is_configured(self) -> bool:
        """True when the integration has enough settings to attempt a call."""
        return bool(self.url)

    # get_config and save_config left with today's Integrations card (7.8, 2026-10-15), their
    # one caller: v2's settings cards read and write through modules/settings_page.py and
    # modules/installation_settings.py, under write_settings and list_settings.write.

    # ── HTTP ────────────────────────────────────────────────────────────────

    def _auth_headers(self) -> dict:
        """Override to supply Authorization headers."""
        return {}

    def session(self) -> requests.Session:
        """Return a retrying session. Built once, rebuilt after a config save."""
        if self._session is None:
            s = requests.Session()
            s.headers.update({"Accept": "application/json"})
            s.headers.update(self._auth_headers())
            s.verify = self.verify_tls
            retry = Retry(
                total=2,
                backoff_factor=0.3,
                status_forcelist=(500, 502, 503, 504),
                # GET only (C1247): Kea's control-agent commands are POSTs and not idempotent.
                allowed_methods=("GET",),
            )
            s.mount("http://", HTTPAdapter(max_retries=retry))
            s.mount("https://", HTTPAdapter(max_retries=retry))
            self._session = s
        return self._session

    def _get(self, path: str, **params) -> dict:
        """GET *path* relative to the configured URL. Never raises."""
        if not self.is_configured():
            return {"ok": False, "error": "Not configured — set in Settings"}
        url = f"{self.url}/{path.lstrip('/')}"
        try:
            r = self.session().get(url, params=params or None, timeout=self.timeout)
            if r.status_code in (401, 403):
                # REFUSED, never "down" in general (P.21, C354): the service answered and
                # refused the tool's credential, so the fix is the credential, not the path.
                return {"ok": False, "status": r.status_code, "refused": True,
                        "error": f"HTTP {r.status_code}: {self.label} refused the tool's "
                                 "credential"}
            if r.status_code >= 400:
                out = {"ok": False, "error": f"HTTP {r.status_code}", "status": r.status_code}
                detail = _refusal_words(r)
                if detail:
                    out["detail"] = detail
                return out
            return {"ok": True, "status": r.status_code, "response": r}
        except requests.exceptions.SSLError as exc:
            return {"ok": False, "error": f"TLS error: {exc}"}
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as exc:
            # What happened, never a guess (C3330): a read that timed out reaches here as a
            # ConnectionError when urllib3's Retry gave up on it (MaxRetryError's reason is
            # the ReadTimeoutError), and "Could not connect" named the wrong cause while Loki
            # listened and answered /ready. Nothing answered either way (`not_answering`, for
            # reader_job's rule 14).
            if timed_out(exc):
                return {"ok": False, "not_answering": True, "timed_out": True,
                        "error": f"{self.label} did not answer within {self.timeout:g} s "
                                 f"({path.lstrip('/')})"}
            return {"ok": False, "not_answering": True,
                    "error": f"Could not connect to {self.url}"}
        except Exception as exc:                      # noqa: BLE001 - never raise into a handler
            log.warning("%s: unexpected error calling %s: %s", self.name, path, exc)
            return {"ok": False, "error": str(exc)}

    # ── health ──────────────────────────────────────────────────────────────

    def test_connection(self) -> dict:
        """Probe the tool. Subclasses override with the tool's health endpoint."""
        return {"ok": False, "error": "test_connection not implemented"}

    def status(self) -> dict:
        """Badge state for the dashboard strip: green / red / grey."""
        if not self.is_configured():
            return {"ok": True, "state": "not_configured", "label": self.label,
                    "message": "Not configured — set in Settings"}
        result = self.test_connection()
        return {
            "ok": True,
            "state": ("up" if result.get("ok") else
                      "refused" if result.get("refused") else "down"),
            "label": self.label,
            "message": result.get("error") or result.get("message", "Connected"),
        }

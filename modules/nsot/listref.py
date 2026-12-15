"""nsot/listref.py — a device list, resolved once and carried.

**Three defects in this project had one shape**: a function was told which
list to work on, and then asked a global which list was current.

1. The pipeline called ``get_current_list_name()`` at three points *after* the
   push, including the golden commit. That function reads a file on disk, so
   switching lists during a 45-90s convergence window committed one network's
   captures into another's repository.
2. ``plan_restore()`` took ``list_name``, used it for the repo, and read its
   devices from ``get_current_device_list()``.
3. ``check_right_repository()`` compared ``slug == list_name`` — ``'default'``
   against ``'Default'`` — so every adopted list failed its own uniqueness
   check, reporting itself as the other list that already owns the repository.

The first two are "asked again later". The third is subtler and is why this
is a **type** rather than a convention: a list has *two* names. The operator
sees ``Default``; the directory is ``default``. Passing "the list name" as a
string leaves every caller to decide which one it meant, and a comparison
between the two is always false.

A ``ListRef`` carries both, plus the paths derived from them, so there is
nothing left to re-derive and nothing to confuse. Passing one through a
function signature makes "which list" a parameter rather than ambient state.

**Resolution happens in one place.** Two derivations existed:
``get_current_device_list()`` reads a registry (``lists`` in the device-lists
config) and falls back to ``list_slug(name)``; ``get_list_data_dir()`` calls
``list_slug(name)`` directly, ignoring the registry. They agree today because
the migration writes ``lists[name] = list_slug(name)`` — but "they agree
today" is how the other three started.
"""

import contextlib
import contextvars
import logging
import os
from dataclasses import dataclass

log = logging.getLogger(__name__)


class UnknownList(Exception):
    """No list answers to this name or slug."""


@dataclass(frozen=True)
class ListRef:
    """A device list, resolved. Frozen: a carried reference cannot drift.

    ``name`` is what the operator sees. ``slug`` is the directory. They are
    different strings and comparing one to the other is always false, which
    is the bug this type exists to make unrepresentable.
    """

    name: str
    slug: str
    data_dir: str
    repo_dir: str
    csv_path: str

    def __str__(self) -> str:                  # pragma: no cover - display
        return self.name

    def matches(self, other) -> bool:
        """Same list? Compares IDENTITY, not either of the two names.

        ``check_right_repository()`` asked ``slug == list_name`` and got
        ``'default' != 'Default'``. Resolving both sides to a real directory
        answers "is this the same list", which is the question, rather than
        "do these two strings match", which was never it.
        """
        if other is None:
            return False
        if isinstance(other, ListRef):
            return os.path.realpath(self.data_dir) == os.path.realpath(
                other.data_dir)
        try:
            return self.matches(resolve(str(other)))
        except UnknownList:
            return False


def _registry() -> dict:
    """``{display name: slug}`` from the device-lists config, or ``{}``."""
    try:
        from modules.device import _load_device_lists_config

        config = _load_device_lists_config() or {}
        lists = config.get("lists") or {}
        return {name: slug for name, slug in lists.items()
                if isinstance(slug, str) and not slug.endswith(".csv")}
    except Exception as exc:                   # noqa: BLE001
        log.warning("listref: could not read the device-list registry: %s", exc)
        return {}


def _build(name: str, slug: str) -> ListRef:
    """One accessor for the directory: ``config.get_list_data_dir()``.

    A first version joined ``LISTS_DIR`` with the registry's slug and fell
    back to the accessor. That is a SECOND derivation of the thing this
    module exists to derive once — and it broke immediately: a caller that
    had overridden `get_list_data_dir` still got the real directory, so a
    uniqueness check enumerated the wrong parent and found no rival to
    refuse.

    Everything else in the app reaches a list's files through that accessor,
    so a ref built any other way describes a directory the rest of the app is
    not using. The registry's job here is only to map slug to display name.
    """
    from modules.config import get_list_data_dir, list_slug

    data_dir = get_list_data_dir(name)
    derived = list_slug(name)
    if slug and slug != derived:
        # The registry and `list_slug()` disagree. The app cannot honour both
        # -- `get_current_device_list()` reads the registry while everything
        # else derives -- so this is a real inconsistency, not a preference.
        log.warning("listref: registry slug %r for list %r does not match the "
                    "derived slug %r; the rest of the app derives, so that is "
                    "what this ref uses", slug, name, derived)
    return ListRef(name=name, slug=derived, data_dir=data_dir,
                   repo_dir=os.path.join(data_dir, "config_repo"),
                   csv_path=os.path.join(data_dir, "devices.csv"))


def resolve(name: str) -> ListRef:
    """A ``ListRef`` for *name*, which may be a display name OR a slug.

    Accepting both is deliberate. Callers receive a list identifier from a
    request parameter, a config file or another module, and which of the two
    names it is has never been consistent — that inconsistency is defect 3.
    Refusing a slug would move the bug rather than remove it.
    """
    from modules.config import list_slug

    if isinstance(name, ListRef):
        return name
    text = (name or "").strip()
    if not text:
        raise UnknownList("no list name given")

    registry = _registry()
    if text in registry:
        return _build(text, registry[text])

    # A slug was passed. Find the display name that owns it, so the ref is
    # complete either way -- a caller given only a slug still gets the name
    # to show, and one given only a name still gets the directory.
    for display, slug in registry.items():
        if slug == text:
            return _build(display, slug)

    # Unregistered: derive, and say so. Not an error -- a list can exist on
    # disk before the registry catches up -- but worth a line, because a
    # silently derived slug is how two directories for one list appear.
    derived = list_slug(text)
    if registry:
        log.info("listref: '%s' is not in the device-list registry; "
                 "deriving slug '%s'", text, derived)
    return _build(text, derived)


def network_id(name) -> str:
    """The network's ONE canonical id (C1903, the operator's design): its slug, lower case,
    separate from the display name a person sees. Every key into a store or a reader's value
    that holds something per network is this id, and every lookup of one goes through here.

    *name* may be the display name (``Default``) or the id (``default``), in any case, or a
    `ListRef` (already resolved: its slug). A name no network answers to RAISES `UnknownList`,
    naming it, never an empty answer: C1903's defect was a store keyed ``Default`` asked for
    ``default``, which answered "holds nothing" and lost every observed link silently.
    Creates nothing (register C51): unlike `resolve`, it builds no ref, so it makes no folder.
    A network is one when `exists` says so: registered, by name or id, or on disk and not
    deleted."""
    from modules.config import list_slug

    if isinstance(name, ListRef):
        return name.slug
    text = str(name or "").strip()
    if not text:
        raise UnknownList("no network named")
    registry = _registry()
    derived = list_slug(text)
    for display, slug in registry.items():
        if text in (display, slug) or derived in (list_slug(display), slug):
            return list_slug(display)
    if not exists(text):
        known = sorted(registry, key=str.lower)
        raise UnknownList(f"no network answers to {text[:60]!r}: the registered networks are "
                          + (", ".join(known[:10]) + (f" and {len(known) - 10} more"
                                                     if len(known) > 10 else "")
                             if known else "none"))
    return derived


def display_name(name) -> str:
    """The name a person sees for the network *name* (either spelling, or a `ListRef`): its
    registered display name, found by its one id (`network_id`, which raises for a name no
    network answers to); a network on disk and not yet registered is named as asked. Builds
    nothing."""
    from modules.config import list_slug

    if isinstance(name, ListRef):
        return name.name
    nid = network_id(name)
    return next((display for display in _registry() if list_slug(display) == nid),
                str(name).strip())


def keyed(mapping, name, default=None):
    """*mapping*'s entry for the network *name*, through `network_id` (an unknown name raises
    `UnknownList`). A value stored before C1903 is keyed by the display name: during the
    transition the id's key is read first, then a key that is the same network by its slug
    (expand, then contract: the contract step, dropping the display-name read once no stored
    value holds one, is its own register row). A writer keys by `network_id` alone."""
    from modules.config import list_slug

    nid = network_id(name)
    held = mapping or {}
    if nid in held:
        return held[nid]
    for key, value in held.items():
        if isinstance(key, str) and key.strip() and list_slug(key) == nid:
            return value
    return default


def in_networks(names, name) -> bool:
    """Is the network *name* among *names* (a stored list of networks, by id or by display
    name)? `keyed`'s rule, so a membership and a lookup cannot disagree."""
    return keyed(dict.fromkeys(names or (), True), name, False)


def by_display_name(per_network) -> list:
    """A per-network value as ``[(display name, value)]``, sorted by the name: the reverse of
    `keyed`, for a screen or record a person reads. Keys may be ids (C1903, C1944) or display
    names stored before; a network since removed keeps the key it was stored under."""
    shown = {}
    for key, value in (per_network or {}).items():
        try:
            shown[display_name(key)] = value
        except UnknownList:                             # a network since removed
            shown[key] = value
    return sorted(shown.items())


def names() -> list:
    """Every registered network's display name, sorted. A deleted network is unregistered, so
    it is not one of them. Unlike :func:`_registry`, a registry that cannot be read RAISES:
    a check over every network (C1181: two networks may not own one Kea) must never read an
    unreadable registry as "no other network"."""
    from modules.device import _load_device_lists_config

    lists = (_load_device_lists_config() or {}).get("lists") or {}
    return sorted((name for name, slug in lists.items()
                   if isinstance(slug, str) and not slug.endswith(".csv")), key=str.lower)


def exists(name) -> bool:
    """Is there a list answering to *name*: registered by name or slug, or a
    directory on disk (a list can exist on disk before the registry catches
    up, which is why `resolve()` derives)? Creates nothing (register C51):
    `resolve()` itself cannot answer this, because building a ref calls the
    accessor that creates the directory it was asked about.

    A network that was DELETED (`network_admin.is_deleted`: unregistered, its
    folder moved aside) is not one, whatever folder is at its path now: a read
    re-created W2 walk's folder, empty, 3 s after its delete (C1074), and with
    that folder every guard asking this let its Settings page draw live and
    its writes through (C1029)."""
    import os

    from modules.config import list_data_path, list_slug

    text = str(name or "").strip()
    if not text:
        return False
    registry = _registry()
    if text in registry or text in registry.values() or list_slug(text) in registry.values():
        return True
    from modules.network_admin import is_deleted

    if is_deleted(text):
        return False
    return os.path.isdir(list_data_path(text))


def active() -> ListRef:
    """The currently selected list.

    **Named so that reading ambient state is visible at the call site.** The
    three defects above all looked like ordinary calls; `ListRef.active()`
    reads as a deliberate act, and a function that already holds a `ListRef`
    calling it is obviously wrong.

    **On a v2 request it is the page's network** (board N, 2026-10-05): the
    network its address names (a settings path's ``<list_name>``, else
    ``?list=``; refused before any view when there is none), else the verified
    person's own choice (`network_choice`), else the installation's current
    list. Anywhere else (a background job, a host script) it is the
    installation's current list, as before. Every request a v2 page makes after
    its first render names the page's network in its address
    (`routes/page_network`, W2's A1), so the person's choice decides only a
    page opened with no network named.
    """
    from modules.config import get_current_list_name

    return resolve(_request_choice() or get_current_list_name())


def active_name() -> str:
    """`active()`'s NAME, building nothing: for a page that only draws it (the top bar), since
    resolving a ref makes the list's folder (C638's first fix created one on every page)."""
    from modules.config import get_current_list_name

    return _request_choice() or get_current_list_name()


#: Routes outside /v2/ that v2 pages call and that answer for the page's network, read from the
#: address as a v2 route reads it (`routes/page_network` writes it in, W2's A1): History's
#: Verify the remote and Push now (each read only the installation's list, so on any other
#: network's History they verified and PUSHED the installation's), and Needs attention's
#: Acknowledge (it finds the row again among the page's network's sources).
PAGE_ROUTES_OUTSIDE_V2 = ("remote.verify", "remote.push", "attention.acknowledge")


#: The network a background computation is FOR (C3166: Needs attention computed per network
#: in the background, `modules.attention_store`): set only by `computing_for`, read first by
#: `_request_choice`, so every source asked inside it reads that network as a v2 request
#: naming it would. Per thread and per context; empty everywhere else.
_COMPUTING_FOR = contextvars.ContextVar("nmas_computing_for", default="")


@contextlib.contextmanager
def computing_for(name: str):
    """Inside it, `active()` and `active_name()` answer *name*: a background computation for
    one network (`attention_store.refresh`), which has no request to name it."""
    token = _COMPUTING_FOR.set(str(name or ""))
    try:
        yield
    finally:
        _COMPUTING_FOR.reset(token)


def _request_choice() -> str:
    """The network a v2 request is about, or "": read once per request. A background
    computation for one network (`computing_for`) answers that network."""
    named = _COMPUTING_FOR.get()
    if named:
        return named
    try:
        from flask import g, has_request_context, request
    except ImportError:
        return ""
    if not has_request_context() or not (request.path.startswith("/v2/")
                                         or request.endpoint in PAGE_ROUTES_OUTSIDE_V2):
        return ""
    if "network_choice" in g:
        return g.network_choice
    # A settings path names its network (`/v2/settings/network/<list_name>`), and the page draws
    # that one in its top bar: so it is the page's network, whatever the query says (W2's A1).
    name = str((request.view_args or {}).get("list_name") or "").strip() or \
        (request.args.get("list") or "").strip()
    if not name:
        from modules import network_choice

        name = network_choice.for_request()
    g.network_choice = name if name and exists(name) else ""
    return g.network_choice


def coerce(value) -> ListRef:
    """A ``ListRef`` from a ``ListRef``, a name, a slug, or nothing.

    The migration seam: a route that still receives a string can hand it
    straight to a function that wants a ref, and a function that wants a ref
    can accept one from a caller not yet converted.
    """
    if isinstance(value, ListRef):
        return value
    if value:
        return resolve(value)
    return active()

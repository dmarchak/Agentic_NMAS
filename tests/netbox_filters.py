"""The filters the product sends NetBox, read from its source (C1226).

NetBox IGNORES a filter name it does not know (measured on the lab's NetBox 2026-10-17:
``dcim/devices/?no_such_filter=1`` counted every device), so a misspelt or retired filter turns
`_nb_first` into "the first object" and a get-or-create adopts an unrelated one. This module
finds every `_nb_get`/`_nb_first` call in the product and the filter names it passes, so a test
can hold each against the names NetBox's own schema declares for that endpoint
(tests/fixtures/netbox/filters.json, read from the host NetBox's OpenAPI schema), and the fake
(tests/fake_netbox.py) can ignore a name NetBox does not know, as NetBox does.
"""

import ast
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FILTERS = os.path.join(HERE, "fixtures", "netbox", "filters.json")
#: Where the product's NetBox reads live.
SOURCES = ("modules", "routes", "app.py")
CALLS = ("_nb_get", "_nb_first")
#: Names a list request carries that are no filter: paging and the response's shape.
NOT_FILTERS = {"limit", "offset", "brief", "include", "exclude", "ordering", "fields",
               "omit"}


def _files():
    from tests import source_index
    return source_index.tracked(*SOURCES, suffix=".py")


def _endpoint(node):
    """The endpoint a call's path argument names, ``"dcim/devices"``, or None when it is built
    at run time (an f-string with a placeholder, a variable)."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value.strip("/")
    return None


def _dict_keys(scope, name: str):
    """The constant keys a dict named *name* is given in *scope* (a function): its literal
    (``params = {"prefix": p}``) and each ``params["vrf_id"] = …``; None when anything else
    could add one (a non-literal value, ``params.update``, a key built at run time)."""
    keys, seen = set(), False
    for node in ast.walk(scope):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == name:
                    if not isinstance(node.value, ast.Dict) or None in node.value.keys:
                        return None
                    for k in node.value.keys:
                        if not (isinstance(k, ast.Constant) and isinstance(k.value, str)):
                            return None
                        keys.add(k.value)
                    seen = True
                elif isinstance(t, ast.Subscript) and getattr(t.value, "id", "") == name:
                    if not (isinstance(t.slice, ast.Constant) and isinstance(t.slice.value, str)):
                        return None
                    keys.add(t.slice.value)
        elif isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == name:
            if not isinstance(node.value, ast.Dict) or None in node.value.keys:
                return None
            for k in node.value.keys:
                if not (isinstance(k, ast.Constant) and isinstance(k.value, str)):
                    return None
                keys.add(k.value)
            seen = True
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and getattr(node.func.value, "id", "") == name \
                and node.func.attr in ("update", "setdefault"):
            return None
    return keys if seen else None


def calls() -> list:
    """``[{"file", "line", "endpoint", "filters", "dynamic"}]``: each `_nb_get`/`_nb_first`
    call in the product. *endpoint* None when the path is built at run time; *filters* the
    keyword names it passes, a ``**params`` spread read from the dict its function builds
    (`_dict_keys`); *dynamic* when a spread's keys cannot be read so."""
    out = []
    for path in _files():
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=path)
        scopes = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef,
                                                              ast.AsyncFunctionDef))]
        owner = {}
        for scope in scopes:                     # the innermost function holding each call
            for node in ast.walk(scope):
                owner[id(node)] = scope
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if name not in CALLS or len(node.args) < 3:
                continue
            filters, dynamic = {k.arg for k in node.keywords if k.arg}, False
            for k in node.keywords:
                if k.arg is None:
                    got = (_dict_keys(owner[id(node)], k.value.id)
                           if isinstance(k.value, ast.Name) and id(node) in owner else None)
                    if got is None:
                        dynamic = True
                    else:
                        filters |= got
            out.append({"file": os.path.relpath(path, ROOT), "line": node.lineno,
                        "endpoint": _endpoint(node.args[2]),
                        "filters": sorted(filters - NOT_FILTERS), "dynamic": dynamic})
    return out


_SCHEMA_NAMES = {}


def known() -> dict:
    """``{endpoint: set of filter names}`` NetBox's schema declares for each list endpoint."""
    if not _SCHEMA_NAMES:
        with open(FILTERS, encoding="utf-8") as fh:
            doc = json.load(fh)
        _SCHEMA_NAMES.update({e: frozenset(names) for e, names in doc["endpoints"].items()})
        _SCHEMA_NAMES.update({e: None for e in doc["absent"]})
    return _SCHEMA_NAMES


def problems(found: list, names: dict) -> list:
    """Each call of *found* (`calls`) whose endpoint NetBox's schema does not list, or that
    sends a filter name the endpoint does not declare (*names*, `known`), in words."""
    out = []
    for c in found:
        ep = c["endpoint"]
        if ep is None:
            continue
        if ep not in names:
            out.append(f"{c['file']}:{c['line']}: {ep}/ is not in tests/fixtures/netbox/"
                       "filters.json: read its filters from NetBox's schema into it")
            continue
        if names[ep] is None:
            continue                       # an endpoint this NetBox lacks, asked as a fallback
        for k in c["filters"]:
            if k not in names[ep]:
                out.append(f"{c['file']}:{c['line']}: {ep}/?{k}= is no filter NetBox declares, "
                           "and NetBox ignores a filter it does not know, so the read answers "
                           "as if unfiltered")
    return out

"""No v2 template reads Flask's own `config` or `session` (C4723).

Flask puts its application config and the session into every template's globals. A template
that draws a context name `config` falls back to Flask's when a route does not pass one: the
first-boot reveal's refusals did, and drew `<Config {…, 'SECRET_KEY': …}>` in the page's
`<pre>` to whoever was refused (found 2026-12-31 by C900's test of a reveal with no reason).

**The population, by property:** every template under templates/v2, parsed by the app's own
filters, tests and extensions with no globals, so every name a template reads from outside
itself is listed (`jinja2.meta.find_undeclared_variables`). **What it assumes stays true:**
Flask's globals named here are the ones that carry the app's secrets; a route's context name
that collides with them is renamed, never passed by luck.

The scan is shown able to see: the first-boot template as it was is found.
"""

import os

import pytest
from jinja2 import Environment, meta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V2 = os.path.join(ROOT, "templates", "v2")

#: Flask's template globals that hold the application's secrets or a person's session.
SECRET_GLOBALS = ("config", "session")

#: The v2 templates the scan must keep reading (about 470 on 2026-12-31).
FLOOR = 300

#: The first-boot reveal's block as it was before C4723.
AS_IT_WAS = ("{%- if mode == 'bootstrap' and config %}\n"
             "<pre class=\"mono small set-config\">{{ config }}</pre>{% endif %}")


def _env():
    from app import app

    env = Environment(extensions=list(app.jinja_env.extensions))
    env.filters.update(app.jinja_env.filters)
    env.tests.update(app.jinja_env.tests)
    return env


def _reads(env, source):
    return meta.find_undeclared_variables(env.parse(source)) & set(SECRET_GLOBALS)


def _templates():
    for root, _dirs, files in os.walk(V2):
        for f in sorted(files):
            if f.endswith(".html"):
                yield os.path.join(root, f)


def test_no_v2_template_reads_the_apps_config_or_session():
    env = _env()
    paths = list(_templates())
    assert len(paths) >= FLOOR, f"only {len(paths)} v2 templates read"
    found = {}
    for p in paths:
        with open(p, encoding="utf-8") as fh:
            names = _reads(env, fh.read())
        if names:
            found[os.path.relpath(p, ROOT)] = sorted(names)
    assert found == {}, (
        "a template reads Flask's own config or session, drawn whenever a route passes no "
        f"value of that name; rename the context name: {found}")


@pytest.mark.parametrize("source", [AS_IT_WAS, "{{ session.get('x') }}"])
def test_the_scan_finds_a_template_reading_them(source):
    assert _reads(_env(), source)


def test_a_context_name_of_another_spelling_is_left():
    assert not _reads(_env(), "{% if boot_config %}<pre>{{ boot_config }}</pre>{% endif %}")

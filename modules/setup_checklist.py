"""The first-run checklist (the UX fork's step 6, C4452; board setup-checklist,
docs/boards/setup-checklist.html): what a network needs before Mercury can manage it, each step
measured, never ticked by hand, so the list is right however a step was done (through Mercury,
an import, a restore of `data/`).

Shown on Home while a required step of the active network is not done, and gone once they all
are: nothing to dismiss. A step that cannot be read says so and keeps the list showing, never
counted done.

Each measurement is a local read with no device or network I/O: the credential store's
profile names (`credentials.list_profiles`, masked), the network's inventory
(`device.presence`, the read Needs attention already makes), its repository's saved configs
(`device._goldens_presence`, one `git ls-tree`), and its integration settings
(`IntegrationClient.is_configured`, a setting read). Each step's words and link are drawn by
`setup_step` in templates/v2/_setup_steps.html, the one place, so the empty pages that name a step
say it in the same words.
"""

import logging
import os

log = logging.getLogger(__name__)

#: The steps, in order: (key, required). The words and links are the template's. A login
#: profile is the first step and not a required one: a device can carry its own login (added
#: with one, or by a device override), so a network whose devices are added and saved is set
#: up whether or not a profile exists.
STEPS = (("login", False), ("devices", True), ("saved", True), ("monitoring", False))


def _login() -> tuple:
    from modules import credentials

    try:
        n = len(credentials.list_profiles())
    except Exception as exc:                          # noqa: BLE001 - said, never "done"
        return None, f"the credential store could not be read ({type(exc).__name__})"
    return (n > 0), (f"{n} profile{'' if n == 1 else 's'}" if n else "no profile yet")


def _devices(network: str) -> tuple:
    from modules import device

    got = device.presence(network)
    return ({"some": True, "none": False}.get(got["state"]), got.get("why") or "")


def _saved(network: str) -> tuple:
    from modules import config, device

    got = device._goldens_presence(
        os.path.join(config.get_list_data_dir(network), "config_repo"), "")
    words = {"some": "saved configs are committed", "none": "no saved config yet"}
    return ({"some": True, "none": False}.get(got["state"]),
            words.get(got["state"]) or got.get("why") or "")


def _monitoring(network: str) -> tuple:
    from modules.integrations.grafana import GrafanaIntegration
    from modules.integrations.prometheus import PrometheusIntegration

    try:
        on = [name for name, cls in (("Prometheus", PrometheusIntegration),
                                     ("Grafana", GrafanaIntegration))
              if cls(list_name=network).is_configured()]
    except Exception as exc:                          # noqa: BLE001 - said, never "done"
        return None, f"its integration settings could not be read ({type(exc).__name__})"
    return bool(on), (" and ".join(on) + " set" if on else "neither Prometheus nor Grafana set")


def checklist(network: str) -> dict:
    """``{"network", "steps": [{"key", "required", "done", "why"}], "done", "total", "show"}``:
    *done* True, False, or None when it could not be read; *show* while a required step is not
    True."""
    reads = {"login": _login, "devices": lambda: _devices(network),
             "saved": lambda: _saved(network), "monitoring": lambda: _monitoring(network)}
    steps = []
    for key, required in STEPS:
        try:
            done, why = reads[key]()
        except Exception as exc:                      # noqa: BLE001 - said, never "done"
            log.warning("setup checklist: %s of %s could not be read: %s", key, network, exc)
            done, why = None, f"could not be read ({type(exc).__name__})"
        steps.append({"key": key, "required": required, "done": done, "why": why})
    return {"network": network, "steps": steps,
            "done": sum(1 for s in steps if s["done"] is True), "total": len(steps),
            "show": any(s["required"] and s["done"] is not True for s in steps)}

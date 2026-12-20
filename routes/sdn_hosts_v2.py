"""routes/sdn_hosts_v2.py — SDN › Apps, the Hosts found card (C2973; board "Hosts found",
docs/fidelity/sdn-hosts.md).

The card at rest is a read of the stored comparison (`modules/readers/hosts_found.py`). One
operation (modules/nsot/hosts_op.py): Add hosts to NetBox… (and, on a moved host, Update its
cable…) reads NetBox and the endpoint layer as a job and previews exactly what will be written;
a tick or a name changed draws the preview again for that choice; the confirm, bound to its hash
as a verified person, checks both sides again and writes NetBox as a job. The card is drawn in
place of itself (``#hosts-found``). Nothing is sent to a switch, a controller or a host.
"""

import logging

from flask import Blueprint, render_template, request

from routes.device_v2 import _strict

log = logging.getLogger(__name__)

bp = Blueprint("sdn_hosts_v2", __name__, url_prefix="/v2/sdn/hosts")


def _drawn(network: str, job: str = "", q: str = "", status: int = 200, said: str = ""):
    from modules.nsot import hosts_op

    h = hosts_op.card(network, job, q)
    return _strict(render_template("v2/_sdn_hosts.html", h=dict(h, said=said))), status


def _refused(network: str, words: str, status: int):
    from modules.readers import hosts_found

    h = {"state_card": "refused", "network": network, "error": words, "mac": "", "job": "",
         "home": hosts_found.home(network)}
    return _strict(render_template("v2/_sdn_hosts.html", h=h)), status


def _network() -> tuple:
    from routes.list_param import submitted_list

    return submitted_list(request)


@bp.route("", methods=["GET"])
def card():
    """The card at rest, its groups narrowed by ``q``; or, given a ``job``, that preview's or
    write's card as it stands, read again when it moves. A read of Mercury's own stores."""
    from modules.nsot import listref
    from routes.list_param import named_list

    network = named_list(request) or listref.active().name
    return _drawn(network, (request.args.get("job") or "").strip(),
                  (request.args.get("q") or "").strip()[:80])


@bp.route("/preview", methods=["POST"])
def preview():
    """Add hosts to NetBox…, or Update its cable… for the moved host ``mac`` names: both sides
    read now, as a job; the card answers at once, busy. Writes nothing to NetBox."""
    from modules import endpoints, identity
    from modules.nsot import hosts_op

    network, refused = _network()
    if refused:
        return _refused(network, refused, 400)
    asked = (request.form.get("mac") or "").strip()
    mac = endpoints.mac_of(asked) if asked else ""
    if asked and not mac:
        return _refused(network, f"{asked[:40]!r} is not a MAC address", 400)
    return _drawn(network, hosts_op.start_preview(network, identity.request_actor(), mac),
                  status=202)


def _picks() -> dict:
    """The preview's table as a person left it: ``{mac: {"name", "on"}}``."""
    on = set(request.form.getlist("on"))
    return {mac: {"name": name.strip()[:80], "on": mac in on} for mac, name in
            zip(request.form.getlist("mac"), request.form.getlist("name"))}


@bp.route("/choose", methods=["POST"])
def choose():
    """The preview drawn again for the ticks and names posted, with their own hash. NetBox is
    not read, and nothing is written to it."""
    from modules.netbox_ops import Refused
    from modules.nsot import hosts_op

    network, refused = _network()
    if refused:
        return _refused(network, refused, 400)
    job = (request.form.get("job") or "").strip()
    try:
        hosts_op.choose(job, _picks())
    except Refused as exc:
        return _refused(network, exc.payload["error"], exc.status)
    return _drawn(network, job)


@bp.route("/confirm", methods=["POST"])
def confirm():
    """Write the previewed hosts, or the moved cable, as the verified person, bound to the hash
    the page drew; a job. The card answers at once, busy, and draws each host's result."""
    from modules import identity
    from modules.netbox_ops import Refused
    from modules.nsot import hosts_op

    network, refused = _network()
    if refused:
        return _refused(network, refused, 400)
    job = (request.form.get("job") or "").strip()
    try:
        hosts_op.start_confirm(job, (request.form.get("hash") or "").strip(),
                               bool(request.form.get("permit_writes")), identity.request_actor())
    except Refused as exc:
        if hosts_op.card(network, job)["state_card"] != "previewed":
            return _refused(network, exc.payload["error"], exc.status)
        return _drawn(network, job, status=exc.status, said=exc.payload["error"])
    return _drawn(network, job, status=202)

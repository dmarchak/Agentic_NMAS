"""nsot/credential_rotation.py

Rotate a device's login credential to a device-generated type-9 secret.

See ``docs/NSOT_SET_CREDENTIAL_PLAN.md`` for the whole design. The two things
that shape this module:

**It is not a template deploy.** The program contains a live secret that the
deploy contract would record in its result, its audit row and its log;
``assert_no_mask()`` correctly refuses masked content on that path; and the
program is generated at apply time rather than derived from committed intent.
So the operator confirms an *operation fingerprint* — every property except the
random value — and the tool guarantees that value was freshly generated and
never recorded.

**Rotation failure and persistence failure are different events.** Once the
device has accepted the new password and it has been verified and committed,
the rotation has *happened*. A later failure to get it into a startup file
does not un-happen it — and reverting the device at
that point would be destroying a completed change to fix a bookkeeping problem.
Only :data:`VERIFY` failing reverts.

**A verdict about the device requires having asked the device.** A failure
local to this process — a bad decrypt, a missing import — is not evidence
about anything on the network, so it is classified separately
(``attempted: False``), retried while the held session is still open, and, if
it persists, reported as :data:`REVERTED_UNPROVEN` rather than as a lockout.
The first hardware run got this wrong and printed its most alarming message
from code that never opened a socket.
"""

import logging
import re
import secrets
import string
import time
from modules import filestore

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Password generation
# ---------------------------------------------------------------------------

#: 79 characters. Every exclusion has a reason; see the plan's §1 table.
#:
#: ``?`` is the IOS help key mid-command. Space is the token separator, and
#: excluding it disposes of the leading/trailing-space question entirely.
#: ``" ' \\ ` |`` are quoting, escaping and the CLI filter operator.
#:
#: ``[ ] < > ( )`` are excluded because of **our own redactor**:
#: ``redact._VALUE`` refuses to capture a token beginning with one (for ``<``,
#: a whole ``<…>`` token, C4724), so a password starting with ``[`` would not
#: be positionally masked in a log. A
#: defensive measure added elsewhere constrains the generator here, which is
#: the kind of interaction that stays invisible until it is in a log file.
#: ``:`` is EXCLUDED because it was Oxidized's router.db field delimiter
#: (Oxidized and its router.db left in Phase 3 step 2b, 2026-10-08, and
#: nothing reads that file now; the set was left as it stood; C586).
#: The helper refused a colon rather than corrupting the file, so the failure
#: was safe — but it landed AFTER the device had been rotated and committed,
#: leaving the credential live and the boot copy behind. With 32 characters
#: drawn from this set, P(at least one colon) was 1 - (78/79)**32 = 0.335:
#: roughly one rotation in three would have stranded a device that way. r2's
#: password happened not to contain one.
#:
#: Not escaped: Oxidized's csv source splits on a bare regexp (`/:/`) with no
#: escape handling, so there is nothing to escape it *to*. Verified in
#: oxidized-0.37.0's sshbase/csv source, not assumed.
CHARSET = (string.ascii_letters + string.digits + "-_.+=@#%^&*,;~$!")

LENGTH = 32

#: States. Named rather than booleans because "did it work" has six answers.
#: The sixth was added after the first hardware run: a verdict about the
#: device may only be reported when the device was actually asked.
ROTATED_PERSISTED = "rotated_and_persisted"
#: Rotated and committed; persistence has NOT BEEN ATTEMPTED yet. This is the
#: state between the commit and the first persistence stage.
#:
#: It exists because :data:`ROTATED_UNVERIFIED` used to mean both this and
#: "persistence ran and failed", and one string cannot carry two states. The
#: end-of-rotation summary therefore printed the FAILURE wording — "FAILED at
#: the persistence chain. Nothing is retrying ... fix the cause" — before
#: persistence had started, on a run that then succeeded. Telling an operator
#: to abandon a run that is about to work is worse than saying nothing.
ROTATED_PENDING_PERSIST = "rotated_persistence_not_attempted"
#: Persistence was ATTEMPTED and did not complete.
ROTATED_UNVERIFIED = "rotated_persistence_unverified"
#: The DEVICE holds the new password and the tool's record of it did not
#: complete (2026-09-27, found by the half-completion survey). rotate() used
#: to set ROTATED_PENDING_PERSIST ("rotated and committed") whatever `_commit`
#: answered, and then DELETE the staging copy: when the credential store's
#: write was the step that failed, the device held a password recorded
#: nowhere, and the message said "live and recorded". The staging copy is
#: kept now, and this state says so first.
ROTATED_NOT_RECORDED = "rotated_not_recorded"
REVERTED = "reverted"
REVERT_FAILED = "revert_failed"
#: Reverted, and the proof could not RUN — a local fault, not a device verdict.
#: Distinct from REVERT_FAILED, which means the device was asked and refused.
#: The distinction exists because the first hardware run produced "MAY BE
#: LOCKED OUT" from code that never opened a socket.
REVERTED_UNPROVEN = "reverted_proof_inconclusive"
NOT_STARTED = "failed_before_any_change"

#: Every state a ROTATION's own rows carry (rotate, its persistence chain, recover). Only a
#: run that rotated, or set out to, may write one.
ROTATION_STATES = (ROTATED_PERSISTED, ROTATED_PENDING_PERSIST, ROTATED_UNVERIFIED,
                   ROTATED_NOT_RECORDED, REVERTED, REVERT_FAILED, REVERTED_UNPROVEN, NOT_STARTED)

#: The DEVICE'S OWN SAVE's states (C362, the operator, 2026-10-03: a persist from r2's page
#: read in History as "rotated and persisted", a rotation that never happened). The save
#: (`onboard._record_native_persist`: the device page's Persist, `nmas-persist-native`,
#: adopt, onboarding's save after its rotation) shares the rotation record, so job health
#: reads one row per device, and records the read-back's OWN answer, never a rotation's.
#: Saved, and the startup config read back carrying every credential line the running one holds.
SAVE_PERSISTED = "persisted"
#: Saved, and the startup config read back WITHOUT a credential line the running one holds.
SAVE_NOT_PERSISTED = "saved_not_persisted"
#: The save or its read-back could not run, or could not judge: nothing is known of the
#: device from it, so a reader keeps the last answer it had (a failed read keeps the last
#: good value).
SAVE_UNVERIFIED = "save_unverified"
SAVE_STATES = (SAVE_PERSISTED, SAVE_NOT_PERSISTED, SAVE_UNVERIFIED)

#: Passed as *confirmed_fingerprint* by a caller with **no separate plan
#: step**, so there is no window between a plan and an apply to protect.
#:
#: The fingerprint check exists because `plan()` shows an operator a program
#: and `rotate()` must refuse if the device or the plan moved in between.
#: Onboarding's phase 2 is one click running seven steps atomically: the
#: preflight it would rotate against is the one it just computed, and
#: comparing a hash to itself protects nothing.
#:
#: **Explicit, and recorded as a step**, so a reader of the result sees that
#: the comparison was skipped and why. A silently skipped check is what the
#: fingerprint was added to stop.
SELF_CONFIRMED = "self-confirmed:no-separate-plan-step"

#: The only step whose failure reverts the device.
VERIFY = "verify_new_credential"


class RotationRefused(Exception):
    """Refused before anything reached the device."""


#: Where the root-owned Oxidized helper is installed, and where its source of truth is. Nothing
#: runs it since Phase 3; `host_helpers` still names the installed copy until the operator's
#: host steps remove it (docs/NSOT_PHASE3_RETIRE_OXIDIZED.md, section 5).
HELPER_INSTALLED = "/usr/local/sbin/nmas-oxidized-cred"
HELPER_SOURCE_REL = "scripts/nmas-oxidized-cred"


def generate_password(hostname: str = "device", length: int = LENGTH) -> str:
    """A fresh random password. ``secrets``, never ``random``.

    Validated through the same guards the deploy path uses, so the guard
    decides rather than this function's author.

    The retry catches **only** the guards' own rejections. A first version
    caught ``Exception``, which swallowed a ``TypeError`` from calling
    ``assert_printable`` with the wrong arity and retried it a hundred times —
    reporting "the charset and the guards disagree" when the truth was "this
    function calls the guard incorrectly". A broad except around a validation
    call converts a programming error into a confident, wrong diagnosis.
    """
    from modules.nsot.deploy import UnsendableCommand, assert_sendable
    from modules.nsot.hostvars import NonPrintableContent, assert_printable

    rejected = 0
    for _ in range(100):
        candidate = "".join(secrets.choice(CHARSET) for _ in range(length))
        if candidate != candidate.strip():
            rejected += 1
            continue
        try:
            assert_sendable([rotation_command("x", 15, candidate)])
            assert_printable(candidate, hostname)
        except (UnsendableCommand, NonPrintableContent):
            rejected += 1
            continue
        return candidate
    raise RotationRefused(
        f"could not generate a password the send guards accept after 100 "
        f"attempts ({rejected} rejected) — the charset and the guards "
        "disagree, which is a bug in one of them")


#: IOS-XE prompts before deleting a username. Measured verbatim on r2:
#: "This operation will remove all username related configurations with same
#: name.Do you want to continue? [confirm]" (the missing space is the
#: device's). An unanswered prompt leaves the session mid-dialogue, which is
#: how the first probe run desynced.
CONFIRM_PROMPT = r"\[confirm\]|\[yes/no\]"


def entry_kind(line: str) -> str:
    """Does this ``username`` line hold a ``secret`` or a ``password``?

    The answer decides the whole program, because the device's refusal is
    asymmetric: measured on IOS-XE 17.06 a secret over a PASSWORD entry is
    refused, and measured on vIOS-L2 15.2 a secret over a SECRET entry
    replaces cleanly with no complaint at all.

    Returns ``""`` when it cannot tell, which callers must treat as "assume
    the worst and send the two-command form".
    """
    parts = (line or "").split()
    if parts[:1] != ["username"]:
        return ""
    for keyword in ("secret", "password"):
        if keyword in parts:
            return keyword
    return ""


def rotation_commands(username: str, privilege, password: str,
                      current_kind: str = "") -> list[str]:
    """The program sent to the device. One command or two, per MEASUREMENT.

    The original one-liner could never have worked on any device in this
    fleet. Measured on r2 (IOS-XE 17.06.01a), pushing a secret at a username
    that already has a ``password`` entry is refused::

        ERROR: Can not have both a user password and a user secret.
        Please choose one or the other.

    The command is well-formed, so there is no ``% Invalid input``; the device
    declines it on semantic grounds and keeps the old line. Every device in
    this fleet carries ``password 0 <x>``, so every one of them would have
    refused. r2 was not unlucky.

    ``secret 0`` without ``algorithm-type`` is refused identically, which is
    what rules out the keyword as the cause rather than the coexistence.

    Measured on vIOS-L2 15.2, where the account already holds a ``secret 5``,
    the same push is accepted silently and replaces it: the config becomes
    ``secret 9``, the new password authenticates and the old one stops. So the
    deletion is required by the PASSWORD case and by nothing else, and sending
    it anyway would delete and recreate an account for no reason.

    When the existing entry IS a password, it must go first. Two ways were
    measured, and the choice between them is about the failure window, not
    elegance:

    ``no username`` then set          the account is briefly ABSENT -> logins
                                      fail. **Chosen.**
    ``nopassword`` then set           the account is briefly PASSWORDLESS ->
                                      at privilege 15, an open door.

    Both commands go in one ``send_config_set`` so the window is one round
    trip, and the held original session is what recovers from a failure
    between them — it stays authenticated, because IOS does not drop
    established sessions when a username is removed.
    """
    priv = f" privilege {privilege}" if privilege not in (None, "") else ""
    setter = (f"username {username}{priv} "
              f"algorithm-type scrypt secret {password}")

    # A secret over a SECRET is accepted, so the deletion is not merely
    # unnecessary — it is harmful. It opens a window in which the account does
    # not exist and raises a [confirm] prompt, both for nothing.
    if current_kind == "secret":
        return [setter]

    # A secret over a PASSWORD is refused, and an unknown kind is treated as a
    # password: the two-command form works in BOTH states (measured on IOS-XE
    # 17.06 and vIOS-L2 15.2), so it is the safe answer when we cannot tell.
    return [f"no username {username}", setter]


def rotation_command(username: str, privilege, password: str) -> str:
    """The credential-setting line alone, for fingerprinting and display.

    Deliberately NOT what is sent — :func:`rotation_commands` is. Kept
    separate because the fingerprint the operator confirms should describe the
    credential being set, and prefixing it with a deletion would change every
    stored fingerprint without changing what is being asked for.
    """
    priv = f" privilege {privilege}" if privilege not in (None, "") else ""
    return f"username {username}{priv} algorithm-type scrypt secret {password}"


def masked_commands(username: str, privilege, current_kind: str = "") -> list[str]:
    """Exactly what the operator confirms — the program chosen for THIS device."""
    return rotation_commands(username, privilege, "<generated>", current_kind)


def revert_commands(username: str, original_line: str,
                    current_kind: str = "secret") -> list[str]:
    """Putting *original_line* back, conditional for the same reason.

    After a rotation the account holds a ``secret``. Restoring a line that
    sets a ``password`` hits the refusal mirrored, so it needs the deletion
    first. Restoring a line that sets a ``secret`` — which is every switch,
    whose original is a pasted ``secret 5 $1$…`` hash — does not.

    Both forms were measured restoring a type-5 hash over a type-9 secret on
    vIOS-L2: the line comes back byte-identical and the old password
    authenticates again. Restoring a pasted hash is a different operation from
    typing a plaintext password, and it is the stage 2 lockout defence, so it
    was measured rather than assumed.
    """
    if entry_kind(original_line) == "secret" and current_kind == "secret":
        return [original_line]
    return [f"no username {username}", original_line]


def masked_command(username: str, privilege) -> str:
    """What the plan, the result, the audit row and every log line show."""
    return rotation_command(username, privilege, "<generated>")


def normalize_user_line(line: str) -> str:
    """The username line reduced to the facts a confirmation should bind.

    Whitespace is collapsed and the line is stripped, so a device that renders
    the same configuration with different spacing does not read as a change.
    Nothing else is touched: the secret token IS the fact being confirmed, and
    normalising it away would let the credential change under a confirmation
    that still matched.
    """
    return " ".join((line or "").split())


def fingerprint_for(pre: dict) -> str:
    """THE fingerprint for a preflight result. One function, both callers.

    `plan()` and `rotate()` each built this themselves, and when `entry_kind`
    was added to the inputs only `plan()` was updated. `rotate()` went on
    computing without it, so the two could never agree and every confirmation
    on the new code path was refused — safely, and permanently. The default
    value on the new parameter is what made that possible: a caller that
    omitted a now-required input still ran, and silently produced a different
    hash.

    Two callers computing the same hash from the same data is a rule that can
    be broken. One function is a rule that cannot.
    """
    return operation_fingerprint(
        device_identity=pre.get("identity", ""),
        username=pre.get("username", ""),
        privilege=pre.get("privilege", ""),
        entry_kind=pre.get("entry_kind", ""),
        user_line=pre.get("original_line") or pre.get("current_line") or "")


def operation_fingerprint(*, device_identity: str, username: str,
                          privilege, entry_kind: str, user_line: str) -> str:
    """What the operator confirms: every property except the random value.

    Deliberately excludes the password — they cannot confirm bytes they are not
    allowed to see. It binds the device, the user, the privilege, the algorithm,
    the charset and length, so a confirmation cannot be replayed against a
    different device.

    **Every parameter is required.** Giving one a default is what let
    ``rotate()`` omit ``entry_kind`` and compute a hash that could never match
    the plan's.

    What it binds about the device's state is the **normalized username
    line** and the **entry kind** — the two facts the program actually depends
    on — and not a hash of the whole captured config. A whole-config hash
    changes for reasons that have nothing to do with this operation: a
    re-saved golden, a timestamp line, an NTP clock-period drift. Binding it
    made the confirmation refuse changes it had no business refusing, which is
    safe and still wrong.

    The entry kind is bound because the program is conditional on it — one
    command over an existing secret, two over a password — so the commands are
    a pure function of the bound inputs only while it is one of them.
    """
    import hashlib
    import json

    payload = {
        "device": device_identity,
        "username": username,
        "privilege": str(privilege),
        "algorithm": "scrypt",
        "charset": hashlib.sha256(CHARSET.encode()).hexdigest()[:12],
        "length": LENGTH,
        "entry_kind": entry_kind,
        "user_line": hashlib.sha256(
            normalize_user_line(user_line).encode()).hexdigest()[:32],
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]


def persistence_failed(result: dict) -> bool:
    """Did persistence RUN and fail? Not "has it finished"."""
    return result.get("state") == ROTATED_UNVERIFIED


def rotation_succeeded(result: dict) -> bool:
    """Is the device rotated, whatever became of the persistence chain?"""
    return result.get("state") in (ROTATED_PENDING_PERSIST, ROTATED_NOT_RECORDED,
                                   ROTATED_UNVERIFIED, ROTATED_PERSISTED)


def _failed_stage(result: dict) -> str:
    """The persistence stage that failed, for a message that names it."""
    for stage in result.get("persistence") or []:
        if not stage.get("ok"):
            return f"{stage.get('name')} ({stage.get('error', 'no reason')})"[:120]
    return ""


#: Where the break-glass export is, by where the summary is read (C371: the browser's result
#: sent a person to a terminal command).
EXPORT_WORDS = {"cli": "(nmas-breakglass export)",
                "browser": "(Export the emergency access backup…, on this result and on Needs "
                           "attention)"}


def summarise(result: dict, *, where: str = "cli") -> str:
    """One honest sentence. The states are not interchangeable. A device that
    now holds a new credential also makes every emergency access backup exported
    before it stale (C182), and the message says so: a rotation never
    mentioned the record, so the recovery path decayed with nothing saying it.
    *where* names the export the reader can use: the command in a terminal, the
    browser's own export in a browser."""
    message = _summary(result, where)
    if result.get("state") in (ROTATED_PERSISTED, ROTATED_PENDING_PERSIST,
                               ROTATED_UNVERIFIED, ROTATED_NOT_RECORDED):
        message += (" The emergency access backup now holds its OLD credential: export it "
                    f"again {EXPORT_WORDS[where]}; job health names it until then.")
    return message


def _summary(result: dict, where: str = "cli") -> str:
    device = result.get("device", "the device")
    state = result.get("state")
    # C541: in a browser the job has ENDED, so nothing "runs next": persistence was not
    # attempted, and the words say what that leaves (a reload boots the old credential).
    if state == ROTATED_PENDING_PERSIST and where == "browser":
        return (f"{device}: ROTATED, verified and committed, and NOT PERSISTED: persistence was "
                "not attempted, so its startup config still holds the old credential and a "
                "reload would boot it. Persist it now.")
    # ROTATED_UNVERIFIED's remedy is the device's own save whatever stage a record names: since
    # C663 the persistence IS that save, and an older record's lab stage has no other remedy.
    return {
        ROTATED_PERSISTED: (
            f"{device}: rotated, verified, committed, and confirmed present in "
            "the startup config — survives redeploy."),
        # Rotated, persistence not yet attempted. Says what happens NEXT,
        # and nothing about failure — there is none to report yet.
        ROTATED_PENDING_PERSIST: (
            f"{device}: ROTATED, verified and committed. The new credential is "
            "live and recorded. Persistence to the startup config runs next."),
        # No "retrying": by the time this is printed the process has exited
        # and nothing is retrying. A terminal message that describes work
        # which is not happening is worse than no message — it tells the
        # operator to wait for an outcome that will never arrive.
        # THE DANGER FIRST (register B15). This began "ROTATED and
        # committed", the success words, and s1's operator read it as success
        # while the boot file held the exposed password. A message whose first
        # words are good news is read as good news.
        ROTATED_UNVERIFIED: (
            f"{device}: NOT SAFE TO REBOOT OR REDEPLOY. Its startup config does "
            "not hold the new password: persistence FAILED at "
            f"{_failed_stage(result) or 'device_startup_config'}. The device IS "
            "ROTATED and committed, the new credential is live and recorded, "
            "and it is NOT reverted for this. Nothing is retrying. A reload "
            "would boot the OLD password: fix the cause, then persist it again "
            "with its own save (Persist on its Device page, or "
            f"`scripts/nmas-persist-native {device} --list <its list>`)."),
        # THE DANGER FIRST, and the one certain copy named.
        ROTATED_NOT_RECORDED: (
            f"{device}: ROTATED ON THE DEVICE BUT NOT RECORDED. "
            f"{result.get('reason', '')}. The device now accepts ONLY the new "
            "password, and this tool may still hold the old one, so do NOT "
            "rotate again and do NOT reboot. The new password is kept, "
            f"encrypted, at {result.get('staged_at', 'the staging directory')}: "
            "record it from there (staged_plaintext() decrypts it), and only "
            "then remove that file."),
        REVERTED: (
            f"{device}: the new credential did not verify, so the original was "
            "restored and proven. The device is unchanged."),
        # Three ways to get here, all of them device-side: no original line
        # was captured, the revert push failed, or the device refused the
        # original afterwards. `reason` says which; the danger is the same.
        REVERT_FAILED: (
            f"{device}: the new credential did not verify and the revert did "
            f"not succeed — {result.get('reason', 'no reason recorded')}. "
            "THE DEVICE MAY BE LOCKED OUT — recover on the serial console "
            "(see the plan's GAP 3)."),
        REVERTED_UNPROVEN: (
            f"{device}: the original credential was re-sent on the held "
            "session, but the proof could not RUN — a local fault, with no "
            "connection attempted. This is NOT evidence the device is "
            "unreachable. Check it directly before assuming anything."),
        NOT_STARTED: (
            f"{device}: refused before anything was sent. The device is "
            "untouched."),
    }.get(result.get("state"), f"{device}: unknown state")


# ---------------------------------------------------------------------------
# Device-facing steps
#
# Each is a module-level function so tests can replace one without a device.
# The sequence lives in `rotate()`; these are the seams it runs through.
# ---------------------------------------------------------------------------

STAGING_REL = ".nsot/staging/credential"


def stage_plaintext(repo: str, hostname: str, password: str) -> str:
    """Park the new password, encrypted, BEFORE anything is pushed.

    The crash window is between the device accepting the password and the
    credential store being written: for that interval the new credential exists
    only in this process, and a crash leaves a device nobody can log into.
    """
    import os

    from modules.config import open_secure
    from modules.secrets_store import encrypt_value

    directory = os.path.join(repo, STAGING_REL)
    filestore.make_dirs(directory, mode=0o700)
    path = os.path.join(directory, f"{hostname}.enc")
    # Owner-only from creation, never created loose and chmod-ed after (C333, C211).
    with open_secure(path, "w", encoding="utf-8") as fh:
        fh.write(encrypt_value(password))
    return path


def staged_plaintext(repo: str, hostname: str):
    """Recover a staged password after a crash, or ``None``."""
    import os

    from modules.secrets_store import decrypt_value

    path = os.path.join(repo, STAGING_REL, f"{hostname}.enc")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return decrypt_value(fh.read().strip())


def clear_staged(repo: str, hostname: str) -> None:
    import os

    path = os.path.join(repo, STAGING_REL, f"{hostname}.enc")
    if os.path.exists(path):
        os.remove(path)


def current_user_line(config_text: str, username: str) -> str:
    """The device's existing ``username`` line, verbatim — the revert target."""
    import re

    pattern = re.compile(rf"^username\s+{re.escape(username)}\s+.*$", re.M)
    match = pattern.search(config_text or "")
    return match.group(0) if match else ""


def captured_hash(config_text: str, username: str) -> str:
    """The stored secret the DEVICE produced, e.g. ``9 $9$…``."""
    import re

    line = current_user_line(config_text, username)
    match = re.search(r"\b(?:secret|password)\s+(\d+\s+\S+|\S+)\s*$", line)
    return match.group(1).strip() if match else ""


#: A value the device itself produced, by its type digit (IOS: 5 MD5, 8 PBKDF2, 9 scrypt, 7 the
#: reversible one): what is captured in place of a typed value. Type 0 is the typed text.
DEVICE_FORM = r"^[5789] \S+$"


def sent_account(sent, name: str) -> bool:
    """Whether *sent*, the lines a deploy sent to the device, holds *name*'s ``username`` line:
    matched by its first two words alone, never by its secret."""
    for line in sent or ():
        words = str(line).split()
        if len(words) >= 2 and words[0] == "username" and words[1] == name:
            return True
    return False


def capture_typed_secrets(list_name: str, hostname: str, host_vars: dict,
                          running: str, sent) -> list:
    """C2031: each ``users[]`` account of *host_vars* whose stored secret is a value a person
    typed (kind ``plaintext``), whose line this deploy sent (*sent*, the lines it sent to the
    device), and whose line in *running*, the device's configuration after a verified deploy,
    holds the device's own form of it: that form stored in its place (kind ``hash``), as a
    rotation stores the managed account's (`_commit`). Intent then renders the line the device
    holds, so the Intent check matches, and a later deploy changes nothing. A line the deploy
    did not send is not the device's form of the store's value, whatever it holds (C3428: a
    hand-made line for the account would be taken as its own). ``[{"account", "ref",
    "captured", "why"}]``; a value is never returned or logged."""
    import re

    from modules import credentials
    from modules.nsot.hostvars import read_account_profile, read_account_users

    out = []
    # A read-only account's entry (C2657) named from the store, as its render named it: its
    # value was the store's plaintext, sent as typed, so it is captured as a typed value is.
    for user in read_account_users(host_vars or {}).get("users") or []:
        name, ref = (user or {}).get("name"), (user or {}).get("secret_ref")
        if not name or not ref or str(name).startswith("<missing-secret:"):
            continue
        key = credentials.template_secret_key(list_name, hostname, ref)
        kind = credentials.template_secret_kind(key)
        if kind != "plaintext" and not (read_account_profile(ref) and not kind):
            continue
        if not sent_account(sent, name):
            out.append({"account": name, "ref": ref, "captured": False,
                        "why": ("this deploy sent no line for it, so the device's line was "
                                "not made from the stored value")})
            continue
        held = captured_hash(running, name)
        if not re.match(DEVICE_FORM, held or ""):
            out.append({"account": name, "ref": ref, "captured": False,
                        "why": ("the device holds no line for it" if not held else
                                "the device's line is not in a form it produced (type 5, 7, "
                                "8 or 9)")})
            continue
        credentials.set_template_secret(key, held, secret_kind="hash", list_name=list_name)
        log.info("credential capture: %s's %s secret on %s stored as the device's own form",
                 list_name, name, hostname)
        out.append({"account": name, "ref": ref, "captured": True, "why": ""})
    return out


def open_original_session(device: dict):
    """A DEDICATED authenticated session, held open across the rotation.

    Deliberately not the pooled connection: the pool is shared, may be evicted
    by another operation mid-rotation, and is the thing that must be dropped
    afterwards because it holds the old credential. This session exists solely
    so there is a guaranteed-authenticated channel to revert on.
    """
    from modules.connection import connection_params, open_ssh
    from modules.device import decrypt_field

    conn = open_ssh(connection_params(
        device,
        password=decrypt_field(device["password"]),
        secret=decrypt_field(device.get("secret", "") or device["password"])),
        owner="rotation:original_session")
    try:
        conn.enable()
        # Prove it, rather than trusting that connect() succeeding means usable.
        conn.send_command("show clock", read_timeout=30)
    except Exception:
        # Never returned, so nobody would close it (C97).
        conn.disconnect()
        raise
    return conn


#: A config with fewer top-level lines than this is not a device's
#: configuration, whatever produced it. A real IOS running-config here is
#: 300+ lines; the fragment that got committed was two.
MIN_CONFIG_LINES = 20


def capture_running_config(session, list_name: str) -> str:
    """The WHOLE running config, from the held session.

    Deliberately separate from the verify's read. The verify runs
    ``show running-config | include ^username`` — exactly right for proving a
    login and reading back one hash, and exactly wrong as a golden config.
    Sharing one read between "prove the credential" and "record the device"
    is what silently replaced two devices' goldens with a two-line fragment.
    """
    from modules.list_settings import value as list_value

    timeout = float(list_value(list_name, "nsot_config_read_timeout", 120))
    try:
        return session.send_command("show running-config",
                                    read_timeout=timeout) or ""
    except Exception as exc:                   # noqa: BLE001
        log.error("rotate: post-rotation capture failed: %s",
                  type(exc).__name__)
        return ""


def _current_golden(repo: str, hostname: str) -> str:
    """What the golden already holds, so a bad capture can leave it alone."""
    import os

    from modules.nsot import manifest as _m

    try:
        from modules.nsot.repo import committed_golden_for

        _identity, entry = _m.find_by_name(repo, hostname)
        return committed_golden_for(repo, entry)["text"] or ""   # C104
    except Exception:                          # noqa: BLE001
        pass
    return ""


def looks_like_a_full_config(text: str) -> bool:
    """Cheap guard against storing a fragment as a golden.

    Not a fidelity check — a fidelity check belongs to the round-trip work.
    This only answers "could this plausibly be a device's whole config", which
    is the question nobody asked before overwriting one.
    """
    lines = [l for l in (text or "").splitlines() if l.strip()]
    if len(lines) < MIN_CONFIG_LINES:
        return False
    top = [l for l in lines if l and not l.startswith((" ", "!"))]
    return len(top) >= 10


def push_rotation(session, commands) -> dict:
    """Send the program on the ALREADY-AUTHENTICATED original session.

    ``no username`` raises a ``[confirm]`` prompt on this image, and
    ``send_config_set`` has no way to answer one — it waits for a prompt that
    never comes, times out, and leaves the session mid-dialogue. So the
    commands are sent with timing-based reads and the prompt is answered
    explicitly.

    The refusal check is done here, against the WHOLE transcript, rather than
    delegated: this is the path that read "ERROR: Can not have both a user
    password and a user secret." as a successful push.
    """
    import re

    from modules.pipeline import IOS_ERROR_PATTERN

    if isinstance(commands, str):               # one line, older callers
        commands = [commands]

    transcript = ""
    session.config_mode()
    try:
        for command in commands:
            # Only THIS command's output may trigger an answer. Searching the
            # accumulated transcript re-matched the previous command's
            # [confirm] and sent a second, unasked-for Enter — harmless at a
            # config prompt, and exactly the kind of stray keystroke that gets
            # consumed as the answer to some later prompt.
            out = session.send_command_timing(
                command, strip_prompt=False, strip_command=False)
            transcript += out
            if re.search(CONFIRM_PROMPT, out, re.I):
                transcript += session.send_command_timing(
                    "\n", strip_prompt=False, strip_command=False)
    finally:
        try:
            session.exit_config_mode()
        except Exception:                       # noqa: BLE001
            pass

    refusal = re.search(IOS_ERROR_PATTERN, transcript)
    if refusal:
        line = next((l.strip() for l in transcript.splitlines()
                     if re.search(IOS_ERROR_PATTERN, l)), refusal.group(0))
        raise RotationRefused(f"the device refused the command: {line}"[:300])
    return {"ok": True, "output_len": len(transcript)}


#: Netmiko/paramiko failures that mean "the device answered and refused us".
#: Anything else that goes wrong before or around the socket is OUR fault, not
#: a verdict about the device.
#: Exception NAMES the device produced: it answered, or it could not be
#: reached. Either way the network was consulted, so the result is a verdict.
_AUTH_REFUSED = ("AuthenticationException", "NetmikoAuthenticationException",
                 "SSHException", "BadAuthenticationType",
                 "PasswordRequiredException")
_REACHABILITY = ("NetmikoTimeoutException", "NetMikoTimeoutException",
                 "socket.timeout", "TimeoutError", "ConnectionRefusedError",
                 "NoValidConnectionsError", "OSError", "gaierror")

#: Exception names that mean **the device authenticated us and said no**.
#:
#: A strict subset of :data:`_AUTH_REFUSED`, and the difference is the point.
#: ``SSHException`` is in that list because, for the ROTATION, anything after
#: a credential change that stops the session is the alarming case and must
#: count as attempted. But paramiko also raises ``SSHException`` for transport
#: problems — ``no matching key exchange method found`` among them — so it
#: cannot carry a verdict that the device *refused a credential*.
#:
#: Used by a credential CHECK, where the definitive outcome has to be earned:
#: "the device said no" is a claim, and everything not positively identified
#: as an authentication denial is "we did not establish anything".
#:
#: The rotation must NOT use this. Narrowing `attempted` there would suppress
#: a lockout warning for a device that went silent right after its credential
#: changed, which is the case the flag exists for.
AUTH_DENIED = ("NetmikoAuthenticationException", "AuthenticationException",
               "BadAuthenticationType", "PasswordRequiredException")

#: Faults local to this process. `InvalidToken` is the r2 defect itself; the
#: rest are the ways a bug in this module presents. Identified POSITIVELY —
#: the quiet outcome must be earned, not fallen into.
_LOCAL_FAULT = ("InvalidToken", "TypeError", "NameError", "AttributeError",
                "ImportError", "ModuleNotFoundError", "KeyError", "IndexError",
                "ValueError", "UnsendableCommand", "NonPrintableContent")


def login_failure_kind(name: str, text: str) -> str:
    """``refused``, ``timeout`` or ``other`` for a login that failed (C726). paramiko raises the
    SAME AuthenticationException for a refused password ("Authentication failed.") and for a
    device too busy to answer in time ("Authentication timeout."), and netmiko appends that
    original text to its own NetmikoAuthenticationException: the text tells them apart. A
    timeout is no verdict about the password."""
    if "Authentication timeout" in text or name in (
            "NetmikoTimeoutException", "NetMikoTimeoutException", "socket.timeout",
            "TimeoutError"):
        return "timeout"
    if name in _AUTH_REFUSED:
        return "refused"
    return "other"


def classify_failure(name: str) -> dict:
    """Did the DEVICE produce this, or did this process?

    Both lists are positive. An unrecognised name resolves to ``attempted``
    — the alarming side — because the two ways to be wrong are not
    symmetrical: a false lockout warning wastes a console trip, while a false
    "local fault" leaves a possibly-unreachable device without one. The
    fallback is flagged so the message can say it was a fallback.
    """
    if name in _LOCAL_FAULT:
        return {"attempted": False, "recognised": True}
    if name in _AUTH_REFUSED or name in _REACHABILITY:
        return {"attempted": True, "recognised": True}
    return {"attempted": True, "recognised": False}


def enable_secret(device: dict) -> str:
    """The device's enable secret, decrypted — unchanged by this operation.

    Three cases, and the distinction matters because the goal is to be
    *identical* to every other connection in the app, not to be clever:

    - the row has no ``secret`` field at all -> ``None``, which
      :func:`connection_params` turns into "reuse the login password";
    - the field decrypts to an empty string -> ``""`` is returned **as is**,
      which is what ``stored_connection_params()`` passes. Measured on r2:
      this is the real case for this fleet;
    - it decrypts to a value -> that value.

    Every device here has no enable secret configured, so nothing challenges
    it — which is precisely why this has to match the normal path rather than
    be reasoned about.
    """
    from modules.device import decrypt_field

    stored = (device.get("secret") or "").strip()
    if not stored:
        return None
    try:
        return decrypt_field(stored)
    except Exception:                          # noqa: BLE001
        # Already plaintext, or unreadable. Falling back to the login password
        # is what happened before this function existed.
        return None


def verify_new_credential(device: dict, username: str, password: str, *,
                          secret: str = None) -> dict:
    """Log in **again, from scratch**, with a PLAINTEXT credential.

    A fresh TCP session and a fresh authentication. Not the pooled connection
    and not the original session — the original is already authenticated and
    would succeed whatever the device now believes about passwords.

    **The credential here is plaintext and stays plaintext.** The first version
    built a device dict and handed it to ``with_temp_connection()``, which
    Fernet-decrypts ``password``/``secret`` because every other caller passes a
    CSV row. A plaintext password is not a Fernet token, so it raised
    ``InvalidToken`` **before any socket was opened** — and the caller read that
    as "the device refused us". Connecting directly keeps the encrypted-at-rest
    convention where it belongs (the stored inventory) and out of a code path
    whose whole input is a value that has never been stored.

    ``secret`` is the device's **enable** secret, which this operation does
    not touch — it rotates the ``username`` line only. Passing the new login
    password here instead is wrong the moment a device has a separate enable
    secret, and it fails in the worst direction: ``enable()`` raises
    ``ValueError``, which reads as a local fault, so a rotation that actually
    worked would be reverted. No device in the fleet has one today, which is
    exactly why it would have gone unnoticed until one did.

    Returns ``attempted``: whether a connection to the device was actually
    made. Past the connect, it is always ``True`` **by construction** rather
    than by name lookup — we are logged in, so whatever failed next, the
    device answered. ``ok=False, attempted=False`` is **not a verdict about the device** —
    it is a local failure, and treating it as one produced the most alarming
    message this tool can emit from code that never contacted anything.
    """
    from modules.connection import open_ssh

    from modules.connection import connection_params

    # The SAME builder the pushing session used. If the verify negotiated
    # differently it would fail for a transport reason, be read as a device
    # verdict, and revert a rotation that worked.
    params = connection_params(dict(device, username=username),
                               password=password, secret=secret)
    conn = None
    try:
        # Only THIS may be a local fault. Classified by name, because a name
        # is all there is before a connection exists.
        try:
            conn = open_ssh(params, owner="rotation:verify_new_credential")
        except Exception as exc:              # noqa: BLE001
            name = type(exc).__name__
            verdict = classify_failure(name)
            kind = login_failure_kind(name, str(exc))
            # Into the app log, not only the caller (C726: a refusal at 00:44 was unexplained
            # because its words went to the process that ran it).
            log.warning("rotate: verify login to %s %s (%s): %s", device.get("hostname", "?"),
                        kind, name, " ".join(str(exc).split())[-160:])
            return {"ok": False, "attempted": verdict["attempted"],
                    "recognised": verdict["recognised"], "error_type": name,
                    "error": f"{name}: {exc}"[:200], "stage": "connect", "kind": kind}

        # Past here we are authenticated, so every failure is the device
        # answering — established by where we are, not by the exception's
        # name. netmiko's enable() raises ValueError, which the name table
        # reads as local; a login that succeeded is not a local fault.
        try:
            conn.enable()
            out = conn.send_command("show running-config | include ^username",
                                    read_timeout=60)
        except Exception as exc:              # noqa: BLE001
            name = type(exc).__name__
            return {"ok": False, "attempted": True, "recognised": True,
                    "error_type": name, "error": f"{name}: {exc}"[:200],
                    "stage": "after_login"}
    finally:
        if conn is not None:
            try:
                conn.disconnect()
            except Exception:                 # noqa: BLE001
                pass
    if not out:
        return {"ok": False, "attempted": True, "recognised": True,
                "error": "logged in but read nothing back",
                "stage": "after_login"}
    return {"ok": True, "attempted": True, "config": out, "stage": "after_login"}


#: Indirection so a retry test does not spend six real seconds sleeping.
_SLEEP = time.sleep

#: The wait before the one more proving login after a TIMEOUT (C726): about 2.5x the 12 s the
#: in-app verify of s1 took from open to close on 2026-10-13 00:59 UTC, with the fleet quiet.
VERIFY_TIMEOUT_RETRY_S = 30


def verify_with_retry(device: dict, username: str, password: str, *,
                      secret: str = None, attempts: int = 3, sleep=None) -> dict:
    """Verify, retrying only while the failure is LOCAL.

    An authentication refusal is a verdict and is returned immediately — there
    is nothing to retry. A local fault is not a verdict, and the held session
    is still open, so it costs nothing to try again rather than act on an
    inconclusive result.
    """
    sleep = sleep or _SLEEP
    last = {"ok": False, "attempted": False, "error": "not run"}
    timed_out_once = False
    for attempt in range(attempts):
        last = verify_new_credential(device, username, password,
                                     secret=secret)
        if (not last["ok"] and last.get("kind") == "timeout" and not timed_out_once):
            # A login that TIMED OUT is no verdict on the password (C726: a starved vIOS
            # under a fleet-wide stall): one more proving login after a short wait, before
            # the caller reverts. The held session is still open, so waiting costs nothing.
            timed_out_once = True
            log.warning("rotate: verify login timed out; one more try in %d s",
                        VERIFY_TIMEOUT_RETRY_S)
            sleep(VERIFY_TIMEOUT_RETRY_S)
            last = verify_new_credential(device, username, password, secret=secret)
            last = {**last, "retried_after_timeout": True}
        if last["ok"] or last.get("attempted"):
            return {**last, "tries": attempt + 1}
        log.warning("rotate: verify could not run (%s) — retrying %d/%d",
                    last.get("error_type", "?"), attempt + 1, attempts)
        if attempt + 1 < attempts:
            sleep(2 * (attempt + 1))
    return {**last, "tries": attempts}


# ---------------------------------------------------------------------------
# The operation
# ---------------------------------------------------------------------------

def preflight(list_name: str, hostname: str, *, device: dict = None,
              capture: str = "", account: str = "") -> dict:
    """Everything checked before a password is even generated.

    *device* and *capture* exist for the **onboarding** path, and they change
    only WHERE two facts come from — never the ordering below, which is the
    lockout defence.

    A device being onboarded has no `devices.csv` row: that is the pending
    model, and the row is written last, by promotion. So this looked the
    device up in the inventory and refused it, and `golden_config_present`
    checked for a file that onboarding deliberately does not write until
    after the RW community has been removed from the capture.

    Both checks were **proxies**. `device_in_inventory` stands for "we know
    this device's address and username"; `golden_config_present` stands for
    "we know what this device looks like". A caller holding the device dict
    and the capture in hand has better answers to both than the stores do,
    and handing them in is the same correction as every other proxy replaced
    in this stage.

    For an inventory device both arguments are omitted and every check runs
    exactly as before — pinned by a test that rotates one and compares.
    """
    import os

    from modules.config import get_list_data_dir
    from modules.device import load_saved_devices
    from modules.nsot import manifest as _m

    repo = os.path.join(get_list_data_dir(list_name), "config_repo")
    out = {"ok": False, "device": hostname, "repo": repo, "checks": []}

    def _check(name, ok, detail=""):
        out["checks"].append({"name": name, "ok": bool(ok), "detail": detail})
        return bool(ok)

    # The Oxidized helper's two checks (installed and matching; runs under sudo) went with the
    # persist chain's Oxidized stages (Phase 3 step 2, 2026-10-08): nothing a rotation does runs
    # the helper now, so its state cannot refuse one.

    if device is None:
        # THIS list's inventory (C496: the active list's was read, so Rotate on a device of
        # a network that is not active was refused "not in this list").
        csv_path = _csv_path_for(list_name)
        device = next((d for d in load_saved_devices(csv_path)
                       if d.get("hostname") == hostname), None)
        if not _check("device_in_inventory", device is not None,
                      "" if device else f"{hostname} is not in this list"):
            return out
    else:
        # Named differently so a reader of the checks can tell which answer
        # was used. "device_in_inventory: ok" would be false here.
        _check("device_supplied_by_caller", True,
               "onboarding: the device is pending and has no inventory row")
    out["device_row"] = device
    out["mgmt_ip"] = device.get("ip", "")

    identity, entry = _m.find_by_name(repo, hostname)
    _check("identity_in_manifest", bool(identity),
           identity or "no manifest entry")
    out["identity"] = identity or ""

    from modules.inventory import is_stale
    _check("device_not_stale", not is_stale(device.get("ip", ""), list_name))

    config = capture
    if not config:
        # As COMMITTED (C104): the rotation's program is built from this, and
        # a working file nobody committed must not decide it.
        from modules.nsot.repo import committed_golden_for
        record = committed_golden_for(repo, entry)
        config = record["text"] or ""
        out["capture"] = config
        _check("golden_config_present", bool(config),
               f"saved config refused: {record['refused']}" if record["refused"] else "")
    else:
        out["capture"] = config
        _check("capture_supplied_by_caller", True,
               "onboarding: the capture is in hand and no saved config is written "
               "until the RW community has been removed from it")

    # *account*: another account the device holds, rotated in its place (C3427: the
    # read-only account's new password); the deploy account's login still reads and holds.
    username = account or device.get("username", "")
    out["username"] = username
    line = current_user_line(config, username)
    out["current_line"] = line
    _check("current_user_line_found", bool(line),
           line and "found" or f"no 'username {username}' line in the capture")

    # THE LIVE READ LIVES HERE, not in plan().
    #
    # `rotate()` calls preflight() itself rather than reusing plan()'s result,
    # so anything computed only in plan() is invisible to the thing that
    # actually sends commands. The program is conditional on the entry kind,
    # which means the kind has to be established where both paths can see it.
    live = live_user_line(device, username)
    out["live_read_ok"] = live["ok"]
    out["live_line"] = live["line"]
    out["entry_kind"] = live["kind"]
    if live["ok"]:
        # Restoring the line the DEVICE has, not the one the golden stored. A
        # revert re-sends this verbatim, and for a switch it is a hash: a
        # stale golden would restore a credential nobody holds.
        out["original_line"] = live["line"]
        if entry_kind(line) != live["kind"]:
            out["discrepancy"] = (
                f"the saved config records a '{entry_kind(line) or 'unknown'}' entry, "
                f"the device has a '{live['kind']}' one — the DEVICE decides "
                f"the program, and this device's saved config is stale")
        else:
            out["discrepancy"] = ""
    else:
        out["original_line"] = line
        out["discrepancy"] = (
            f"the device could not be read ({live.get('error', '')}) — falling "
            f"back to the two-command form, which is correct in either state")
    _check("live_user_line_read", live["ok"], live.get("error", live["kind"]))

    out["privilege"] = ""
    if line:
        import re
        m = re.search(r"privilege\s+(\d+)", line)
        out["privilege"] = m.group(1) if m else ""
        # A FACT about the current form, shown on the confirm screen. It is
        # NOT a refusal. It used to be (`not_already_type_9`), which stopped
        # re-running the password -> type-9 MIGRATION and also stopped every
        # ROTATION: after Stage 2 every device holds `secret 9`, so the path
        # that retires an exposed credential worked exactly once per device.
        # Found 2026-09-26 while s1's password was exposed (register B13). A
        # rotation changes a credential that is already in the right form;
        # `rotation_commands()` sends the one-command program for it, measured
        # on vIOS-L2 15.2 (a secret over a secret replaces cleanly).
        # CLAUDE.md, "a gate keyed on something that moves for reasons
        # unrelated to what it protects", fourth instance.
        out["already_hashed"] = bool(
            re.search(r"\bsecret\s+9\s", line))

    out["ok"] = all(c["ok"] for c in out["checks"])
    return out


def live_user_line(device: dict, username: str) -> dict:
    """Read this device's CURRENT ``username`` line, from the device.

    The golden is a stored capture, and the program now depends on whether the
    account holds a secret or a password — a fact about the device now, not
    about the last time it was captured. A stale golden would pick the wrong
    program, and on the password path the wrong program is the one that gets
    silently refused.
    """
    from modules.connection import open_ssh

    from modules.connection import connection_params
    from modules.device import decrypt_field

    try:
        password = decrypt_field(device.get("password", ""))
    except Exception:                          # noqa: BLE001
        password = device.get("password", "")

    conn = None
    try:
        conn = open_ssh(connection_params(
            device, password=password, secret=enable_secret(device)),
            owner="rotation:live_user_line")
        conn.enable()
        out = conn.send_command(
            f"show running-config | include ^username {username}",
            read_timeout=60) or ""
    except Exception as exc:                   # noqa: BLE001
        return {"ok": False, "line": "", "kind": "",
                "error": f"{type(exc).__name__}: {exc}"[:160]}
    finally:
        if conn is not None:
            try:
                conn.disconnect()
            except Exception:                  # noqa: BLE001
                pass

    line = users_line(out, username)
    if line:
        return {"ok": True, "line": line, "kind": entry_kind(line)}
    return {"ok": False, "line": "", "kind": "",
            "error": f"no 'username {username}' line on the device"}


def users_line(output: str, username: str) -> str:
    """PURE: the line for exactly *username*, or "".

    A whole-word match. `startswith("username admin")` is also true of
    `username admin2 …`, and `include ^username admin` returns both lines, so
    the prefix form could read ANOTHER account's line and pick the rotation
    program for its form (found by the device-text sweep, 2026-09-27; the
    fleet holds one account, so it was latent here).
    """
    for raw in (output or "").splitlines():
        fields = raw.split()
        if fields[:2] == ["username", username]:
            return raw.strip()
    return ""


def platform_of(list_name: str, hostname: str) -> str:
    """This device's config dialect, from THIS list's inventory.

    Takes the list rather than reading the active one: a function handed a
    list name must not go and ask which list is currently selected. That is
    the same correction as `PipelineContext.list_name` and `_devices_of()`.
    """
    from modules.device import load_saved_devices
    from modules.nsot.platform import platform_for_device

    for device in load_saved_devices(_csv_path_for(list_name)):
        if device.get("hostname") == hostname:
            return platform_for_device(device)
    return ""


def plan(list_name: str, hostname: str, *, account: str = "") -> dict:
    """What the operator is shown, and the fingerprint they confirm. *account*: another
    account's line, rotated in the login's place (C3427, `preflight`)."""
    pre = preflight(list_name, hostname, account=account)
    if not pre["ok"]:
        return {"ok": False, "preflight": pre,
                "error": "; ".join(c["detail"] or c["name"]
                                   for c in pre["checks"] if not c["ok"])}

    import hashlib
    # Shown, not bound. It identifies the stored capture the plan was read
    # against, which is useful context; the confirmation binds the username
    # line and the entry kind instead.
    capture_hash = hashlib.sha256(pre["capture"].encode()).hexdigest()[:16]

    # preflight() did the live read; plan only surfaces it.
    kind = pre.get("entry_kind", "")
    disagreement = pre.get("discrepancy", "")

    fingerprint = fingerprint_for(pre)

    return {
        "ok": True, "device": hostname, "mgmt_ip": pre["mgmt_ip"],
        "username": pre["username"], "privilege": pre["privilege"],
        # Carried, not re-derived later. persist()'s applicability check needs
        # it, and a second lookup is a second chance to read a different list.
        "platform": platform_of(list_name, hostname),
        "current_form": _mask_line(pre["current_line"]),
        # The WHOLE program, masked — not just the credential line. The
        # program became two commands when the device turned out to refuse a
        # secret over an existing password entry, and `new_form` kept showing
        # only the second one. An operator would have confirmed a one-line
        # change while the line that DELETES the account went unshown, which
        # is the opposite of "what you confirm is what is sent".
        #
        # Not a fingerprint change: both commands are a pure function of
        # username and privilege, and the fingerprint already binds those.
        "new_program": masked_commands(pre["username"], pre["privilege"], kind),
        "entry_kind": kind,
        "live_read_ok": pre.get("live_read_ok", False),
        "discrepancy": disagreement,
        "new_form": masked_command(pre["username"], pre["privilege"]),
        "capture_hash": capture_hash, "fingerprint": fingerprint,
        "length": LENGTH, "charset_size": len(CHARSET),
        "consumers": consumer_report(hostname, pre["mgmt_ip"], list_name),
        "preflight": pre,
    }


def _mask_line(line: str) -> str:
    from modules import redact
    return redact.redact_positional(line) if line else ""


import os                                    # noqa: E402  (used below)


def consumer_report(hostname: str, mgmt_ip: str, list_name: str = "") -> list:
    """Who else logs in as this account. See the plan's GAP 1.

    A consumer DECLARED retired (`yang_push_script` in
    `settings_not_applicable`, register C31) is not listed: it is not a
    consumer any more, and warning that a rotation "may break" it would be a
    warning about nothing. The declaration itself is visible in job health.
    """
    from modules.settings_schema import not_applicable

    rows = [
        {"name": "Mercury", "where": ("this device's own login on Credentials"
                                      if _inventory_is_netbox(list_name) else
                                      "devices.csv (this device's row)"),
         # C892: what the code does, no more: the rotation holds the device, a background
         # read asks no held device, and each read loads the device's row afresh; a read
         # that began just before the hold can still try the old password once.
         "action": ("updated automatically; background reads skip the device while the "
                    "rotation holds it, and a read already under way when it began may try "
                    "the old password once")},
    ]
    if "yang_push_script" not in not_applicable():
        rows.append(_yang_push_consumer(mgmt_ip))
    return rows


def _yang_push_consumer(mgmt_ip: str) -> dict:
    """Does the NETCONF script's hardcoded credential target THIS device?

    It holds a literal password, so this tool cannot update it — that much was
    always reported. What was not reported is *which* device it points at, and
    that is the difference between a generic caveat and a consequence: the
    script takes a host argument but falls back to a default, and rotating
    that default's credential stops the no-argument invocation working.

    The address is read out of the file rather than written here — partly
    because it can change, and partly because an IPv4 literal in this package
    fails `test_no_ip_literals`.

    **A gap, recorded as the design if a yang-push consumer ever returns**
    (register C31): this never asks whether the literal is the device's
    CURRENT credential. On 2026-09-26 it was `admin`, the image's factory
    default, which no device had accepted for four days, so "may break"
    implied a script that worked. The third state is *holds a credential this
    device does not have: already not working*, decided by comparing values
    in memory and never printing them. The script was retired instead, so
    there is nothing for it to check today.
    """
    import re

    from modules.settings_schema import get_setting

    generic = {"name": "yang-push-sub.py",
               "where": "hardcoded literal (set yang_push_script to check)",
               "action": "NOT updated — may break"}
    path = get_setting("yang_push_script", "")
    if not path or not os.path.exists(path):
        return generic
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        return generic

    line_no = next((i for i, line in enumerate(text.splitlines(), 1)
                    if "password" in line and "=" in line), 0)
    default = re.search(r"""HOST\s*=.*?["'](\d{1,3}(?:\.\d{1,3}){3})["']""",
                        text)
    where = f"hardcoded literal, line {line_no or '?'}"
    if default and default.group(1) == mgmt_ip:
        return {"name": "yang-push-sub.py", "where": where,
                "action": "NOT updated — THIS DEVICE IS ITS DEFAULT TARGET; "
                          "running it with no argument will fail after this"}
    return {"name": "yang-push-sub.py", "where": where,
            "action": "NOT updated — its default target is another device"}


def _rotate(list_name: str, hostname: str, *, confirmed_fingerprint: str,
           actor: str = "", actor_kind: str = "", device: dict = None,
           capture: str = "", record: str = "csv", source: str = "rotation",
           account: dict = None) -> dict:
    """Rotate one device. Returns one of the five states. *source* is the commit's
    ``Source:`` slug (a scheduled rotation's is ``scheduled_rotation``, C724).

    *account* (C3427): ``{"username", "password", "ref"}``, another account the device holds,
    given its new password rather than one generated here (the read-only account's, the same
    on every device of its profile). The order below is the same; only the password's source
    and what `_commit` records differ: the device's own form under *ref*, never its login.

    The ordering is the lockout defence, and every line of it is load-bearing:

    * the **original session stays open** from before the push until after the
      new credential is proven, because it is the only session guaranteed to
      be authenticated whatever the device now believes;
    * the verify runs on a **fresh** connection, because the original would
      succeed regardless;
    * **only** a verify failure reverts. Everything after the commit is
      bookkeeping, and reverting a device to fix bookkeeping destroys a
      completed change.
    """
    import os

    result = {"device": hostname, "state": NOT_STARTED, "steps": [],
              "actor": actor, "actor_kind": actor_kind}

    from modules.nsot import device_ops

    def _step(name, ok, detail=""):
        result["steps"].append({"name": name, "ok": bool(ok), "detail": detail})
        device_ops.note(name)          # progress on the held device (C98)
        return bool(ok)

    # ---- preflight ------------------------------------------------------
    # `device` / `capture` / `record` change only WHERE two facts come from
    # and where one is written. The ordering below is untouched: it is the
    # lockout defence, and every line of it is load-bearing.
    pre = preflight(list_name, hostname, device=device, capture=capture,
                    account=(account or {}).get("username", ""))
    # CARRIED OUT, ALWAYS. `failed_before_any_change` is the safety property
    # and covers every refusal here; the CHECK that refused is the finding.
    # A caller given only the state knows it stopped and not what to fix.
    result["preflight_checks"] = pre["checks"]
    if not pre["ok"]:
        refused = [c for c in pre["checks"] if not c["ok"]]
        _step("preflight", False,
              "; ".join(f"{c['name']}: {c['detail']}".rstrip(": ")
                        for c in refused))
        result["reason"] = ("preflight refused: "
                            + "; ".join(f"{c['name']}: {c['detail']}".rstrip(": ")
                                        for c in refused))
        return result
    _step("preflight", True)

    # Through `fingerprint_for()`, never a hash built here: two callers
    # computing one hash from one input is a rule that can be broken.
    expected = fingerprint_for(pre)
    if confirmed_fingerprint == SELF_CONFIRMED:
        # RECORDED, not skipped. A caller with no separate plan step has no
        # window between plan and apply, so there is nothing for the
        # comparison to protect — but a check that passes silently because
        # it was not run is what the fingerprint exists to stop, so the
        # result says which of the two happened.
        _step("confirmation", True,
              "self-confirmed: the caller has no separate plan step, so "
              "there is no window between plan and apply to protect")
    elif confirmed_fingerprint != expected:
        _step("confirmation", False, "the device or the plan changed since "
                                     "you confirmed")
        result["reason"] = ("the confirmation does not match this device's "
                            "current state — re-run the plan")
        return result
    else:
        # An `else`, not a trailing call: unconditional, it appended a
        # SECOND confirmation step on the self-confirmed path, so the one
        # result that had to say which branch ran said both.
        _step("confirmation", True)

    device, repo = pre["device_row"], pre["repo"]
    username, privilege = pre["username"], pre["privilege"]
    # The line the DEVICE has, falling back to the golden when it could not be
    # read. This is what a revert re-sends verbatim.
    original_line = pre.get("original_line") or pre["current_line"]

    # ---- generate, then stage BEFORE anything is pushed ------------------
    if account:
        password = account.get("password") or ""
        if not _step("given", bool(password), "the account's new password, held sealed"):
            result["reason"] = f"no new password is held for {username}"
            return result
    else:
        try:
            password = generate_password(hostname)
        except RotationRefused as exc:
            _step("generate", False, str(exc))
            result["reason"] = str(exc)
            return result
        _step("generate", True, f"{LENGTH} chars")

    stage_plaintext(repo, hostname, password)
    _step("stage", True, "encrypted, before the push")

    # Redaction must know the new value before ANY line mentioning it is
    # written — not at the next cache expiry.
    from modules.redact import invalidate_cache
    invalidate_cache()
    _step("invalidate_redaction_cache", True)

    # The kind the PLAN was confirmed against. The program is a pure function
    # of it, so it is bound into the fingerprint; re-deriving it from the held
    # session below is what stops a device that changed since the confirm from
    # receiving a program nobody saw.
    confirmed_kind = pre.get("entry_kind", "")
    commands = rotation_commands(username, privilege, password, confirmed_kind)
    for masked in masked_commands(username, privilege, confirmed_kind):
        log.info("rotate %s: sending %s", hostname, masked)

    # ---- the original session: opened, proven, and held open -------------
    try:
        session = open_original_session(device)
    except Exception as exc:                   # noqa: BLE001
        _step("original_session", False, f"{type(exc).__name__}: {exc}"[:140])
        clear_staged(repo, hostname)
        result["reason"] = ("could not hold an authenticated session open, so "
                            "there would be no way to revert — refused before "
                            "the push")
        return result
    _step("original_session", True, "open and proven")

    try:
        # ---- the device has the last word on which program is correct ----
        #
        # The plan read the entry kind live, and the operator confirmed a
        # program derived from it. If the device disagrees NOW, the right
        # answer is not to quietly send a different program: it is to stop,
        # because what was confirmed would no longer be what is sent.
        live_now = ""
        try:
            out = session.send_command(
                f"show running-config | include ^username {username}",
                read_timeout=60) or ""
            for line in out.splitlines():
                if line.strip().startswith(f"username {username}"):
                    live_now = entry_kind(line.strip())
                    break
        except Exception as exc:               # noqa: BLE001
            _step("recheck_entry_kind", False, f"{type(exc).__name__}"[:80])
        if live_now and live_now != confirmed_kind:
            _step("recheck_entry_kind", False,
                  f"confirmed against a '{confirmed_kind or 'unknown'}' entry, "
                  f"the device now has a '{live_now}' one")
            clear_staged(repo, hostname)
            result["state"] = NOT_STARTED
            result["reason"] = (
                f"the device's credential entry changed between the plan and "
                f"now ('{confirmed_kind or 'unknown'}' -> '{live_now}'), so the "
                f"program you confirmed is not the program that would be sent "
                f"— re-run the plan")
            return result
        if live_now:
            _step("recheck_entry_kind", True, f"still a '{live_now}' entry")

        # ---- push --------------------------------------------------------
        try:
            push_rotation(session, commands)
        except Exception as exc:               # noqa: BLE001
            _step("push", False, f"{type(exc).__name__}: {exc}"[:160])
            clear_staged(repo, hostname)
            result["reason"] = f"the device rejected the command: {exc}"[:200]
            result["state"] = NOT_STARTED
            return result
        _step("push", True)

        # ---- VERIFY: the only step whose failure reverts ------------------
        #
        # And only a failure the DEVICE produced. A local fault is retried
        # while the session is still open, because acting on an inconclusive
        # result is how a working device gets reverted — or reported lost.
        check = verify_with_retry(device, username, password,
                                  secret=enable_secret(device))
        if not check["ok"]:
            conclusive = check.get("attempted", False)
            _step(VERIFY, False,
                  f"{check.get('error','')}"
                  f"{'' if conclusive else '  [LOCAL FAULT — no connection made]'}")
            result["verify_attempted"] = conclusive
            return _revert(result, _step, session, device, username,
                           original_line, repo, hostname,
                           inconclusive=not conclusive)
        _step(VERIFY, True, f"fresh login with the new credential "
                            f"(tries={check.get('tries', 1)})")

        new_hash = captured_hash(check["config"], username)
        if not new_hash.startswith("9 "):
            _step("captured_type_9", False,
                  f"device stored {new_hash.split()[0] if new_hash else '?'}")
            return _revert(result, _step, session, device, username,
                           original_line, repo, hostname)
        _step("captured_type_9", True)
        # Carried so the persistence chain does not have to re-derive them.
        # Re-deriving the hash from a later capture would read the device
        # again, and the answer that matters is the one the verify saw.
        result["captured_kind"] = "hash"
        result["new_hash"] = new_hash
        result["repo"] = repo
        result["mgmt_ip"] = device.get("ip", "")
        result["username"] = username

        # ---- the POST-ROTATION capture, for the golden -------------------
        #
        # Read here, on the held session, while it is still open. This is a
        # WHOLE config and is deliberately a second read: the verify's read
        # is `show running-config | include ^username`, which is the right
        # command for proving a login and reading back one hash, and
        # catastrophically the wrong thing to store as a golden.
        #
        # It was stored as one. r1 and r2's goldens went from ~330 lines to
        # two — a header and a username line — and the NSoT then recorded
        # those devices as having no interfaces, no routing and no services.
        post_config = capture_running_config(session, list_name)
        _step("post_capture", bool(post_config),
              f"{len(post_config.splitlines())} lines" if post_config
              else "read nothing back")
    finally:
        if session is not None:
            try:
                session.disconnect()
            except Exception:                  # noqa: BLE001
                pass

    # ---- from here the rotation HAS HAPPENED -----------------------------
    # An unusable capture must NOT skip the commit. The commit is what writes
    # the credential to devices.csv and the credential store, and returning
    # early here would leave the new password on the device and in the staging
    # file and nowhere else — which is the crash window this whole design
    # exists to keep shut.
    #
    # So commit as normal, but feed save_golden the EXISTING golden content
    # instead of the fragment. Identical content means save_golden writes no
    # change to golden/, while the staged host_vars keep the commit alive, so
    # the intent and the credential still land.
    golden_config, capture_ok = post_config, True
    if capture:
        # THE ONBOARDING PATH WRITES NO GOLDEN HERE (R1, 2026-09-28). The
        # caller supplied the capture because the device has no golden yet,
        # and its first golden is written by phase 2's golden step, AFTER the
        # RW community has been removed, so the repository's first record
        # never holds one. Committing the post-rotation read here made that
        # record BEFORE the removal, as `Source: rotation`: measured on
        # probe-r1a, whose only golden commit was the rotation's, and whose
        # own golden step then found nothing to commit. Preflight already
        # said "no golden is written until the RW community has been
        # removed"; this is where it was not true. The credential and the
        # intent still land: `_commit` commits host_vars with no golden.
        golden_config, capture_ok = "", False
        _step("golden_capture", True,
              "onboarding: no saved config written by the rotation; the first "
              "saved config is recorded after the RW community is removed")
    elif not looks_like_a_full_config(post_config):
        capture_ok = False
        # The existing golden, so save_golden sees identical content and
        # writes no change. Empty when the device has no golden yet, which
        # `_commit` reads as "commit the intent, write no golden at all" —
        # a fragment stored as a whole configuration is worse than none.
        golden_config = _current_golden(repo, hostname)
        _step("golden_capture", False,
              f"capture was {len(post_config.splitlines())} lines — not a "
              "config. The saved config is LEFT UNCHANGED; the credential is still "
              "recorded. Re-capture this device's saved config.")

    commit = _commit(list_name, repo, hostname, device, username, privilege,
                     password, new_hash, golden_config, actor, record=record,
                     source=source, ref=(account or {}).get("ref", ""))
    result["golden_updated"] = capture_ok
    _step("commit", commit["ok"], commit.get("error", commit.get("commit", "")))
    result["commit"] = commit
    if not commit.get("ok"):
        # The staging copy is the ONLY certain copy of the new password now:
        # keep it. Deleting it here is how a failed store write became a
        # device nobody could log into.
        result["state"] = ROTATED_NOT_RECORDED
        result["staged_at"] = f"{repo}/{STAGING_REL}/{hostname}.enc"
        result["reason"] = ("rotated on the device, but recording it FAILED: "
                            + (commit.get("error") or "the commit did not complete"))
        return result
    result["state"] = ROTATED_PENDING_PERSIST
    result["reason"] = "rotated and committed; persistence not yet verified"
    clear_staged(repo, hostname)
    return result


def _revert(result, _step, session, device, username, original_line, repo,
            hostname, *, inconclusive: bool = False) -> dict:
    """Put the original line back and prove it. Never called after the commit.

    *inconclusive* means the verify could not run rather than the device
    refusing. The revert still happens — the device may be carrying a password
    nothing has recorded, and leaving it there would lock this tool out — but
    the verdict is never dressed up as a device verdict.
    """
    clear_staged(repo, hostname)
    if not original_line:
        _step("revert", False, "no original line was captured")
        result["state"] = REVERT_FAILED
        result["reason"] = "nothing to revert to — recover on the console"
        return result
    # The revert walks into the SAME refusal, mirrored. After a successful
    # push the account holds a secret entry, and the original line sets a
    # password — "Can not have both a user password and a user secret" is
    # symmetric. A one-line revert would be declined, and the failure that the
    # revert exists to recover from would become a real lockout.
    # Conditional for the same reason the push is. After a successful push the
    # account holds a secret; restoring a line that sets a PASSWORD hits the
    # refusal mirrored and needs the deletion first, while restoring a line
    # that sets a secret — every switch, whose original is a pasted
    # `secret 5 $1$…` — does not. Both forms were measured on vIOS-L2.
    try:
        push_rotation(session, revert_commands(username, original_line,
                                               current_kind="secret"))
    except Exception as exc:                   # noqa: BLE001
        _step("revert", False, f"{type(exc).__name__}: {exc}"[:160])
        result["state"] = REVERT_FAILED
        result["reason"] = (f"the revert command failed — recover on the "
                            f"console ({exc})")[:200]
        return result

    from modules.device import decrypt_field
    try:
        old = decrypt_field(device.get("password", ""))
    except Exception:                          # noqa: BLE001
        old = device.get("password", "")

    # Plaintext, like the verify — the inventory's encrypted form was already
    # decrypted above, and handing it back to something that decrypts again is
    # exactly the bug this run found.
    proof = verify_with_retry(device, username, old,
                              secret=enable_secret(device))
    _step("revert_verified", proof["ok"],
          f"{proof.get('error','')}"
          f"{'' if proof.get('attempted') else '  [LOCAL FAULT — no connection made]'}")

    if proof["ok"]:
        result["state"] = REVERTED
        result["reason"] = "the original credential was restored and proven"
    elif proof.get("attempted"):
        # The device was asked, and refused. This is the only path that may
        # claim a lockout.
        result["state"] = REVERT_FAILED
        result["reason"] = ("the device refused the original credential after "
                            "the revert — recover on the console")
        if not proof.get("recognised", True):
            result["reason"] += (
                f" (classified from an UNRECOGNISED error, "
                f"{proof.get('error_type', '?')} — treated as a device verdict "
                f"because that is the safer error)")
    else:
        result["state"] = REVERTED_UNPROVEN
        result["reason"] = ("the original was re-sent, but the proof could not "
                            "run locally — no connection was attempted, so "
                            "this says nothing about the device")
    if inconclusive:
        result["verify_was_inconclusive"] = True
    return result


def _csv_path_for(list_name: str) -> str:
    """This list's devices.csv, by name, never whichever list is active (C1140: every caller
    carries its network, and a rotation's inventory write lands on the one it names). An
    empty name is refused, naming it."""
    import os

    from modules.config import get_list_data_dir

    if not str(list_name or "").strip():
        raise ValueError("credential rotation: no network named (the list name is empty); a "
                         "device's login is kept in its own network's inventory, carried by "
                         "its caller")
    return os.path.join(get_list_data_dir(list_name), "devices.csv")


def _inventory_is_netbox(list_name: str) -> bool:
    """Whether *list_name*'s devices come from NetBox, so a login has no row to be kept in."""
    from modules.inventory.source_config import is_netbox_sourced

    return bool(list_name) and is_netbox_sourced(list_name)


def _distinct_enable_secret(device: dict) -> str:
    """The device's enable secret when it is set apart from its login password, else "": an
    unreadable one is said to be none, and the connection falls back to the password."""
    from modules.device import decrypt_field

    secret = enable_secret(device or {}) or ""
    try:
        return "" if secret == decrypt_field((device or {}).get("password", "")) else secret
    except Exception:                          # noqa: BLE001 (no password to compare with)
        return secret


def _commit(list_name, repo, hostname, device, username, privilege, password,
            new_hash, post_config, actor, *, record: str = "csv",
            source: str = "rotation", ref: str = "") -> dict:
    """Record the rotation: credential store, devices.csv, golden + intent.

    *ref* (C3427): another account's rotation, recorded as the device's own form under that
    reference and the golden alone. Its login, its intent and devices.csv are not this
    account's, so none is written; the account's one password is the store's, made current
    once every device holding it has taken it (`credentials.promote_read_pending`).

    One commit for the golden capture and the intent change, because the
    device's stored secret and the intent that renders it are the same fact
    about the same moment.

    *record* selects where the working credential is written.

    ``"csv"`` is the inventory device's home and the default — unchanged.

    ``"override"`` is the **device override store, keyed on the management
    IP**: the same place onboarding put the bootstrap value, and the place
    `credentials.resolve()` reads **without a `devices.csv` row**. A device
    being onboarded has no row — promotion writes it, last — so recording to
    the CSV would write into nothing and leave the tool holding a credential
    the device no longer accepts.

    **"The device holds a new password" and "the tool has written that
    password where it can read it" must be atomic.** They are, either way:
    this happens in one place, immediately after the device accepts the
    change. What is NOT part of that unit is promotion, which claims
    something different — that the device is finished and belongs in the
    inventory — and therefore happens later, reading the credential back out
    of the override rather than being handed it down a call chain. No step
    passes a credential to another step, so none can pass an empty one.

    **A network whose inventory is NetBox's has no row either** (C1876): Mercury never
    writes that list, so the CSV write was refused after the device had already taken the
    password, and the staged file was left its only copy. Its devices' logins are resolved
    at the same override, so it is recorded there, for a rotation, a scheduled one and
    Recover alike.
    """
    import os

    from modules.credentials import set_template_secret, template_secret_key
    from modules.device import load_saved_devices, write_devices_csv
    from modules.nsot import hostvars
    from modules.nsot.repo import GoldenItem, save_golden

    out = {"ok": False}
    try:
        if ref:
            set_template_secret(template_secret_key(list_name, hostname, ref),
                                new_hash, secret_kind="hash", list_name=list_name)
            out["secret_ref"] = ref
            items = [GoldenItem(hostname, post_config, device.get("ip", ""),
                                netbox_id=device.get("_netbox_id"),
                                device_uid=device.get("device_uid", ""))] if post_config else []
            commit = save_golden(
                list_name, items, source=source or "rotation", actor=actor or "operator",
                message=f"credential: {hostname}'s {username} account took its new password",
                allow_new=False)
            out.update(commit=commit.get("commit", ""), ok=bool(commit.get("ok")),
                       devices_csv="not written: not the device's login")
            if not commit.get("ok"):
                out["error"] = commit.get("error", "")
            return out
        # 1. The hash the DEVICE produced becomes the template secret.
        ref = f"user_{username}_secret"
        set_template_secret(template_secret_key(list_name, hostname, ref),
                            new_hash, secret_kind="hash", list_name=list_name)
        out["secret_ref"] = ref

        # 2. The new plaintext becomes this device's login credential —
        #    THIS ROW ONLY. A per-device rotation never rewrites a shared
        #    profile: that would change the credential every other device
        #    inherits while only one device actually changed.
        # The list is CARRIED, never re-derived. get_current_device_list()
        # reads the active list off disk, so a list switch between the push
        # and this commit would write the new credential into a different
        # network's inventory — the same defect the pipeline had at three
        # points after its push.
        netbox = _inventory_is_netbox(list_name)
        if record == "override" or netbox:
            from modules import credentials as _creds

            mgmt_ip = (device or {}).get("ip", "")
            # One stored copy of a credential (B14): no enable secret is
            # configured, and the connection falls back to the password. A
            # NetBox device's own enable secret, set apart from its login, is
            # carried: the override replaces the profile it came from.
            _creds.set_device_override(mgmt_ip, username, password,
                                       _distinct_enable_secret(device) if netbox else "")
            out["devices_csv"] = ("not written — the inventory is NetBox's" if netbox
                                  else "not written — pending device")
            out["device_override"] = mgmt_ip
        else:
            csv_path = _csv_path_for(list_name)
            from modules.device import devices_csv_lock, fernet
            # Read and write under ONE lock (C160): the new password is the
            # only copy the tool will hold, and a concurrent rewrite holding
            # the old row would put the old credential back.
            with devices_csv_lock(csv_path):
                rows = load_saved_devices(csv_path)
                for row in rows:
                    if row.get("hostname") == hostname:
                        row["password"] = fernet.encrypt(password.encode()).decode()
                        # NOT a second copy of the password (B14). An encrypted
                        # empty string, because every reader decrypts the column
                        # and decrypting "" raises.
                        row["secret"] = fernet.encrypt(b"").decode()
                write_devices_csv(rows, csv_path)
            out["devices_csv"] = "this row only"

        # 3. Intent: the keyword changes password -> secret, and so does the
        #    ref name, because _h_username derives it from the keyword.
        committed = hostvars.read_committed(repo, hostname) or {}
        for user in committed.get("users") or []:
            if user.get("name") == username:
                user["secret_kind"] = "secret"
                user["secret_ref"] = ref
        refs = [r for r in (committed.get("secret_refs") or [])
                if r != f"user_{username}_password"]
        if ref not in refs:
            refs.append(ref)
        committed["secret_refs"] = sorted(refs)
        hostvars.write_committed(repo, committed)

        # 4. The old plaintext is a dead credential; drop it from the store.
        from modules.credentials import delete_template_secret
        try:
            delete_template_secret(
                template_secret_key(list_name, hostname,
                                    f"user_{username}_password"))
        except Exception:                      # noqa: BLE001
            pass

        # 5. Golden + intent, one commit.
        #
        # `post_config` empty means the capture was unusable AND there was no
        # existing golden to leave in place. Committing a fragment as a
        # device's whole configuration is worse than having no golden, so the
        # golden is skipped and only the intent and credential land — the
        # staged host_vars keep the commit from being empty.
        items = []
        if post_config:
            items.append(GoldenItem(hostname, post_config,
                                    device.get("ip", ""),
                                    netbox_id=device.get("_netbox_id"),
                                    device_uid=device.get("device_uid", "")))
        commit = save_golden(
            list_name, items, source=source or "rotation", actor=actor or "operator",
            message=f"credential: {hostname} rotated to a device-generated "
                    "type-9 secret",
            allow_new=False,
            # Exactly this device's intent, never the tree (C175).
            extra_paths=[hostvars.committed_rel(hostname)])
        out["commit"] = commit.get("commit", "")
        out["ok"] = bool(commit.get("ok"))
        if not commit.get("ok"):
            out["error"] = commit.get("error", "")
    except Exception as exc:                   # noqa: BLE001
        log.exception("rotate %s: commit failed", hostname)
        out["error"] = f"{type(exc).__name__}: {exc}"[:200]
    return out


# ---------------------------------------------------------------------------
# Persistence chain — never reverts the device
# ---------------------------------------------------------------------------

def utc_now():
    """Timezone-AWARE now. Never ``utcnow()``.

    ``datetime.utcnow()`` returns a naive datetime that merely happens to hold
    UTC. Comparing one against an aware datetime raises ``TypeError``; comparing
    it against a naive LOCAL time silently compares two different clocks and
    answers confidently. A rotation's start time is compared that way, so the
    failure would look like a wrong answer rather than like a bug. It is also
    deprecated from Python 3.12.
    """
    from datetime import datetime, timezone

    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# The rotation record (registers B2 and B15)
# ---------------------------------------------------------------------------

def _rotation_record_path() -> str:
    import os
    from modules.config import DATA_DIR
    return os.path.join(DATA_DIR, "rotation_audit.jsonl")


#: The rotation record's store on the records database (K31: one file for the installation,
#: moved by a person on Settings › Installation › Connections).
RECORD_STORE = "rotations"


def rotation_record_files() -> dict:
    """``{"": path}`` when the record's file exists, else ``{}`` (the records migration)."""
    import os
    path = _rotation_record_path()
    return {"": path} if os.path.exists(path) else {}


def _record_on_database() -> bool:
    from modules import records_db
    return records_db.backend(RECORD_STORE) == records_db.POSTGRES


def record_outcome(phase: str, result: dict, *, list_name: str) -> None:
    """One durable row per rotate() or persist(): the state and every stage's
    name, outcome and reason. NEVER a credential: the reasons pass through
    redaction and are capped. s1's rotation of an exposed credential left its
    stage outcomes only in a terminal's scrollback, twice unrecoverable in one
    incident (B2). Never raises; a failure is logged at ERROR.

    *list_name* is the device's network, written as the row's ``list`` (C361:
    a row named the device and no network, so History matched it by hostname
    alone, and a hostname in two networks drew each one's rotations on both)."""
    import json
    import time
    try:
        from modules import redact
        from modules.config import open_secure

        def _reason(entry):
            text = str(entry.get("error") or entry.get("reason")
                       or entry.get("detail") or "")
            try:
                text = redact.redact_text(text)
            except Exception:                         # noqa: BLE001
                text = "(reason withheld: redaction failed)"
            return text[:200]

        stages = [{"name": e.get("name", ""), "ok": bool(e.get("ok")),
                   "reason": _reason(e)}
                  for e in (result.get("persistence") if phase == "persist"
                            else result.get("steps")) or []]
        row = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "phase": phase, "device": result.get("device", ""), "list": list_name or "",
               "state": result.get("state", ""),
               "failed_stage": next((st["name"] for st in stages if not st["ok"]), ""),
               "actor": result.get("actor", ""), "stages": stages,
               # WHICH PATH wrote this row. An onboarding's persist step and
               # `nmas-persist-native` wrote identical rows, so "the step's
               # row reads persisted" (C57's acceptance) was already met by
               # two CLI rows the step never wrote: C110's shape, a marker
               # the path under watch is not the only writer of (C111).
               "via": result.get("via") or "not named"}
        if result.get("pending"):
            # Still being onboarded: Verify finishes it, for a persist needs an inventory row.
            row["pending"] = True
        line = json.dumps(row, sort_keys=True)
        if _record_on_database():
            from modules import records_migrate
            records_migrate.append_lines("", [line], store=RECORD_STORE)
        else:
            with open_secure(_rotation_record_path(), "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
    except Exception as exc:                          # noqa: BLE001
        log.error("rotation record: COULD NOT RECORD %s of %s (%s)", phase,
                  result.get("device", "?"), exc)


def rotation_records() -> list:
    """Every recorded row, oldest first; unreadable lines are skipped. On the records database
    (K31), one that does not answer raises `OSError` naming it, as an unreadable file does:
    never an empty record."""
    import json
    import os
    if _record_on_database():
        from modules import records_migrate
        try:
            return records_migrate.table_lines("", store=RECORD_STORE)
        except Exception as exc:                      # noqa: BLE001 (re-raised as unreadable)
            first = (str(exc).strip().splitlines() or [type(exc).__name__])[0]
            raise OSError(f"the records database: {type(exc).__name__}: {first}") from exc
    path = _rotation_record_path()
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def without_earlier_devices(records: list, names: set, cuts: dict = None) -> list:
    """*records* (rotation rows) less each one about an EARLIER device of its name (C1476):
    a device known now (*names*, lower-cased) holds the name, and the row was made at or
    before the name's cut in its network (`retire.name_cuts`: the name's retirement, its
    abandoned onboarding, or its current device's Create). That device inherits none of it.
    A name no device holds keeps its rows, so a departed device is still said (C54). *cuts*:
    `retire.of_an_earlier_device`'s, by network, read once per call when not given."""
    from modules.nsot import retire

    cuts = {} if cuts is None else cuts
    return [rec for rec in records
            if not ((rec.get("device") or "").lower() in names and retire.of_an_earlier_device(
                rec.get("device") or "", rec.get("at", ""), rec.get("list") or "", cuts))]


def rotation_records_as_known() -> list:
    """Every row as what is KNOWN of it: a row `record_exceptions.ROW_EXCEPTIONS` corrects
    reads its corrected `state`, with `recorded_state` (what the row says, never rewritten)
    and `exception` (the finding and why) beside it. The ONE reading job health and History
    share, so they cannot disagree about a corrected row (C362)."""
    from modules.nsot.record_exceptions import row_exception
    out = []
    for row in rotation_records():
        known = row_exception(row)
        if known:
            row = dict(row, state=known["was"], recorded_state=row.get("state", ""),
                       exception={"finding": known["finding"], "why": known["why"],
                                  "via": known.get("via", "")})
        out.append(row)
    return out


def rotation_runs(rows: list) -> list:
    """The rotation run each of *rows* (`rotation_records_as_known`'s, oldest first) belongs to,
    beside it, or None: ``{"id", "rotate", "persist"}``. One run writes two rows, the rotation's
    and its persistence's, so both open its one card (C3177). A persistence is the run's when it
    is the next row of the same device by the same path; a device's own save, a recovery and a
    corrected row are no rotation's."""
    from modules.nsot.reload_op import record_id

    out, last = [], {}
    for r in rows:
        key = (r.get("list") or "", r.get("device"))
        before, run = last.pop(key, None), None
        if r.get("exception") or r.get("state") in SAVE_STATES:
            pass
        elif r.get("phase") == "rotate":
            run = {"id": record_id(r, "rotation"), "rotate": r, "persist": None}
            if r.get("state") == ROTATED_PENDING_PERSIST:
                last[key] = run
        elif r.get("phase") == "persist" and before and before["rotate"].get("via") == r.get("via"):
            run = before
            run["persist"] = r
        out.append(run)
    return out


def find_run(list_name: str, hostname: str, run_id: str):
    """*hostname*'s rotation run named *run_id* (`rotation_runs`) in *list_name*, or None; a row
    naming no network is matched by its device's name, as History matches it. OSError when the
    record cannot be read."""
    from modules.list_settings import same_network

    return next((run for run in rotation_runs(rotation_records_as_known())
                 if run and run["id"] == run_id and run["rotate"].get("device") == hostname
                 and (not run["rotate"].get("list")
                      or same_network(run["rotate"]["list"], list_name))), None)


def run_result(run: dict) -> dict:
    """*run*'s rows as the result `rotate()` and `persist()` gave, as far as the record keeps it:
    each stage with its reason, the state it ended in and the commit its stage names."""
    import re

    def stages(row):
        return [{"name": s.get("name", ""), "ok": bool(s.get("ok")),
                 "detail": s.get("reason", "")} for s in (row or {}).get("stages") or []]

    last, steps = run["persist"] or run["rotate"], stages(run["rotate"])
    commit = next((s["detail"] for s in steps if s["name"] == "commit" and s["ok"]), "")
    failed = next((s["detail"] for s in reversed(steps) if not s["ok"] and s["detail"]), "")
    return {"device": last.get("device", ""), "state": last.get("state", ""), "steps": steps,
            "persistence": stages(run["persist"]), "reason": failed,
            "commit": {"commit": commit if re.fullmatch(r"[0-9a-f]{7,40}", commit) else ""}}


#: How a rotation ended, read later from its record: what was so THEN, with none of the next
#: steps `summarise` gives a person whose run has just ended.
AS_RECORDED = {
    ROTATED_PERSISTED: ("{device} took the new credential: a fresh login proved it, it was "
                        "committed as its intent, and the startup config was read back "
                        "carrying it."),
    ROTATED_PENDING_PERSIST: ("{device} took the new credential: a fresh login proved it and it "
                              "was committed as its intent. This run did not save it to the "
                              "startup config, which still held the old one when it ended."),
    ROTATED_UNVERIFIED: ("{device} took the new credential: a fresh login proved it and it was "
                         "committed as its intent. Its startup config was not shown to carry it "
                         "when this run ended."),
    ROTATED_NOT_RECORDED: ("{device} took the new credential, and Mercury could not record it: "
                           "{reason}."),
    REVERTED: ("The new credential did not verify, so the original was put back and proven. "
               "{device} was left as it was."),
    REVERT_FAILED: ("The new credential did not verify, and putting the original back did not "
                    "succeed: {reason}."),
    REVERTED_UNPROVEN: ("The new credential did not verify. The original was sent again, and the "
                        "login that would prove it could not run."),
    NOT_STARTED: "Nothing was sent: {reason}.",
}


def recorded_words(result: dict) -> str:
    """How *result* (`run_result`) ended, in one sentence of the past."""
    words = AS_RECORDED.get(result["state"], "Its record names the state {state}.")
    return words.format(device=result["device"] or "The device",
                        state=result["state"].replace("_", " ") or "not recorded",
                        reason=(result["reason"] or "its record gives no reason").rstrip("."))


def save_on_device(mgmt_ip: str, username: str, password: str, platform: str,
                   secret: str = "") -> dict:
    """The chain's FIRST stage: save on the DEVICE and read its startup config
    back (`onboard.persist_on_device`). Register C53: nothing on this path had
    ever saved a device, so a guest `reload` booted NVRAM, and s1's NVRAM held
    the credential the terminal exposed (B13) while its boot FILE was SAFE.
    Idempotent, as every stage here must be: saving again changes nothing,
    and the read-back is a pure read."""
    from modules.nsot.onboard import persist_on_device
    from modules.nsot.platform import netmiko_type_for_dialect

    try:
        device_type = netmiko_type_for_dialect(platform)
    except Exception as exc:                      # noqa: BLE001
        return {"ok": False, "error": f"no Netmiko driver for {platform!r}: {exc}"}
    out = persist_on_device(mgmt_ip, username, password, secret, device_type)
    return {"ok": bool(out.get("ok")), "state": out.get("state", ""),
            "detail": out.get("detail", ""),
            "error": "" if out.get("ok") else out.get("detail", "")}


def _persist(result: dict, *, mgmt_ip: str, username: str, password: str,
            hostname: str, new_hash: str, after_iso: str, platform: str,
            **kw) -> dict:
    """The persistence chain. **Never reverts the device.**

    Entered only once the rotation has happened and been committed, so every
    failure here leaves the state at :data:`ROTATED_UNVERIFIED` — the device is
    rotated, the credential is live and recorded, and only the boot-time copy
    is behind.

    **Every stage is idempotent, and that is a requirement rather than a
    convenience.** This chain's recovery path re-runs it after a partial
    failure, so by construction it meets stages that are already done. A stage
    that treats "already in the intended state" as an error fails precisely
    when the recovery tool is used — which is what happened to r2: its
    router.db row was written on the first attempt, a later stage failed, and
    re-running was refused at the FIRST stage because that row was already
    correct.

    One stage (Oxidized's three were removed with Oxidized in Phase 3 step 2, 2026-10-08; the
    lab's sync and its startup-file checks with C663, 2026-10-11; *after_iso* and *new_hash*
    are kept for the callers):

    ``device_startup_config``  the device's own save, read back.

    ``platform`` has **no default**. It chooses the driver the save runs with, and a default
    would pick one -- which is how a required input stops being required. The same
    correction as ``operation_fingerprint``.
    """
    chain = []
    # Entering the chain is what makes "attempted" true. Any stage failing
    # now leaves ROTATED_UNVERIFIED, which is the state that means attempted
    # and unfinished; reaching the end sets ROTATED_PERSISTED.
    result["state"] = ROTATED_UNVERIFIED

    from modules.nsot import device_ops

    def _stage(name, outcome):
        chain.append({"name": name, **outcome})
        # Progress on the held device, so a stepper names the chain's stage rather than one
        # "persisting" for the whole chain (C370, C218's shape). A no-op when nothing is held.
        device_ops.note(name)
        return outcome.get("ok")

    result["persistence"] = chain
    # THE DEVICE (C53): its own boot state is what a reload boots (NVRAM), so it is the stage.
    if not _stage("device_startup_config",
                  save_on_device(mgmt_ip, username, password, platform,
                                 **{k: kw[k] for k in ("secret",) if k in kw})):
        return result
    # The chain ends at the device (C663, the operator's decision, 2026-10-11: "rotation
    # persistence becomes save + read back"). Where a device boots from a file built elsewhere
    # (a lab's startup file), the tool that builds it follows the golden-committed event the
    # rotation's commit writes (modules/nsot/baseline_event.py), so that file carries the new
    # credential without a stage here.
    result["state"] = ROTATED_PERSISTED
    result["reason"] = ("rotated, committed, saved on the device and read back "
                        "from its own startup config")
    return result


import functools as _functools


@_functools.wraps(_rotate)
def rotate(list_name: str, hostname: str, **kw) -> dict:
    """Rotate one device (see :func:`_rotate`), and RECORD the outcome (B2).

    Holding the device (C98): one operation per device at a time, across
    processes, since `nmas-rotate-credential` rotates from the host shell
    while the app may be deploying to the same device. A busy device is
    refused before anything is read or sent, naming the holder."""
    from modules.identity import host_actor

    from modules.nsot import device_ops

    actor = kw.get("actor") or host_actor()
    via = kw.pop("via", "") or "rotate(), caller not named"

    def recorded(result):
        result.setdefault("device", hostname)
        result.setdefault("via", via)
        if kw.get("record") == "override":
            result["pending"] = True           # a device being onboarded (C1214)
        record_outcome("rotate", result, list_name=list_name)
        return result
    try:
        with device_ops.hold(list_name, hostname, "rotate", actor):
            # Recorded before the hold goes (C2100): the device's next operation waits for
            # the hold, so it cannot record before this row lands.
            return recorded(_rotate(list_name, hostname, **kw))
    except device_ops.DeviceBusy as exc:
        return recorded({"device": hostname, "state": NOT_STARTED,
                         "actor": kw.get("actor", ""), "actor_kind": kw.get("actor_kind", ""),
                         "steps": [{"name": "device free", "ok": False, "detail": str(exc)}],
                         "preflight_checks": [], "reason": str(exc)})


@_functools.wraps(_persist)
def persist(result: dict, **kw) -> dict:
    """The persistence chain (see :func:`_persist`), and RECORD it (B2, B15).
    The record is what job_health reads to keep a device that did not persist
    in front of an operator until a later persist reaches SAFE.

    Holding the device (C203), as :func:`rotate` does: the chain's first stage
    saves on the device, and C101's guard refuses a save from a thread that
    holds nothing. ``rotate()`` releases its hold when it returns, so the CLI
    rotation reached the save unheld and would have left every device it
    rotated unsaved. ``list_name`` therefore has no default, like
    ``platform``: the hold cannot be taken without it. The hold is re-entrant,
    so a caller already holding the device loses nothing."""
    from modules.identity import host_actor

    from modules.nsot import device_ops

    via = kw.pop("via", "") or "persist(), caller not named"
    list_name, hostname = kw.get("list_name") or "", kw.get("hostname") or ""
    if not list_name or not hostname:
        raise TypeError("persist() needs list_name and hostname: it holds the device "
                        "while it saves, and a hold names both")
    actor = kw.get("actor") or host_actor()

    def recorded(out):
        out.setdefault("device", kw.get("hostname", ""))
        out["via"] = via
        record_outcome("persist", out, list_name=list_name)
        return out
    try:
        with device_ops.hold(list_name, hostname, "persist", actor,
                             ip=kw.get("mgmt_ip", "")):
            # Recorded before the hold goes (C2100), as rotate() records.
            return recorded(_persist(result, **kw))
    except device_ops.DeviceBusy as exc:
        # The device IS rotated and its boot copy is now behind: attempted and
        # unfinished, so job health keeps it in front of a person.
        out = result
        out["state"] = ROTATED_UNVERIFIED
        out["persistence"] = [{"name": "device_free", "ok": False, "error": str(exc)}]
        return recorded(out)


# ---------------------------------------------------------------------------
# Recovery of a staged credential (7.3's rotate screen, built assuming a fourth
# failure mode exists; the operator, 2026-09-27 and 2026-09-29).
# ---------------------------------------------------------------------------

#: Recovery's own outcomes, beside the rotation states it can lead to.
NOTHING_STAGED = "nothing_staged"
STAGED_NEVER_APPLIED = "staged_never_applied"
NEITHER_ACCEPTED = "neither_credential_accepted"
RECOVERY_INCONCLUSIVE = "recovery_inconclusive"


def staged_devices(repo: str) -> list:
    """``[{"device", "path", "since"}]``: every credential a rotation staged and
    never cleared. A READ; it creates nothing."""
    import os

    directory = os.path.join(repo, STAGING_REL)
    if not os.path.isdir(directory):
        return []
    out = []
    for name in sorted(os.listdir(directory)):
        if name.endswith(".enc"):
            path = os.path.join(directory, name)
            out.append({"device": name[:-4], "path": path, "since": os.path.getmtime(path)})
    return out


def _privilege_of(user_line: str) -> int:
    import re

    m = re.search(r"\bprivilege\s+(\d+)", user_line or "")
    return int(m.group(1)) if m else 15


def _pending_row(repo: str, hostname: str):
    """The device row of a PENDING onboarding, as Verify builds it (C1214), or ``None``.

    Such a device has no inventory row (promotion writes it, last): its address is the
    manifest's and its login is the device override held at that address. Only a pending
    entry with an override answers, so a name that is simply not in the list, and a device
    whose login would come from a shared profile, still have nothing to ask with."""
    from modules import credentials
    from modules.device import fernet
    from modules.nsot import manifest
    from modules.nsot.adopt import is_adoption_staged
    from modules.nsot.platform import netmiko_type_for_dialect

    _identity, entry = manifest.find_by_name(repo, hostname)
    if (not entry or not entry.get("onboarded_at") or entry.get("verified_at")
            or is_adoption_staged(repo, hostname)):      # an adoption has its own recovery
        return None
    for address in dict.fromkeys([entry.get("mgmt_ip", ""), entry.get("reserved_address", "")]):
        held = credentials.resolve(address) if address else {}
        if held.get("source") == "device-override":
            platform = entry.get("platform", "")
            return {"hostname": hostname, "ip": address, "username": held["username"],
                    "device_type": netmiko_type_for_dialect(platform), "platform": platform,
                    "password": fernet.encrypt(held["password"].encode()).decode(),
                    "secret": fernet.encrypt(held["secret"].encode()).decode()}
    return None


def recover_staged(list_name: str, hostname: str, *, actor: str, via: str,
                   verify=None) -> dict:
    """Settle a credential a rotation STAGED and never cleared, by asking the
    device, and remove nothing until the record it protects is proven.

    THE FOURTH FAILURE MODE, named before it happened. The password is staged
    before the push, so a process that dies between the push and the record
    (an app restart, which a deploy causes, killing a rotation run from the
    web) leaves the device on a password the inventory does not hold, the
    staged file its ONLY copy, and until now nothing that read that file:
    `ROTATED_NOT_RECORDED`'s remedy was a Python call. So:

    * the device ACCEPTS the staged password: it holds it. Record it (the
      rotation's own `_commit`), and clear the staged file only once the
      record is written. State `rotated_persistence_not_attempted`: persist is
      next;
    * the device REFUSES it and accepts the recorded one: the rotation never
      landed. The staged file is cleared, since the record already holds the
      working credential;
    * it refuses BOTH: keep the file, and name the console;
    * the device could not be asked: nothing is changed.

    A device still being onboarded has no inventory row (C1214): it is asked at the
    manifest's address, recorded where Verify's own rotation records it (the device
    override), and Verify is what finishes it, never a persist.

    Holds the device, like every other change (C98). Records its outcome where
    job health reads it. Never prints or returns a credential."""
    import os

    from modules.device import decrypt_field, load_saved_devices
    from modules.config import get_list_data_dir
    from modules.nsot import device_ops

    verify = verify or verify_new_credential
    repo = os.path.join(get_list_data_dir(list_name), "config_repo")
    result = {"device": hostname, "actor": actor, "via": via, "steps": [],
              "state": NOTHING_STAGED}

    def _step(name, ok, detail=""):
        result["steps"].append({"name": name, "ok": bool(ok), "detail": detail})

    staged = staged_plaintext(repo, hostname)
    if not staged:
        result["reason"] = f"no credential is staged for {hostname}: nothing to recover"
        return result
    row = next((d for d in load_saved_devices(_csv_path_for(list_name))
                if d.get("hostname") == hostname), None)
    if row is None:
        why = ""
        try:
            row = _pending_row(repo, hostname)
        except Exception as exc:               # noqa: BLE001 - said as the refusal
            why = f" (its onboarding's record could not be read: {type(exc).__name__})"
        result["pending"] = row is not None
    pending = bool(result.get("pending"))
    if row is None:
        result["state"] = RECOVERY_INCONCLUSIVE
        result["reason"] = (f"{hostname} is not in list {list_name!r}'s inventory, and no "
                            f"onboarding of it waits for Verify with a login held{why}, so there "
                            "is no address to ask and no record to write. The staged file is kept")
        _step("inventory", False, result["reason"])
        record_outcome("recover", result, list_name=list_name)
        return result
    username = row.get("username", "admin")
    try:
        with device_ops.hold(list_name, hostname, "recover", actor, ip=row.get("ip", "")):
            device_ops.note("asking the device about the staged credential")
            staged_check = verify(row, username, staged, secret=enable_secret(row))
            if staged_check.get("ok"):
                _step("staged_accepted", True, "the device accepts the staged credential")
                line = current_user_line(staged_check.get("config", ""), username)
                new_hash = captured_hash(staged_check.get("config", ""), username)
                commit = _commit(list_name, repo, hostname, row, username,
                                 _privilege_of(line), staged, new_hash,
                                 "" if pending else _current_golden(repo, hostname), actor,
                                 record="override" if pending else "csv")
                _step("commit", commit.get("ok"), commit.get("error", commit.get("commit", "")))
                if commit.get("ok"):
                    clear_staged(repo, hostname)
                    _step("clear_staged", True, "cleared, after the record was written")
                    result.update(state=ROTATED_PENDING_PERSIST, new_hash=new_hash,
                                  reason="recovered: the device held the staged credential, "
                                         "and it is now recorded; "
                                         + ("press Verify… to finish its onboarding, which "
                                            "saves it on the device" if pending
                                            else "persist it next"))
                else:
                    result.update(state=ROTATED_NOT_RECORDED,
                                  staged_at=os.path.join(repo, STAGING_REL, f"{hostname}.enc"),
                                  reason="the device holds the staged credential, and "
                                         "recording it FAILED: "
                                         + (commit.get("error") or "no reason"))
            elif not staged_check.get("attempted", True):
                _step("staged_accepted", False, staged_check.get("error", ""))
                result.update(state=RECOVERY_INCONCLUSIVE,
                              reason="the device could not be asked (a local fault: "
                                     f"{staged_check.get('error', 'no reason')}); nothing "
                                     "was changed and the staged file is kept")
            else:
                _step("staged_accepted", False, staged_check.get("error", ""))
                stored = verify(row, username, decrypt_field(row.get("password", "")),
                                secret=enable_secret(row))
                if stored.get("ok"):
                    _step("recorded_accepted", True,
                          "the device accepts the credential the "
                          + ("onboarding" if pending else "inventory") + " holds")
                    clear_staged(repo, hostname)
                    _step("clear_staged", True, "cleared: the rotation never landed")
                    result.update(state=STAGED_NEVER_APPLIED,
                                  reason="the device refuses the staged credential and "
                                         "accepts the recorded one: the rotation never "
                                         "landed, and nothing is lost"
                                         + ("; press Verify… again" if pending else ""))
                elif not stored.get("attempted", True):
                    _step("recorded_accepted", False, stored.get("error", ""))
                    result.update(state=RECOVERY_INCONCLUSIVE,
                                  reason="the device refused the staged credential, and the "
                                         "recorded one could not be tried (a local fault); "
                                         "the staged file is kept")
                else:
                    _step("recorded_accepted", False, stored.get("error", ""))
                    result.update(state=NEITHER_ACCEPTED,
                                  reason="the device refuses BOTH the staged credential and "
                                         "the recorded one. The staged file is kept. "
                                         "Recover on the console, with the emergency access backup")
    except device_ops.DeviceBusy as exc:
        result.update(state=RECOVERY_INCONCLUSIVE,
                      reason=f"{exc}; nothing was asked and the staged file is kept")
    record_outcome("recover", result, list_name=list_name)
    return result

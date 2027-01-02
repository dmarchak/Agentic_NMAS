"""modules/redact.py

Redaction at the **provider boundary**: the last thing that happens before a
payload leaves this process for a model API.

Why here, and not at the golden-config reader. The agent has a whole tool set,
and the readers are not the only source of secrets:

* ``show running-config`` over SSH returns the same SNMP communities and the
  same ``username … password`` lines as the stored golden;
* backups, drift diffs, `show tech`, and any free-form command a user asks the
  agent to run all carry them too;
* a future tool inherits the problem the day it is written.

Redacting at each reader is N places that must each remember. Redacting where
the request is built is one place that cannot be bypassed by adding a tool —
the same reasoning that put the deploy guards in ``prepare_for_deploy()``
rather than in each caller.

**This is not at-rest masking.** Golden configs stay verbatim on disk and in
git: masking them would make ``golden/`` depend on ``data/key.key``, which is
not in the repository, so a private remote would hold configs nobody could
restore a network from. See ``docs/NSOT_MULTINETWORK_AUDIT.md`` §E.

What it cannot do: it redacts values this installation **knows**. A password
typed into a chat message, or one on a device that was never extracted, is not
in the credential store and cannot be matched. Rotation is what makes an
unknown secret harmless; this makes a known one stop travelling.
"""

import hashlib
import logging
import re
import threading
import time

log = logging.getLogger(__name__)

#: Below this length a value is too likely to occur in ordinary config text.
#: Redacting "RO" or "cisco" would corrupt the payload into uselessness while
#: protecting nothing an attacker could not guess. Matches
#: ``hostvars.MIN_CHECKABLE_SECRET``, which draws the line for the same reason.
MIN_REDACTABLE = 8

#: What continues a token around a secret's value: a letter, a digit or `_` (the rule
#: `hostvars._TOKEN_CHAR` applies to intent). A secret that is a part of a longer word has not
#: actually appeared; one bounded by anything else has (C1629): inside a URL's path or
#: userinfo, a file path, a dotted or hyphenated name (`tftp://host/<secret>.cfg`,
#: `flash:/<secret>/`, `cfg.<secret>.bak`). `-`, `.`, `$` and `/` were token characters
#: until 2026-10-24, and such a secret stayed in clear.
_TOKEN_CHAR = r"[A-Za-z0-9_]"

PLACEHOLDER = "<redacted:{label}>"

#: The reads engine's placeholder (C3886, the operator's ruling of 2026-11-23: "the masking
#: placeholder carries a short keyed fingerprint of the secret, so running against startup
#: tells different secrets apart"): the label and eight hex characters of an HMAC of the
#: value, keyed from this installation's key (`fingerprint`). Two answers holding the same
#: secret draw the same placeholder, and a changed secret a different one; the value is never
#: drawn. 32 bits: one changed secret in about four billion draws its old fingerprint (the
#: ruling's example had four characters; its review's LOW 3 measured one in 65,536 as too
#: many for a save check). What it does show: whether two masked values in the same keyed
#: answers are equal, and a guess typed into a device's answer by someone who can (a
#: neighbour's name, a failed login) is fingerprinted with the same key; so only a run that
#: compares two of its own answers asks for it (`reads.run`'s *keyed*, the heal confirm's
#: save check), never a run a person or the AI reads. That run is still stored and listed
#: (History, Ask the device), so the engine salts each fingerprint by its run, the device and
#: the secret's label (C4237, the final review's MEDIUM 1): running and startup in one run still
#: compare, and nothing compares across runs, devices or fields (two devices, or a community
#: and an enable secret, sharing a value draw different fingerprints).
KEYED_PLACEHOLDER = "<redacted:{label}:{fp}>"

_fp_lock = threading.Lock()
_fp_key: dict = {}


def _fingerprint_key() -> bytes:
    """The fingerprints' key: an HMAC of ``data/key.key``'s bytes under a fixed purpose, so the
    application key itself never keys a digest that is drawn. Read only: where no key file
    exists yet a key is drawn at random for this process (fingerprints then compare within
    it), and none is created (a read writes nothing)."""
    import hashlib
    import hmac
    import os

    from modules.config import KEY_FILE

    try:
        stamp = os.stat(KEY_FILE).st_mtime_ns
    except OSError:
        stamp = None
    with _fp_lock:
        got = _fp_key.get((KEY_FILE, stamp))
        if got is not None:
            return got
        raw = None
        if stamp is not None:
            try:
                with open(KEY_FILE, "rb") as fh:
                    raw = fh.read().strip()
            except OSError:
                raw = None
        if not raw:
            raw = _fp_key.setdefault(("random", None), os.urandom(32))
        key = hmac.new(raw, b"nmas redact fingerprint v1", hashlib.sha256).digest()
        _fp_key[(KEY_FILE, stamp)] = key
        return key


def fingerprint(value: str, salt: str = "") -> str:
    """Eight hex characters naming *value* without showing it: an HMAC-SHA256 keyed by
    `_fingerprint_key`, of the value without the spaces around it (a value running to its
    line's end can carry the line's trailing spaces on one side only: the review's LOW 4),
    after *salt* and a NUL when one is given (`_placeholder`'s run and label, C4237)."""
    import hashlib
    import hmac

    data = str(value).strip().encode("utf-8")
    if salt:
        data = str(salt).encode("utf-8") + b"\x00" + data
    return hmac.new(_fingerprint_key(), data, hashlib.sha256).hexdigest()[:8]


def _placeholder(label: str, value: str, keyed) -> str:
    """*value*'s placeholder: the plain one, or with *keyed* its fingerprint; *keyed* a string
    (the reads engine's run id) salts it by that and *label* (C4237), so it compares only
    within that run and that kind of secret."""
    if not keyed:
        return PLACEHOLDER.format(label=label)
    salt = f"{keyed}\x00{label}" if isinstance(keyed, str) else ""
    return KEYED_PLACEHOLDER.format(label=label, fp=fingerprint(value, salt))

#: **Positional** redaction: the token that occupies a secret's syntactic slot,
#: whatever its length and whether or not this installation has ever seen it.
#:
#: Value-based redaction alone was measured against the live fleet and covered
#: almost nothing: 14 of 18 stored secrets fall under the 8-character floor —
#: every SNMP community (6 chars) and every plaintext router password (7). The
#: floor cannot simply be lowered, because redacting a 6-character string
#: wherever it appears would corrupt ordinary config text. Position is the
#: discriminator the length never was: ``community X RO`` tells you X is a
#: secret no matter what X is.
#:
#: It also covers what the store has never seen — a device not yet onboarded,
#: a list not yet extracted, a password typed into chat — which value-based
#: redaction cannot reach by construction.
#:
#: The captured value, shared by every pattern below so the rule is stated once.
#:
#: A value cannot begin with these. Found in a real log line:
#:
#:     show running-config | include snmp-server community [in /home/…:2613]
#:
#: An operator *searching* for the community — no value present — and the token
#: the pattern ate was the log formatter's own ``[in``. Masking it corrupted
#: the line without protecting anything. A config keyword named with nothing
#: after it is a mention, not a setting, and the next token belongs to someone
#: else.
#
#: A value MAY be a placeholder already there (C743, 2026-10-13). Refusing every `<` made a
#: second pass backtrack: on `secret 9 <redacted:x>` the optional type number was given up and
#: `9` taken as the value, and on `snmp-server host <ip> version 2c <redacted:x>` the optional
#: clauses were given up and `version` taken. The greedy match now lands on the placeholder,
#: which `_replace` leaves alone, so masking twice changes nothing; the archive steps' check
#: (mask again, compare) reported a leak on every typed secret line until then.
#
#: A MENTION is words closed in angle brackets, ending a token: `<string>`, `<jinja>`, or
#: adopt's own `<its same password>` (C4724, 2027-01-01), written in place of a value, never a
#: value. Any other token beginning with `<` is a value and is masked: `secret 0 <abc123` and
#: `community <abc RO` left their values in clear when every `<` was refused, and masking by
#: resemblance is the safe side.
#: A type number or key number followed by a mention is not a value either: without that, a
#: guard's `secret 9 <value>` gave up its optional type number and masked the `9`, drawing
#: "secret <redacted:…> <value>". Such a line is left whole.
_MENTION = r"<(?!(?:redacted|missing-secret)[:>])[^<>\r\n]*>(?!\S)"
_NOT_A_VALUE = r"(?![\[\]|>(){}])(?!" + _MENTION + r")(?![0-9]+[ \t]+" + _MENTION + r")"
_VALUE = r"(" + _NOT_A_VALUE + r"\S+)"

#: A value read to its line's end (C2085, 2026-10-28): its first character as `_VALUE`'s (the
#: same refusals, a placeholder allowed), then every character to the line's end, spaces and
#: tabs included, never a line end (`\r` or `\n`). For a TACACS+ or RADIUS key whose command
#: ends with it: IOS reads "spaces within and at the end of the key" as part of it (Cisco's
#: Security Command Reference, `tacacs-server key`, `radius-server key`, `radius-server host`,
#: `key (config-radius-server)`), so a first word alone left the rest of the key in clear.
_VALUE_TO_EOL = r"(" + _NOT_A_VALUE + r"\S[^\r\n]*)"

#: Such a key's encryption type, read two ways (C2085). A hidden (`7`) or AES (`6`) key is one
#: token, its form has no spaces: `_KEY_HIDDEN` then `_VALUE`. A clear key, `0` or no type, runs
#: to the line's end: `_KEY_CLEAR` then `_VALUE_TO_EOL`, never where a `6` or `7` with a value
#: after it stands (that is the hidden form's). The documented types are 0, 6 and 7, one digit:
#: any other digit leading the key is the key's own first character, masked with it.
_KEY_HIDDEN = r"[67][ \t]+"
_KEY_CLEAR = r"(?:0[ \t]+|(?![67][ \t]+\S))"

#: `radius-server host <host> …` or an AAA group's `server-private <host> …`, up to its key:
#: any options between (they are many and differ by release), and the FIRST bare `key` on the
#: line is the carrier, so a key holding the word `key` is masked whole. A test user's name is
#: read with `username`, so a user named `key` keeps its name (C2074's case).
#:
#: The key-wrap keys that come before the key (`key-wrap encryption-key <k>
#: message-auth-code-key <k>`, C2098) are read the same way, each keyword with its value, so a
#: key-wrap key is never taken for the carrier; each is masked by its own rule (`key_wrap_*`,
#: below). Each key's optional one-digit type is read as its rule reads it (`_KW_ENC_TYPE`,
#: `_KW_MAC_TYPE`): a type only when the token after it is not the keyword that follows the key,
#: so the host rule and the key-wrap rules never read one token two ways (a `7 key` read here
#: as a type and a code key named `key` would make a later `Key` inside the server's key the
#: carrier, and print the server key's first words).
_KW_ENC_TYPE = r"(?:[0-9][ \t]+(?!message-auth-code-key(?!\S)))?"
_KW_MAC_TYPE = r"(?:[0-9][ \t]+(?!(?:format|key)(?!\S)))?"
_RADIUS_HOST_KEY = (r"(?i)\b((?:radius-server[ \t]+host|server-private)[ \t]+\S+"
                    r"(?:[ \t]+(?:username[ \t]+\S+"
                    r"|encryption-key[ \t]+" + _KW_ENC_TYPE + r"\S+"
                    r"|message-auth-code-key[ \t]+" + _KW_MAC_TYPE + r"\S+"
                    r"|(?!(?:key|username|encryption-key|message-auth-code-key)(?!\S))\S+))*"
                    r"[ \t]+key[ \t]+")

#: `tacacs-server host <host> … key …` (C2097, 2026-10-29): the options between the host and the
#: key (`port N`, `timeout N`, `single-connection`, `nat`) are any tokens but `key`, and the
#: FIRST bare `key` is the carrier, so a key holding the word `key` is masked whole.
_TACACS_HOST_KEY = (r"(?i)\b(tacacs-server[ \t]+host[ \t]+\S+"
                    r"(?:[ \t]+(?!key(?!\S))\S+)*[ \t]+key[ \t]+")

#: A credential's type before its value: IOS's number (`0`, `5`, `7`, `8`, `9`) or a named
#: hash (EOS's `sha512`, C2528), each optional; a word that is no such type is the value.
_HASH_TYPE = r"(?:(?:\d+|sha512|sha256|md5)[ \t]+)?"

#: Each entry captures (prefix, secret, suffix); only the middle is replaced.
_POSITIONAL = (
    # C2085 (2026-10-28): the TACACS+ and RADIUS keys whose command ends with the key, read to
    # the line's end (`_VALUE_TO_EOL`), each in its two type forms (`_KEY_CLEAR`, `_KEY_HIDDEN`).
    # FIRST in this table: a value read to the line's end may hold words another rule reads
    # (`radius-server key my key-string x` read by `key_string` first gave the parsers `x`, then
    # this rule a value holding `x`'s reference), so it is taken whole before any rule looks in
    # it, and later rules see one placeholder. Carriers, from Cisco's IOS and IOS XE Security
    # Command Reference: `tacacs-server key {0|6|7} <k>` ("All leading spaces are ignored;
    # spaces within and at the end of the key are not") and `radius-server key {0|6|7} <k>`
    # (the same), nothing after;
    # `radius-server host … [key <k>]` ("Always configure the key as the last item"); an AAA
    # group's `server-private … [key [0|6|7] <k>]`, RADIUS's and TACACS+'s, the key last in
    # both; a `radius server` block's `key {0|6|7} <k>` (`key (config-radius-server)`, the
    # spaces sentence), a `tacacs server` block's `key [0|6|7] <k>` and an ISAKMP client
    # group's `key <name>`, each its line's last item; a RADIUS block's `pac key [0|6|7] <k>`
    # ("a line specifying the unencrypted (clear-text) server key", last). And `tacacs-server
    # host … key [0|7] <k>` (C2097, 2026-10-29), whose syntax puts `[nat] [port [integer]]
    # [single-connection] [timeout [integer]]` after `[key string]`: whether IOS reads a key
    # holding spaces to the line's end there or stops at an option is unmeasured (the register's
    # one measurement is a device's), so its clear form is read to the line's end, which masks
    # every word of the key either way: refusing by resemblance is safe, allowing is not. The
    # cost: an option typed after a clear key (`key <k> port 49`) is masked with it, and the
    # parsers keep it inside the key's reference, rendered back byte for byte; a hidden key is
    # one token, its options kept. NOT here: a dynamic-author `server-key [0|7] <word>`, one
    # word, and `client … server-key <k> [vrf X]`.
    ("shared_key", re.compile(
        r"(?i)\b((?:tacacs-server|radius-server)[ \t]+key[ \t]+" + _KEY_CLEAR + r")"
        + _VALUE_TO_EOL + r"()")),
    ("shared_key", re.compile(
        r"(?i)\b((?:tacacs-server|radius-server)[ \t]+key[ \t]+" + _KEY_HIDDEN + r")"
        + _VALUE + r"()")),
    ("server_host_key", re.compile(_RADIUS_HOST_KEY + _KEY_CLEAR + r")" + _VALUE_TO_EOL + r"()")),
    ("server_host_key", re.compile(_RADIUS_HOST_KEY + _KEY_HIDDEN + r")" + _VALUE + r"()")),
    ("server_host_key", re.compile(_TACACS_HOST_KEY + _KEY_CLEAR + r")" + _VALUE_TO_EOL + r"()")),
    ("server_host_key", re.compile(_TACACS_HOST_KEY + _KEY_HIDDEN + r")" + _VALUE + r"()")),
    # A RADIUS server block's `pac key [0|6|7] <k>`, a line of its own. Leading its line, so a
    # host line's `… pac key <k>` is `server_host_key`'s alone (two rules reading one value
    # would name it twice to the parsers and the config check).
    ("pac_key", re.compile(
        r"(?im)^([ \t]*pac[ \t]+key[ \t]+" + _KEY_CLEAR + r")" + _VALUE_TO_EOL + r"()")),
    ("pac_key", re.compile(
        r"(?im)^([ \t]*pac[ \t]+key[ \t]+" + _KEY_HIDDEN + r")" + _VALUE + r"()")),
    # A bare `key [0|6|7] <k>` leading its line: a `tacacs server` or `radius server` block's
    # key, an ISAKMP client group's. Indented, as a block's child prints, or unindented with
    # its type (a program's line stripped, `key 7 <hex>`): an unindented `key <word>` is as
    # often a name or prose (the break-glass preview's operand "key fingerprint" was masked
    # by the first form of this rule), and `key chain <name>` and `key config-key …` lead
    # unindented lines. Never a key chain's `key <N>` (a line that is the number alone, its
    # ID), nor an assignment (`    key = …`, a traceback's source line in a log). A server key
    # that is digits alone, typed with no type number, is a key chain's line by its shape, and
    # one beginning `=` an assignment's, so neither is masked here (the digits alone are
    # `server_block_key`'s, inside a server block). Nor an indented `key config-key …`, whose
    # value is `config_key`'s (C2074).
    ("server_key", re.compile(
        r"(?im)^((?:[ \t]+key[ \t]+(?!\d+\s*$|=|config-key\b)" + _KEY_CLEAR
        + r"|key[ \t]+0[ \t]+))" + _VALUE_TO_EOL + r"()")),
    ("server_key", re.compile(
        r"(?im)^([ \t]*key[ \t]+" + _KEY_HIDDEN + r")" + _VALUE + r"()")),
    # C2098 (2026-10-28): a RADIUS server's key-wrap keys, each its own value: the key
    # encryption key and the message authentication code key. On a host line, Cisco's IOS
    # Security Command Reference (`radius-server host`): `… [key-wrap encryption-key
    # encryption-key message-auth-code-key encryption-key [format {ascii | hex}] | pac] [key
    # encryption-key]`, before the server's key, which is last; in a `radius server` block, a
    # child line, with a type (Cisco's "Configure RADIUS KeyWrap in ISE", document 222863:
    # `key-wrap encryption-key 0 <k> message-auth-code-key 0 <k> format ascii`). Each key is one
    # token, as its form is: a keyword follows the first, and `format` or the server's `key` may
    # follow the second (16 and 20 characters, the same document). An optional one-digit type
    # (C745's rule), taken only when the token after it is not the keyword that follows the key:
    # a one-digit key read as a type would mask the keyword and print the key (`isakmp_key`'s
    # case); the value itself is never refused for its resemblance. AFTER the keys read to the
    # line's end: a server key typed before the key-wrap clause runs over it and is one value.
    # The code key's rule names its keyword alone and runs first, so the encryption key's rule
    # (which needs `key-wrap` before it) can never take that keyword for a missing key and
    # leave the code key after it unread.
    ("key_wrap_mac_key", re.compile(
        r"(?i)\b(message-auth-code-key[ \t]+" + _KW_MAC_TYPE + r")" + _VALUE + r"()")),
    ("key_wrap_encryption_key", re.compile(
        r"(?i)\b(key-wrap[ \t]+encryption-key[ \t]+" + _KW_ENC_TYPE + r")" + _VALUE + r"()")),
    ("snmp_community", re.compile(
        r"(?i)\b(snmp-server[ \t]+community[ \t]+)" + _VALUE + r"()")),
    # `snmp-server host <ip> [vrf X] [traps|informs] [version {1|2c|3 [auth|
    # noauth|priv]}] <community>`. The optional clauses have to be spelled
    # out, because the pattern that only knew about `version` masked the wrong
    # token on the trap/inform forms and left the community in the clear:
    #
    #   snmp-server host <ip> traps version 2c secretcomm
    #     -> snmp-server host <ip> <redacted:snmp_community> version 2c secretcomm
    #
    # Masking a keyword while publishing the secret beside it is worse than
    # not masking at all — the line looks handled.
    ("snmp_community", re.compile(
        r"(?i)\b(snmp-server[ \t]+host[ \t]+\S+"
        r"(?:[ \t]+vrf[ \t]+\S+)?"
        r"(?:[ \t]+(?:traps|informs))?"
        r"(?:[ \t]+version[ \t]+\S+(?:[ \t]+(?:auth|noauth|priv))?)?"
        r"[ \t]+)" + _VALUE + r"()")),
    # `privilege N` and `algorithm-type X` are both optional, may appear in
    # either order, and either may be absent. The first version allowed only
    # `privilege N`, so
    #     username admin privilege 15 algorithm-type scrypt secret <pw>
    # — the exact line the credential rotation sends — matched nothing and the
    # live password would have reached the log in clear. Caught by a test that
    # generates a password and asserts the redactor can mask it, before any
    # device was touched.
    # C2528 (2026-11-25): Arista EOS's `username <u> [privilege N] [role <r>] secret
    # [0|5|sha512] <hash>` and `enable secret [0|5|sha512] <hash>`, whose `role` option and
    # named hash type the IOS rule did not read, so the line passed whole.
    ("user_password", re.compile(
        r"(?i)\b(username[ \t]+\S+"
        r"(?:[ \t]+(?:privilege[ \t]+\d+|algorithm-type[ \t]+\S+|role[ \t]+\S+))*"
        r"[ \t]+(?:password|secret)[ \t]+" + _HASH_TYPE + r")" + _VALUE + r"()")),
    ("enable_secret", re.compile(
        r"(?i)^([ \t]*enable[ \t]+(?:password|secret)[ \t]+" + _HASH_TYPE + r")" + _VALUE + r"()",
        re.M)),
    # C2528: Aruba AOS-CX's `user <u> group <g> password ciphertext <blob>` and HPE ProCurve's
    # `password {manager|operator} [user-name <u>] {sha1|plaintext} "<hash>"`, a local
    # account's credential each, under the same label.
    ("user_password", re.compile(
        r"(?i)\b(user[ \t]+\S+(?:[ \t]+group[ \t]+\S+)?[ \t]+password[ \t]+(?:ciphertext|plaintext)[ \t]+)"
        + _VALUE + r"()")),
    ("user_password", re.compile(
        r"(?i)\b(password[ \t]+(?:manager|operator)(?:[ \t]+user-name[ \t]+\S+)?"
        r"[ \t]+(?:sha1|sha256|plaintext)[ \t]+)" + _VALUE + r"()")),
    ("key_string", re.compile(
        r"(?i)\b(key-string[ \t]+(?:\d+[ \t]+)?)" + _VALUE + r"()")),
    # `pre-shared-key`, in every documented form (C2074, 2026-10-28;
    # tests/test_redact_ios_shapes.py): an ISAKMP keyring's `pre-shared-key {address <IPv4>
    # [<mask>] | address ipv6 <prefix> | ipv6 <prefix> | hostname <name>} key [N] <k>`, and an
    # IKEv2 keyring peer's `pre-shared-key [local|remote] [0|6] {<k> | hex <hex>}`. The first
    # form of this rule knew only `address <IPv4> key`: it masked the mask, the IPv6 prefix or
    # `hostname`, and IKEv2's `local`, type or `hex`, and printed the key. The value is never
    # one of those keywords (a one-digit key is the value, never a type).
    ("pre_shared_key", re.compile(
        r"(?i)\b(pre-shared-key[ \t]+"
        r"(?:(?:address[ \t]+(?:ipv6[ \t]+)?\S+(?:[ \t]+\S+)?|(?:ipv6|hostname)[ \t]+\S+)"
        r"[ \t]+key[ \t]+|key[ \t]+|(?:local|remote)[ \t]+)?(?:[0-9][ \t]+)?(?:hex[ \t]+)?)"
        r"(?!(?:address|hostname|ipv6|local|remote|hex)\b)" + _VALUE + r"()")),
    # C2074 (2026-10-28): the IOS credential shapes still in clear after C745, each found so by a
    # planted line (tests/test_redact_ios_shapes.py holds every form), bound by C745's three
    # rules below (`[ \t]` between tokens, a one-digit type, every shape named by its carrier).
    # (A TACACS+ server's key on its host line, `tacacs-server host <host> … key [0|7] <k>`, is
    # at the table's head with `radius-server host`'s and `server-private`'s, C2097.)
    # A RADIUS dynamic-authorization client's key (`aaa server radius dynamic-author`):
    # `client <host> [vrf X] server-key [0|7] <k> [vrf X]`, or a `server-key [0|7] <k>` line.
    # Named by its carrier (a client, or the line's start), so a word such as
    # `console-server-key` is never read as one.
    ("dynamic_author_key", re.compile(
        r"(?im)((?:^[ \t]*|\bclient[ \t]+\S+(?:[ \t]+vrf[ \t]+\S+)?[ \t]+)"
        r"server-key[ \t]+(?:[0-9][ \t]+)?)" + _VALUE + r"()")),
    # `key config-key password-encrypt <k>`: the master key type 6 passwords are encrypted
    # with. `server_key` refuses `config-key`, so an indented line keeps its keyword and loses
    # its value whichever runs first.
    ("config_key", re.compile(
        r"(?i)\b(key[ \t]+config-key[ \t]+password-encrypt[ \t]+)" + _VALUE + r"()")),
    # `ip nhrp authentication <s>` and `ipv6 nhrp authentication <s>` (an NHRP network's
    # string, DMVPN over IPv4 or IPv6).
    ("nhrp_authentication", re.compile(
        r"(?i)\b(ip(?:v6)?[ \t]+nhrp[ \t]+authentication[ \t]+)" + _VALUE + r"()")),
    # C2201: VTP's domain password, `vtp password <p> [hidden | secret]` (Catalyst switch
    # command references; `secret` takes the encrypted form), which passed in clear here and
    # only the egress mask caught. A one-digit word before another value is read as a type,
    # as the other carriers' are, so no value is left after it.
    ("vtp_password", re.compile(
        r"(?i)\b(vtp[ \t]+password[ \t]+(?:[0-9][ \t]+)?)" + _VALUE + r"()")),
    # An IKEv2 profile's `authentication {local|remote} pre-share key [0|6] <k>` (its keyring's
    # `pre-shared-key` lines are `pre_shared_key`'s; `pre-share` with no `key` names none).
    ("ikev2_pre_share_key", re.compile(
        r"(?i)\b(authentication[ \t]+(?:local|remote)[ \t]+pre-share[ \t]+key[ \t]+"
        r"(?:[0-9][ \t]+)?)" + _VALUE + r"()")),
    # An OSPF virtual link's keys: `area <id> virtual-link <router-id> [authentication …]
    # [hello-interval N] … {authentication-key [0|7] <k> | message-digest-key N md5 [0|7] <k>}`
    # (an interface's are `ospf_key`'s, named by `ip ospf`). The last carrier on the line, then
    # the first (C2200: a line carrying both, which the documented syntax gives as
    # alternatives, kept the first in clear). The first is read only where another carrier
    # follows it, so a line's one key is found once, by the rule before.
    ("ospf_virtual_link_key", re.compile(
        r"(?i)\b(area[ \t]+\S+[ \t]+virtual-link[ \t]+\S+(?:[ \t]+\S+)*[ \t]+"
        r"(?:authentication-key|message-digest-key[ \t]+\d+[ \t]+md5)[ \t]+(?:[0-9][ \t]+)?)"
        + _VALUE + r"()")),
    ("ospf_virtual_link_key", re.compile(
        r"(?i)\b(area[ \t]+\S+[ \t]+virtual-link[ \t]+\S+(?:[ \t]+\S+)*?[ \t]+"
        r"(?:authentication-key|message-digest-key[ \t]+\d+[ \t]+md5)[ \t]+(?:[0-9][ \t]+)?)"
        + _VALUE + r"()(?=[^\r\n]*?[ \t](?:authentication-key|message-digest-key)[ \t])")),
    # OSPFv3's IPsec keys, named by `ipsec spi N` wherever it is configured (an interface's
    # `ipv6 ospf` or `ospfv3`, an area's, a virtual link's): `authentication ipsec spi N
    # {md5|sha1} [0|7] <key>`, and `encryption ipsec spi N esp {des|3des|aes-cbc
    # {128|192|256}} [0|7] <key> {md5|sha1} [0|7] <key>`, whose two keys are each masked
    # (`esp null` has the authentication key only). The authentication rule's prefix holds
    # the encryption key as one token, masked or not, so either rule may run first.
    ("ospfv3_ipsec_encryption_key", re.compile(
        r"(?i)\b(encryption[ \t]+ipsec[ \t]+spi[ \t]+\d+[ \t]+esp[ \t]+"
        r"(?:3des|des|aes-cbc[ \t]+\d+)[ \t]+(?:[0-9][ \t]+)?)" + _VALUE + r"()")),
    ("ospfv3_ipsec_authentication_key", re.compile(
        r"(?i)\b((?:authentication[ \t]+ipsec[ \t]+spi[ \t]+\d+"
        r"|encryption[ \t]+ipsec[ \t]+spi[ \t]+\d+[ \t]+esp[ \t]+"
        r"(?:null|(?:3des|des|aes-cbc[ \t]+\d+)[ \t]+(?:[0-9][ \t]+)?\S+))"
        r"[ \t]+(?:md5|sha1)[ \t]+(?:[0-9][ \t]+)?)" + _VALUE + r"()")),
    # A server block's key written as digits alone with no type (`radius server <name>`,
    # `tacacs server <name>`, an ISAKMP client group): by its line alone it is a key chain's
    # `key <N>`, an ID, which `server_key` refuses. Told apart by its block: the header at a
    # line's start, its indented children, and a child `key <digits>` ending its line. Seen
    # only where the text holds the block (a configuration, a log, typed words); a caller
    # masking one line at a time cannot tell it from a key chain's ID, and leaves it.
    ("server_block_key", re.compile(
        r"(?im)^((?:(?:tacacs|radius)[ \t]+server"
        r"|crypto[ \t]+isakmp[ \t]+client[ \t]+configuration[ \t]+group)[ \t]+\S+[ \t]*\r?\n"
        r"(?:[ \t]+[^\n]*\n)*?[ \t]+key[ \t]+)(\d+)(?=[ \t]*\r?$)()")),
    # C745 (2026-10-28): the IOS credential shapes this table did not know, each found in
    # clear by a planted line (tests/test_redact_ios_shapes.py holds every form). Three rules
    # bind them all:
    #   * `[ \t]`, never `\s`, between a shape's tokens, so a match never crosses a line: a
    #     `\s+` after an optional number reads ` key 1\n  key-string 7 X` as the number 1 and
    #     the value `key-string`;
    #   * an encryption type is ONE digit (`[0-9][ \t]+`: IOS's 0, 6 and 7), so a numeric
    #     clear value (`authentication-key 12345678`) is the value, never a type;
    #   * every shape names its carrier, never a bare `authentication-key`: NTP's
    #     `ntp authentication-key 1 md5 <k>` read by a bare rule gives the key number as the
    #     type and masks `md5`, leaving the key in clear (the trap C1845 named). NTP has its
    #     own rule, after the key number and the algorithm.
    # `ip ospf authentication-key [0|7] <k>` and `ip ospf message-digest-key N md5 [0|7] <k>`
    # (an interface's OSPF keys; `ip ospf authentication key-chain <name>` names a chain, no
    # secret, and is left alone).
    ("ospf_key", re.compile(
        r"(?i)\b(ip[ \t]+ospf[ \t]+(?:authentication-key|message-digest-key[ \t]+\d+[ \t]+md5)"
        r"[ \t]+(?:[0-9][ \t]+)?)" + _VALUE + r"()")),
    # `neighbor <IPv4|IPv6|peer-group> password [0|7] <pw>` (BGP; `mpls ldp neighbor <ip>
    # password` is the same shape and masked by it).
    ("neighbor_password", re.compile(
        r"(?i)\b(neighbor[ \t]+\S+[ \t]+password[ \t]+(?:[0-9][ \t]+)?)" + _VALUE + r"()")),
    # `snmp-server user <user> <group> [remote <host> [udp-port N] [vrf X]] v3 [encrypted] auth
    # {md5|sha} <auth> [priv {des|3des|aes {128|192|256}} <priv>]`: the clauses spelled out, as
    # the trap host's are, so a user or group named `auth` or `sha` is never read as the
    # keyword. The privacy rule's prefix holds the authentication value (masked or not) as
    # one token, so either rule may run first. AES's key size is required, as IOS requires
    # it: optional, `priv aes 128` with nothing after read the size as the value.
    ("snmp_user_auth", re.compile(
        r"(?i)\b(snmp-server[ \t]+user[ \t]+\S+[ \t]+\S+"
        r"(?:[ \t]+remote[ \t]+\S+(?:[ \t]+udp-port[ \t]+\d+)?(?:[ \t]+vrf[ \t]+\S+)?)?"
        r"[ \t]+v3(?:[ \t]+encrypted)?[ \t]+auth[ \t]+(?:md5|sha)[ \t]+)" + _VALUE + r"()")),
    ("snmp_user_priv", re.compile(
        r"(?i)\b(snmp-server[ \t]+user[ \t]+\S+[ \t]+\S+"
        r"(?:[ \t]+remote[ \t]+\S+(?:[ \t]+udp-port[ \t]+\d+)?(?:[ \t]+vrf[ \t]+\S+)?)?"
        r"[ \t]+v3(?:[ \t]+encrypted)?[ \t]+auth[ \t]+(?:md5|sha)[ \t]+\S+"
        r"[ \t]+priv[ \t]+(?:3des|des|aes[ \t]+\d+)[ \t]+)" + _VALUE + r"()")),
    # `crypto isakmp key [0|6] <k> {address <ip> [<mask>] | address ipv6 <prefix> | hostname
    # <name>}`. The value is never `address` or `hostname`: a one-digit key read as a type
    # would otherwise mask the keyword and print the key.
    ("isakmp_key", re.compile(
        r"(?i)\b(crypto[ \t]+isakmp[ \t]+key[ \t]+(?:[0-9][ \t]+)?)"
        r"(?!(?:address|hostname)\b)" + _VALUE + r"()")),
    # (A bare `key [0|6|7] <k>` leading its line, a server block's, is `server_key`, at the
    # table's head with the other keys read to the line's end, C2085.)
    # `standby [N] authentication [text] <s>`, `vrrp N authentication text <s>`, `glbp N
    # authentication text <s>`: the first-hop protocols' clear strings. Their `md5 key-string`
    # forms are `key_string`'s; `md5 key-chain <name>` names a chain and is left alone.
    ("fhrp_authentication", re.compile(
        r"(?i)\b((?:standby|vrrp|glbp)(?:[ \t]+\d+)?[ \t]+authentication[ \t]+"
        r"(?:text[ \t]+|(?!(?:md5|text)\b)))" + _VALUE + r"()")),
    # `ntp authentication-key N <algorithm> [7] <k> [7]`: IOS prints the type AFTER the value
    # (`ntp authentication-key 1 md5 104D000A0618 7`); a type before it is read too.
    ("ntp_key", re.compile(
        r"(?i)\b(ntp[ \t]+authentication-key[ \t]+\d+[ \t]+\S+[ \t]+(?:[0-9][ \t]+)?)"
        + _VALUE + r"()")),
    # A line's password. Not ProCurve's `password {manager|operator} [user-name <u>]
    # {sha1|sha256|plaintext} <hash>` (C4745): its account keyword is no value, and its hash is
    # `user_password`'s. Only the whole shape, its hash present, is left: a bare
    # `password manager` stays masked, since an IOS line's password may be that word.
    ("line_password", re.compile(
        r"(?i)^([ \t]*password[ \t]+(?:\d+[ \t]+)?)"
        r"(?!(?:manager|operator)(?:[ \t]+user-name[ \t]+\S+)?[ \t]+(?:sha1|sha256|plaintext)"
        r"[ \t]+\S)" + _VALUE + r"()", re.M)),
    # `ip http client password [0|7] <secret>` (C477, 2026-10-07): the password `line_password`
    # names only at a line's start, so this one passed every mask and reached intent verbatim.
    ("http_client_password", re.compile(
        r"(?i)\b(ip[ \t]+http[ \t]+client[ \t]+password[ \t]+(?:\d+[ \t]+)?)" + _VALUE + r"()")),
    # C2086 (2026-10-29): the passwords the egress mask caught only by resemblance
    # (`egress_password`), in clear through `redact_text`, so goldens' reads, logs, the archive
    # and the parsers' intent carried them. Each named by its carrier and bound by C745's three
    # rules (`[ \t]` between tokens, a one-digit type, the carrier named), from Cisco's command
    # references: `ip ftp password [type] <password>` (IOS Configuration Fundamentals);
    # IS-IS's `isis password <password> [level-1 | level-2]` (an interface's), `area-password
    # <password> [authenticate snp {validate | send-only}]` and `domain-password <password>
    # [authenticate snp …]` (`router isis`'s; IP Routing: ISIS Command Reference); `l2tp tunnel
    # password [0 | 7] <password>` (a VPDN group's or an L2TP class's; VPDN Command Reference).
    # The value is one token, options after it kept. A type is one digit, taken only when a
    # value that is not the option after it follows (key-wrap's rule, C2098), so a one-digit
    # password before `level-1` or `authenticate` is the value, never a type hiding a keyword.
    ("ftp_password", re.compile(
        r"(?i)\b(ip[ \t]+ftp[ \t]+password[ \t]+(?:[0-9][ \t]+)?)" + _VALUE + r"()")),
    ("isis_password", re.compile(
        r"(?i)\b((?:isis[ \t]+password|area-password|domain-password)[ \t]+"
        r"(?:[0-9][ \t]+(?!(?:level-1|level-2|authenticate)(?!\S)))?)" + _VALUE + r"()")),
    ("l2tp_tunnel_password", re.compile(
        r"(?i)\b(l2tp[ \t]+tunnel[ \t]+password[ \t]+(?:[0-9][ \t]+)?)" + _VALUE + r"()")),
    ("ppp_password", re.compile(
        r"(?i)\b(ppp[ \t]+(?:chap|pap)[ \t]+(?:password|sent-username[ \t]+\S+[ \t]+password)[ \t]+(?:\d+[ \t]+)?)" + _VALUE + r"()")),
    # A URL's user part (C476, 2026-10-05: `https://<user>:<secret>@<host>` in an error left
    # this function unchanged). Any scheme with `user:secret@` loses the whole user part; an
    # http(s) or ftp URL with a user and no password loses it too, because a token is often
    # sent as the user alone. `ssh://git@host` keeps `git`, a name and no secret.
    ("url_userinfo", re.compile(
        r"(\b[a-zA-Z][a-zA-Z0-9+.-]*://)([^/\s:@\"'<>]+:[^/\s@\"'<>]+)(@)")),
    ("url_userinfo", re.compile(
        r"(?i)(\b(?:https?|ftps?)://)([^/\s:@\"'<>]+)(@)")),
    # A SEALED value (C1685, the operator, 2026-10-25: a host read printed the settings file's
    # `enc:v1:` Fernet token, the Anthropic key sealed): ciphertext is a secret's own form, so
    # it is masked as the clear value is, by its shape. One rule, the token's: the settings
    # store's `enc:v1:` prefix and an inventory's encrypted column (`devices.csv`) hold the
    # same Fernet token, so `enc:v1:` is kept and the token after it masked. A Fernet token is
    # version 0x80 and a timestamp, base64url, so it begins `gAAAAA`, and is at least 100
    # characters with its padding (a 16-byte block, an IV and an HMAC; the shortest, one byte
    # sealed, measured 100: `gAAAAA`, 92 more, `==`).
    ("sealed", re.compile(r"(?<![A-Za-z0-9_-])()(gAAAAA[A-Za-z0-9_-]{80,}={0,2})()")),
)

#: Already redacted, or a marker — replacing these again would nest markers.
_ALREADY = re.compile(r"^<(?:redacted|missing-secret)[:>]")

#: A diff's marked line (C3989): one ``+`` or ``-`` at a line's start (a unified diff's
#: ``+line``, difflib.ndiff's ``+ line``). The positional patterns are anchored at a line's
#: start, so the marker hid the line from them: an enable secret, a type-7 or type-0 line
#: password and a plaintext enable password came through a masked diff unmasked (measured
#: 2026-11-18, the fast-lane correctness review). No IOS line starts with either character, and
#: masking a line that is not a diff's (a ``+++``/``---`` header among them) hides nothing that
#: should show, so every such line is masked as the line after its marker too.
_DIFF_MARKED = re.compile(r"^([+\-])([^\r\n]*)$", re.M)


def _positional(text: str, keyed: bool = False) -> str:
    def _sub(label):
        def _replace(match):
            token = match.group(2)
            if _ALREADY.match(token):
                return match.group(0)
            return match.group(1) + _placeholder(label, token, keyed) + match.group(3)
        return _replace

    for label, pattern in _POSITIONAL:
        text = pattern.sub(_sub(label), text)
    return text


def redact_positional(text: str, keyed: bool = False) -> str:
    """Mask whatever occupies a secret position, regardless of length.

    Structure-preserving: ``snmp-server community`` and the trailing ``RO`` both
    survive, so the model still sees what the line *is*. Idempotent — a token
    that is already a placeholder is left alone. A diff's marked line is masked as the line
    it carries, its marker kept (`_DIFF_MARKED`, C3989).

    An unkeyed answer for a short text is kept (`_POSITIONAL_KEPT`, C4628): the answer is a
    function of the text and the table it was masked by (`_POSITIONAL`, and the plain
    placeholder names only the label), so a text masked before by the same table is answered
    without its patterns. An answer kept under another table is never served: the log canary
    (`canary`) must see a pattern that is gone.
    """
    if not text:
        return text
    kept = not keyed and len(text) <= _POSITIONAL_KEPT_TEXT
    table = _POSITIONAL
    if kept:
        key = hashlib.blake2b(text.encode("utf-8", "surrogatepass"), digest_size=16).digest()
        with _positional_kept_lock:
            got = _POSITIONAL_KEPT.get(key)
        if got is not None and got[0] is table:
            return got[1]
    out = _positional(text, keyed)
    out = _DIFF_MARKED.sub(lambda m: m.group(1) + _positional(m.group(2), keyed), out)
    if kept:
        global _positional_kept_chars
        with _positional_kept_lock:
            if _positional_kept_chars + len(out) > _POSITIONAL_KEPT_CHARS:
                _POSITIONAL_KEPT.clear()
                _positional_kept_chars = 0
            _POSITIONAL_KEPT[key] = (table, out)
            _positional_kept_chars += len(out)
    return out


#: Positional masking's unkeyed answers, by a digest of the text (C4628): History's readers
#: mask the same heal and AI rows again at every run (on the host, 2026-12-22, 7,396 calls and
#: 1.2 s in one 4.2 s build of a network's 14 days). Keyed by digest, so no text it masked is
#: held; at most `_POSITIONAL_KEPT_CHARS` characters of answers, cleared whole past them; a text
#: longer than `_POSITIONAL_KEPT_TEXT` (a configuration) is masked each time, never kept.
_POSITIONAL_KEPT: dict = {}
_POSITIONAL_KEPT_TEXT = 2000
_POSITIONAL_KEPT_CHARS = 4_000_000
_positional_kept_chars = 0
_positional_kept_lock = threading.Lock()


def replace_positional_values(text: str, replace) -> str:
    """Each value in a secret position replaced by ``replace(label, value, prefix)``: the same
    positions `redact_positional` masks, for a caller that keeps the value elsewhere (the
    parsers turn it into a secret reference, C477). A placeholder, or a `__secret__:` marker
    already in the position, is left alone."""
    if not text:
        return text

    def _sub(label):
        def _replace(match):
            token = match.group(2)
            if _ALREADY.match(token) or token.startswith("__secret__:"):
                return match.group(0)
            return match.group(1) + replace(label, token, match.group(1)) + match.group(3)
        return _replace

    for label, pattern in _POSITIONAL:
        text = pattern.sub(_sub(label), text)
    return text


def _label_for(key: str) -> str:
    """``campus:r1:snmp_community_ro`` → ``snmp_community_ro``.

    The model is told a secret is *there* and what kind it is, which is what it
    needs to reason about the config. It is not told the value.
    """
    return key.rsplit(":", 1)[-1] or "secret"


_cache = {"values": None, "at": 0.0}
_cache_lock = threading.Lock()

#: Seconds a built table is reused. Short enough that a rotation or a new
#: extraction is picked up promptly; long enough that a burst of log records
#: does not decrypt the credential store once per line.
CACHE_TTL = 30.0


#: Values held in memory for ONE operation and never in any store (adopt's
#: supplied credential, 2026-09-29): consulted like the stored ones for as
#: long as the operation runs, never cached, never written.
_transient: dict = {}
_transient_lock = threading.Lock()


class transient_secret:
    """``with transient_secret(value, "adopt:supplied"):`` redacts *value* for
    the block's duration. For a secret the tool must not store: the stores feed
    the table, so a value nobody stored would otherwise never be redacted."""

    def __init__(self, value: str, label: str = "transient"):
        self.value, self.label = value or "", label

    def __enter__(self):
        # The same floor as the stores' values: a short value redacted by
        # value corrupts every line that happens to contain it. What keeps a
        # short one out of a log is that no path formats it into a message.
        if self.value and len(self.value) >= MIN_REDACTABLE:
            with _transient_lock:
                _transient[self.value] = self.label
        return self

    def __exit__(self, *exc):
        with _transient_lock:
            _transient.pop(self.value, None)
        return False


def _with_transient(values: dict) -> dict:
    with _transient_lock:
        if not _transient:
            return values
        return {**values, **_transient}


def invalidate_cache() -> None:
    """Drop the cached table — call after writing a secret."""
    with _cache_lock:
        _cache["values"] = None
        _cache["at"] = 0.0


def known_secret_values() -> dict:
    """``{value: label}`` for every secret this installation holds. Cached.

    **Every list**, not the active one: a payload is redacted for what it
    contains, and which network a secret belongs to does not change whether it
    should leave the process. Same reasoning as
    ``hostvars.assert_no_secret_values()`` — a guard narrowed by list fails
    open when the narrowing is wrong.
    """
    with _cache_lock:
        if (_cache["values"] is not None
                and time.monotonic() - _cache["at"] < CACHE_TTL):
            return _with_transient(_cache["values"])

    out = {}
    try:
        from modules.credentials import get_template_secret, list_template_secrets
        for entry in list_template_secrets():
            value = get_template_secret(entry["name"])
            if value and len(value) >= MIN_REDACTABLE:
                out[value] = _label_for(entry["name"])
    except Exception as exc:                  # noqa: BLE001
        # Counted, not just logged. An unreadable credential store means
        # secrets are NOT being redacted, and the filter never raises — so
        # without this, health() reports "healthy" while the table is empty.
        _note_failure(exc)
        log.error("redact: could not read template secrets (%s) — "
                  "payload will NOT be redacted for them", exc)

    # Device credentials never pass through the template-secret store, and
    # `show running-config` is not the only way they surface: a failed login
    # message or a connection error can echo one back.
    try:
        from modules.config import key_never_made
        from modules.credentials import device_credential_values
        # C4218: the device store's reader imports `modules.device`, whose cipher is made at
        # import through the one key producer; inside a read it opens the key, never makes it.
        # A store with nothing sealed needs none; a template secret sealed with no key is
        # refused above (`config.key_creation_refusal`) and counted.
        with key_never_made():
            held = device_credential_values()
        for value, label in held.items():
            if value and len(value) >= MIN_REDACTABLE:
                out.setdefault(value, label)
    except Exception as exc:                  # noqa: BLE001
        log.debug("redact: device credentials unavailable (%s)", exc)

    with _cache_lock:
        _cache["values"] = out
        _cache["at"] = time.monotonic()
    return _with_transient(out)


#: Compiled alternations by the exact ``{value: label}`` mapping they were built from (the
#: overnight speed pass, 2026-11-17: an incident page called `redact_text` 1,120 times and
#: rebuilt the same pattern each time, 1.24 s of its 1.56 s build, measured by cProfile on the
#: host). Keyed by every value and label, so a secret added, rotated or removed is a new key
#: and compiles afresh; a few keys kept (the table, with or without transient values).
_COMPILED: dict = {}
_COMPILED_KEPT = 8
_compiled_lock = threading.Lock()


def _compile(values: dict):
    """One alternation, longest first, so a longer secret wins over a prefix."""
    if not values:
        return None, {}
    key = frozenset(values.items())
    with _compiled_lock:
        got = _COMPILED.get(key)
    if got is not None:
        return got, values
    ordered = sorted(values, key=len, reverse=True)
    pattern = re.compile(
        f"(?<!{_TOKEN_CHAR})(" + "|".join(re.escape(v) for v in ordered)
        + f")(?!{_TOKEN_CHAR})")
    with _compiled_lock:
        if len(_COMPILED) >= _COMPILED_KEPT:
            _COMPILED.clear()
        _COMPILED[key] = pattern
    return pattern, values


def redact_text(text: str, values: dict = None, *, keyed: bool = False) -> str:
    """Redact *text* both ways: by known value, and by syntactic position.

    The two are complementary and neither subsumes the other. Value-based
    catches a secret wherever it appears — in prose, a diff, an error message —
    but only if this installation holds it and it clears the length floor.
    Positional catches anything in a secret's slot, including secrets never
    extracted and secrets too short to match safely, but only where the
    surrounding syntax is recognised.

    Positional runs first so that value-based cannot re-wrap a placeholder.

    *keyed* draws each placeholder with its value's `fingerprint` (`KEYED_PLACEHOLDER`): the
    reads engine's answers, so two answers compared tell different secrets apart (C3886); a
    string salts every fingerprint by it and the secret's label (the engine's run id, C4237).
    """
    if not text:
        return text
    text = redact_positional(text, keyed)

    values = known_secret_values() if values is None else values
    pattern, table = _compile(values)
    if pattern is None:
        return text
    return pattern.sub(
        lambda m: _placeholder(table.get(m.group(1), "secret"), m.group(1), keyed), text)


def redact_payload(payload, values: dict = None):
    """Walk a request payload and redact every string in it.

    Structure-preserving: dicts, lists, tuples and strings. Anything else is
    returned unchanged, so a client object or a number passes through.

    The table is resolved **once** per call and threaded down, because a deep
    payload would otherwise decrypt the whole credential store per string.
    """
    values = known_secret_values() if values is None else values

    def _walk(node):
        if isinstance(node, str):
            return redact_text(node, values)
        if isinstance(node, dict):
            return {k: _walk(v) for k, v in node.items()}
        if isinstance(node, list):
            return [_walk(v) for v in node]
        if isinstance(node, tuple):
            return tuple(_walk(v) for v in node)
        return node

    return _walk(payload)


# ---------------------------------------------------------------------------
# The egress boundary (C1654): what leaves the host, never what Mercury stores
# ---------------------------------------------------------------------------

#: The shapes `redact_text` leaves in clear because its positions are anchored where a
#: configuration puts them (C1654, measured 2026-10-24: a log line quoting `enable secret 9
#: $9$…` mid-line, a bare `$1$…` hash; and a key or password with no carrier `_POSITIONAL`
#: names, such as a peer's `password 7 <hex>` or `key 1 md5 <x>` in prose. C745's shapes, the
#: neighbor password, OSPF and NTP keys and SNMPv3 users among them, are `_POSITIONAL`'s since
#: 2026-10-28, as are C2074's, a server's key on its host line and an OSPF virtual link's
#: among them, so a placeholder here keeps their label). Applied ONLY to a payload leaving the
#: host (Phase 8's gateway), never to a golden or a store, so it may over-mask: a word after
#: "password" in prose is masked too, which costs the model a word and leaks nothing.
#: Addresses and hostnames are never masked. Each entry captures (prefix, secret, suffix).
_EGRESS = (
    # A secret or password anywhere on a line, an optional type number before it.
    ("egress_password", re.compile(
        r"(?i)\b((?:secret|password)[ \t]+(?:\d+[ \t]+)?)" + _VALUE + r"()")),
    # `key N <x>` anywhere (authentication-key, message-digest-key, key 7, ntp's
    # authentication-key N md5 <x>), an optional algorithm and type before the value.
    ("egress_key", re.compile(
        r"(?i)\b(key[ \t]+\d+[ \t]+(?:(?:md5|sha\S*|hmac-\S+)[ \t]+)?(?:\d+[ \t]+)?)" + _VALUE + r"()")),
    # SNMPv3 `auth <md5|sha…> <x>` and `priv <des|3des|aes [N]> <x>`.
    ("egress_snmp_auth", re.compile(
        r"(?i)\b(auth[ \t]+(?:md5|sha\S*)[ \t]+)" + _VALUE + r"()")),
    ("egress_snmp_priv", re.compile(
        r"(?i)\b(priv[ \t]+(?:des|3des|aes)(?:[ \t]+\d+)?[ \t]+)" + _VALUE + r"()")),
    # A hash-shaped token wherever it stands: crypt's $1$ (MD5), $5$ (SHA-256), and IOS's $8$
    # (PBKDF2), $9$ (scrypt), $14$ (the type 5 successor).
    ("egress_hash", re.compile(
        r"()(?<![A-Za-z0-9_$])(\$(?:1|5|8|9|14)\$[^\s'\"<>]+)()")),
    # Show output's own label forms (the AI's reads' review, 2026-11-14; defence in depth under
    # the AI's positive allowlist): `Password: x`, `VTP Password: x`, `Preshared key = x`,
    # `Key-string: x`, a `Username: u  Password: x` pair's password.
    ("egress_labelled", re.compile(
        r"(?i)\b((?:password|passwd|secret|pre-?shared[ -]key|key-string|auth(?:entication)?"
        r"[ -]key)\s*[:=]\s*)" + _VALUE + r"()")),
    # HSRP's, VRRP's and GLBP's authentication text: `Authentication text, string "x"`,
    # `Authentication MD5, key-string "x"`, `Authentication text "x"`.
    # Its value is quoted, or the line's last word (a configuration line's `key-string 7 <x>`
    # is left to the positional mask, which knows its type number).
    ("egress_fhrp_auth", re.compile(
        r"(?im)\b(authentication\b[^\r\n\"]{0,40}\b(?:string|text|key-string)\s*,?\s*)"
        r"(\"[^\"\r\n]*\"|" + _VALUE[1:-1] + r"(?=[ \t]*$))()")),
    # `show crypto isakmp key`'s table row: a keyring's name, an address (or prefix), then the
    # key, the line's last and only token, each column set apart by two spaces or more (a table,
    # never a YAML list item or a sentence).
    ("egress_isakmp_key", re.compile(
        r"(?im)^(\s*[A-Za-z][\w.-]*[ \t]{2,}(?:\d{1,3}(?:\.\d{1,3}){3}|"
        r"[0-9a-f]{0,4}(?::[0-9a-f]{0,4}){2,7})(?:/\d{1,3})?[ \t]{2,})" + _VALUE + r"([ \t]*)$")),
)


def redact_egress(text: str, values: dict = None) -> str:
    """Mask *text* for a payload leaving the host (C1654): `redact_text` (by position and by
    known value), then every secret, password and key value anywhere on a line, SNMPv3's
    auth and priv values, and every hash-shaped token. Idempotent: a placeholder is left
    alone. Never applied to what Mercury stores (goldens stay verbatim), but for the evidence
    pack's intent difference lines (`evidence_pack.intent_lines`, the operator's order of
    2026-10-29), kept only to be read and sent, never restored from, and a commit message in a
    list's repository (`repo.masked_message`, C2059), which is pushed to its remote and never
    rewritten."""
    if not text:
        return text
    text = redact_text(text, values)

    def _sub(label):
        def _replace(match):
            token = match.group(2)
            if _ALREADY.match(token):
                return match.group(0)
            return match.group(1) + PLACEHOLDER.format(label=label) + match.group(3)
        return _replace

    for label, pattern in _EGRESS:
        text = pattern.sub(_sub(label), text)
    return text


def egress_payload(payload, values: dict = None, *, people: bool = True):
    """`redact_egress` over every string of a payload (dicts, lists, tuples), the table of
    known values resolved once, as `redact_payload` does; then every email-shaped token in any
    string, a key's included, at any depth, replaced by its person's stable label
    (`display_names.labelled`, the one address pattern and the one labeller): the safety net
    under every AI request (C3424, the operator, 2026-11-13: "any email address anywhere in the
    request body becomes a label before it leaves"), so a field no code knows yet carries no
    address either. A label holds no character JSON escapes, so a JSON text it rewrites stays
    JSON. *people* False leaves addresses as they are, for what is no AI request: a
    notification, which names each person by display name before this mask, and a record
    sealed on the host whose pages draw its people (an SDN snapshot, labelled again when the
    gateway sends it)."""
    from modules.display_names import labelled

    values = known_secret_values() if values is None else values
    person = labelled if people else (lambda text: text)

    def _walk(node):
        if isinstance(node, str):
            return person(redact_egress(node, values))
        if isinstance(node, dict):
            return {(person(k) if isinstance(k, str) else k): _walk(v)
                    for k, v in node.items()}
        if isinstance(node, list):
            return [_walk(v) for v in node]
        if isinstance(node, tuple):
            return tuple(_walk(v) for v in node)
        return node

    return _walk(payload)


# ── what a person types (C2340) ──────────────────────────────────────────────────────────────
#
# A person writes a secret in prose, not in a configuration's positions: "the password is X",
# "set its password to X", "password: X", "the password for edge1 is X", "api key X". The egress
# shapes take the one word after "password" or "secret" as its value, so each of those sent X
# (measured 2026-11-03: 15 of 18 prose shapes). So typed text is masked by the clause's SHAPE,
# not by its members: after a secret word, up to the clause's end (".", ";", ",", "!" or "?"
# before a space, or the line's end), the value's slots are masked (the first word that is not
# a connective, and the word after "is", "to", "=" or ":"), and so is every credential-shaped
# token (letters with digits, or a symbol). It over-masks a word or two of prose, which costs
# the reader nothing secret; an address stays, as everywhere in the mask. Applied only to what
# a person types (a question, an instruction, a commit message): a configuration is masked by
# its positions (`redact_egress`), whose lines this rule would cost their meaning.

# A secret word standing alone: not inside a URL's user part ("x-access-token:…", which
# `redact_egress` masks whole) nor a hyphenated word ("password-encryption").
_SECRET_WORD = (r"(?<![\w/:@.-])"
                r"(?:password|passwd|passphrase|pwd|pw|secret|community|api[-_ ]?key|token)s?")
_TYPED_WORD = re.compile(r"(?i)" + _SECRET_WORD + r"(?=$|[\s:=])")
_CLAUSE_END = re.compile(r"[.;,!?](?=\s|$)|\n")
_CONNECTIVE = frozenset((
    "is", "was", "are", "be", "to", "set", "now", "the", "a", "an", "of", "for", "new", "as",
    "becomes", "will", "should", "it", "its", "my", "our", "their", "this", "that", "here",
    "=", ":", "-"))
_COPULA = frozenset(("is", "was", "are", "be", "to", "as", "becomes", "=", ":"))
_SYMBOL = re.compile(r"[^\w\s'\-]")
#: The labels only `redact_typed` writes.
TYPED_LABELS = ("typed_secret",)
_TYPED_PLACEHOLDER = PLACEHOLDER.format(label=TYPED_LABELS[0])
_TYPE_NUMBER = re.compile(r"\d{1,2}")
_TYPED_COPULA = re.compile(
    r"(?i)(" + _SECRET_WORD + r"(?:\s*[:=]\s*|\s+(?:is|was|are|be|to|as|becomes|set\s+to)\s+(?:now\s+)?))"
    r"(\S+?)(?=[.;,!?]?(?:\s|$))")


def _is_address(token: str) -> bool:
    import ipaddress
    try:
        ipaddress.ip_interface(token.strip("[]()"))
        return True
    except ValueError:
        return False


def _credential_shaped(token: str) -> bool:
    if _is_address(token):
        return False
    letters = any(ch.isalpha() for ch in token)
    digits = any(ch.isdigit() for ch in token)
    return (letters and digits) or bool(_SYMBOL.search(token))


def _mask_clause(clause: str) -> str:
    """The value slots and credential-shaped tokens of the words after a secret word."""
    parts = []
    for piece in re.split(r"(\s+)", clause):
        # A value glued to its "=" or ":" ("password:X") is the copula, then the value.
        while piece[:1] in (":", "=") and len(piece) > 1:
            parts.append(piece[0])
            piece = piece[1:]
        parts.append(piece)
    out, first_done, after_copula = [], False, False
    for part in parts:
        if not part or part.isspace():
            out.append(part or "")
            continue
        word = part.lower()
        if _ALREADY.match(part) or "<redacted:" in part:
            # A value already masked fills its slot: a pasted line keeps its other words.
            out.append(part)
            first_done, after_copula = True, False
            continue
        if word in _COPULA:
            out.append(part)
            after_copula = True
            continue
        if word in _CONNECTIVE or (not first_done and _TYPE_NUMBER.fullmatch(part)):
            # A pasted line's type number ("password 7 <x>", "secret 5 <x>") names how the
            # value is stored; the value is the word after it.
            out.append(part)
            continue
        slot = not first_done or after_copula
        first_done, after_copula = True, False
        if (slot and not _is_address(part)) or _credential_shaped(part):
            out.append(_TYPED_PLACEHOLDER)
        else:
            out.append(part)
    return "".join(out)


def redact_typed(text: str, values: dict = None) -> str:
    """Mask *text* a person typed, as it leaves the host or is kept where it is pushed
    (`redact_egress`, then each secret word's clause by its shape; C2340). Idempotent."""
    if not text:
        return text
    # A value Mercury holds is masked first, by value, so it keeps its own label.
    values = known_secret_values() if values is None else values
    pattern, table = _compile(values)
    if pattern is not None:
        text = pattern.sub(
            lambda m: PLACEHOLDER.format(label=table.get(m.group(1), "secret")), text)
    # Then the value after a connective, on the words as typed: the positions' mask would
    # take "is" in "password is X" for the value and send X.
    text = _TYPED_COPULA.sub(
        lambda m: m.group(1) + (m.group(2) if _ALREADY.match(m.group(2))
                                else _TYPED_PLACEHOLDER), text)
    text = redact_egress(text, values)
    out, at = [], 0
    for m in _TYPED_WORD.finditer(text):
        if m.start() < at:
            continue
        end = _CLAUSE_END.search(text, m.end())
        stop = end.start() if end else len(text)
        out.append(text[at:m.end()])
        out.append(_mask_clause(text[m.end():stop]))
        at = stop
    out.append(text[at:])
    return "".join(out)


def contains_known_secret(payload) -> list:
    """Labels of any known secret present in *payload*. For tests and audits."""
    values = known_secret_values()
    found = []

    def _walk(node):
        if isinstance(node, str):
            for value, label in values.items():
                if re.search(f"(?<!{_TOKEN_CHAR})" + re.escape(value)
                             + f"(?!{_TOKEN_CHAR})", node):
                    found.append(label)
        elif isinstance(node, dict):
            for v in node.values():
                _walk(v)
        elif isinstance(node, (list, tuple)):
            for v in node:
                _walk(v)

    _walk(payload)
    return sorted(set(found))


# ---------------------------------------------------------------------------
# The log boundary
# ---------------------------------------------------------------------------

class RedactingFilter(logging.Filter):
    """Redact secrets from log records. Attach to the **handler**, not a logger.

    The app log is the third place secrets leave the process, after the model
    API and the HTTP API. It is also the easiest to forget, because nobody
    writes ``log.info(password)`` on purpose — it arrives inside a config dump,
    an exception message, a Netmiko echo, or a diff.

    Attached to the root handler, so it covers every module's own
    ``logging.getLogger(__name__)`` without each having to remember — the same
    reasoning that put redaction at the provider boundary rather than at each
    reader.

    **Fails open, deliberately.** If redaction raises, the record is written
    unredacted rather than dropped. A log that silently loses entries is a
    worse failure than one that occasionally keeps something it should not:
    the first destroys the record of what happened, and this is the file an
    operator reaches for when something has already gone wrong.

    Failing open only stays defensible while the failure is *visible*, so it is
    counted in module state and surfaced by :func:`health` — a one-time log
    line announcing that the log is unreliable is a note written in the medium
    that just became unreliable.
    """

    #: Re-entry guard. The filter calls `known_secret_values()`, which logs on
    #: failure — and that record re-enters the filter, which calls it again.
    #: Unbounded recursion that can hang the process, not merely the tests it
    #: was first seen in. Thread-local because handlers are shared across
    #: threads and a module-level flag would make one thread's redaction
    #: silently skip another's record.
    _local = threading.local()

    def filter(self, record: logging.LogRecord) -> bool:
        if getattr(RedactingFilter._local, "active", False):
            # A record emitted from inside redaction — typically a credential
            # store failure. Skip the VALUE lookup, which is what would recurse,
            # but still redact POSITIONALLY: positional needs no store, and the
            # exception text that brought us here can quote a config line or a
            # ciphertext verbatim. The diagnostic survives, and it survives
            # masked.
            try:
                message = record.getMessage()
                cleaned = redact_positional(message)
                if cleaned != message:
                    record.msg = cleaned
                    record.args = ()
                if record.exc_info or record.exc_text:
                    record.exc_text = redact_positional(
                        record.exc_text
                        or logging.Formatter().formatException(record.exc_info))
                    record.exc_info = None
            except Exception:                 # noqa: BLE001
                pass                          # never lose the diagnostic
            return True
        RedactingFilter._local.active = True
        try:
            values = known_secret_values()
            # Format once here so args are interpolated; a secret is far more
            # often in an arg than in the format string.
            message = record.getMessage()
            cleaned = redact_text(message, values)
            if cleaned != message:
                record.msg = cleaned
                record.args = ()
            if record.exc_info:
                # An exception's text can quote a config line verbatim.
                record.exc_text = redact_text(
                    record.exc_text or logging.Formatter().formatException(
                        record.exc_info), values)
                record.exc_info = None
        except Exception as exc:              # noqa: BLE001
            _note_failure(exc)
        finally:
            RedactingFilter._local.active = False
        return True


# ---------------------------------------------------------------------------
# Failure visibility
# ---------------------------------------------------------------------------

#: Redaction fails open, so the only thing standing between that and a silent
#: leak is somebody noticing. Kept as state rather than only a log line,
#: because a log line saying "the log is unreliable" is written in the medium
#: that just became unreliable.
_failures = {"count": 0, "first_at": "", "last_at": "", "last_error": ""}
_failure_lock = threading.Lock()


def _note_failure(exc: Exception) -> None:
    with _failure_lock:
        first = _failures["count"] == 0
        _failures["count"] += 1
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        _failures["last_at"] = stamp
        _failures["last_error"] = type(exc).__name__
        if first:
            _failures["first_at"] = stamp
    if first:
        logging.getLogger(__name__).error(
            "redact: log redaction FAILED (%s) — records are being written "
            "UNREDACTED. See redaction health in /identity/status.",
            type(exc).__name__)


def health() -> dict:
    """Is outbound redaction working? For diagnostics and health badges."""
    with _failure_lock:
        failures = dict(_failures)
    handlers = _handler_coverage()
    probe = canary_report()
    return {
        # The canary is the authority: it asks whether a record reaching each
        # handler comes out masked, rather than whether a filter is attached.
        "healthy": (failures["count"] == 0 and handlers["unprotected"] == 0
                    and probe["leaking"] == 0),
        "canary_handlers_checked": probe["handlers"],
        "canary_leaking": probe["leaking"],
        "canary_leaking_detail": probe["leaking_detail"],
        "redaction_failures": failures["count"],
        "first_failure_at": failures["first_at"],
        "last_failure_at": failures["last_at"],
        "last_error": failures["last_error"],
        "log_handlers_total": handlers["total"],
        "log_handlers_unprotected": handlers["unprotected"],
        "unprotected_handler_types": handlers["types"],
        # C1493: handlers that discard every record, not counted above.
        "log_handlers_silent": handlers["silent"],
    }


def reset_health() -> None:
    """For tests. Never called by the app."""
    with _failure_lock:
        _failures.update({"count": 0, "first_at": "", "last_at": "",
                          "last_error": ""})


# ---------------------------------------------------------------------------
# Handler coverage
# ---------------------------------------------------------------------------

def _all_handlers() -> list:
    """Every handler attached anywhere, root and named loggers alike."""
    seen, out = set(), []
    loggers = [logging.getLogger()]
    manager = logging.getLogger().manager
    loggers += [lg for lg in manager.loggerDict.values()
                if isinstance(lg, logging.Logger)]
    for logger in loggers:
        for handler in getattr(logger, "handlers", []):
            if id(handler) not in seen:
                seen.add(id(handler))
                out.append(handler)
    return out


def _emits_nothing(handler) -> bool:
    """C1493: a handler that discards every record cannot leak one.

    The HTTP libraries attach a `logging.NullHandler` on import; counting it
    as unprotected drew a false danger row after any late import. Only a
    handler whose `handle` and `emit` are NullHandler's own counts: a subclass
    that overrides either may write somewhere.
    """
    cls = type(handler)
    return (cls.handle is logging.NullHandler.handle
            and cls.emit is logging.NullHandler.emit)


def _emitting_handlers() -> tuple:
    """The handlers that can write a record, and how many were skipped."""
    handlers = _all_handlers()
    emitting = [h for h in handlers if not _emits_nothing(h)]
    return emitting, len(handlers) - len(emitting)


def _handler_coverage() -> dict:
    handlers, silent = _emitting_handlers()
    unprotected = [h for h in handlers
                   if not any(isinstance(f, RedactingFilter) for f in h.filters)]
    return {"total": len(handlers), "unprotected": len(unprotected),
            "types": sorted({type(h).__name__ for h in unprotected}),
            "silent": silent}


#: A line shaped exactly like a secret-bearing config line, with a value that
#: is not a secret anywhere. Pushed through a handler's own filter chain to ask
#: the only question that matters: *does a record reaching THIS handler come out
#: masked?* Inspecting `handler.filters` answers a weaker question — a filter
#: can be present and disabled, shadowed by an earlier filter returning False,
#: or installed on a handler that was later replaced.
#: One line per secret SHAPE, each with its own token so a failure names which
#: shape leaked rather than only that something did.
#:
#: The `algorithm-type` line is here because its absence was a live gap: the
#: pattern allowed `username X [privilege N] secret <v>` but not an
#: `algorithm-type` clause between them, so the exact line the credential
#: rotation sends matched nothing. A canary that only ever tested the shapes we
#: already handled would not have found it, and will not find the next one —
#: so every shape the tool itself EMITS belongs here.
CANARY_LINES = (
    ("snmp_community", "snmp-server community CanaryTokenA1 RO"),
    ("user_password", "username admin privilege 15 password CanaryTokenB2"),
    ("user_secret_algo",
     "username admin privilege 15 algorithm-type scrypt secret CanaryTokenC3"),
    ("enable_secret", "enable secret 9 CanaryTokenD4"),
    # The trap-host form. Its community sits after optional keywords, and the
    # pattern that only knew about `version` masked `traps` and published the
    # community — a line that LOOKS handled is worse than one that does not.
    ("snmp_trap_host",
     "snmp-server host 203.0.113.10 traps version 2c CanaryTokenE5"),
)
CANARY_TOKENS = {label: line.split()[-1] if label != "snmp_community"
                 else "CanaryTokenA1"
                 for label, line in CANARY_LINES}

#: Kept for callers that want a single representative line.
CANARY_LINE = CANARY_LINES[0][1]
CANARY_TOKEN = "CanaryTokenA1"


def canary(handler) -> dict:
    """Would a secret-bearing record survive *handler*'s filters unmasked?

    Runs the handler's real filter chain over a synthetic record. Never emits:
    the record is built and filtered, not handled, so nothing is written
    anywhere and no canary line appears in any log.
    """
    record = logging.LogRecord(
        name="redact.canary", level=logging.INFO, pathname=__file__, lineno=0,
        msg="\n".join(line for _label, line in CANARY_LINES),
        args=(), exc_info=None)
    try:
        for f in list(handler.filters):
            result = f.filter(record) if hasattr(f, "filter") else f(record)
            if result is False:
                # Dropped before reaching the formatter — nothing to leak here.
                return {"ok": True, "dropped": True,
                        "handler": type(handler).__name__}
        message = record.getMessage()
        leaked = sorted(label for label, token in CANARY_TOKENS.items()
                        if token in message)
        return {"ok": not leaked, "dropped": False,
                "handler": type(handler).__name__,
                "leaked_shapes": leaked,
                "target": _handler_target(handler)}
    except Exception as exc:                  # noqa: BLE001
        return {"ok": False, "dropped": False, "handler": type(handler).__name__,
                "error": type(exc).__name__}


def _handler_target(handler) -> str:
    """Where a handler writes, for a report an operator can act on."""
    for attr in ("baseFilename", "stream"):
        value = getattr(handler, attr, None)
        if isinstance(value, str):
            return value
        name = getattr(value, "name", "")
        if name:
            return str(name)
    return ""


def canary_report() -> dict:
    """Run the canary through every handler. This replaces grepping the log."""
    results = [canary(h) for h in _emitting_handlers()[0]]
    leaking = [r for r in results if not r["ok"]]
    return {"handlers": len(results), "leaking": len(leaking),
            "leaking_detail": leaking, "results": results}


def install_log_redaction(handler) -> bool:
    """Attach :class:`RedactingFilter` to *handler*. Idempotent."""
    if any(isinstance(f, RedactingFilter) for f in handler.filters):
        return False
    handler.addFilter(RedactingFilter())
    return True


def redact_all_handlers() -> int:
    """Install on **every** handler attached anywhere. Returns how many gained it.

    A filter on the root *logger* would not do: a record emitted by a child
    logger is passed to ancestor **handlers** without ancestor logger filters
    being consulted. Handler filters are the only ones every record must pass.

    And one handler is not enough either. The file handler is created only when
    ``app.debug`` is false; a StreamHandler to stdout — which under systemd is
    the journal — would otherwise carry unredacted records to exactly the place
    an operator greps first.
    """
    return sum(1 for handler in _all_handlers() if install_log_redaction(handler))


_guard_installed = False


def guard_new_handlers() -> bool:
    """Make handlers added *later* inherit the filter. Idempotent.

    Coverage established once at startup decays: a library that calls
    ``addHandler`` after boot, a lazily-imported module, a handler swapped at
    runtime. Rather than documenting "remember to re-run redact_all_handlers",
    the capability is bounded at the point where a handler is attached — the
    same move as ``resolve_identity`` losing the ability to mint.
    """
    global _guard_installed
    if _guard_installed:
        return False

    original = logging.Logger.addHandler

    def addHandler(self, hdlr):                # noqa: N802 - matches stdlib
        try:
            install_log_redaction(hdlr)
        except Exception:                      # noqa: BLE001
            pass                               # never break logging setup
        return original(self, hdlr)

    logging.Logger.addHandler = addHandler
    _guard_installed = True
    return True

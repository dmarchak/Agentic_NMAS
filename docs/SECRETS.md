# Where secrets live, and why

`scripts/nmas-check-secret-storage` reports every store below by name and
mode, never by value, and exits 1 on a finding. **Inside `data/` it
classifies EVERY file**, so a new store fails the check until it is declared
here. **Outside `data/` it knows only the list below** (`EXTERNAL_SECRETS`),
so that list is the whole claim. (This section said "three stores" until
2026-09-25, while the checker already knew seven. A count in a document is
a claim, and this one was wrong.)

| Secret | Store | At rest | Protected by |
|---|---|---|---|
| `netbox_token`, `prometheus_password`, `grafana_token`, `loki_*`, `oxidized_password`, `kea_password`, `topology_service_token`, `nsot_git_token`, `s3_*`, `proxmox_token_secret` | `data/user_settings.json` | **encrypted** (`enc:v1:` Fernet) | the key + file mode |
| `jenkins_api_key`, `jenkins_token` | `data/jenkins_checks.json` | **RETIRED store** (P.4): nothing reads or writes it. Encrypted if it was ever written after 2026-09-23 | the key + file mode; the checker names it until it is deleted |
| `ANTHROPIC_API_KEY` | `.env` | **no longer held**: the key left with the AI family (D15, 2026-10-14) and the D15 host step deleted its `.env` line; was plaintext, by design | file mode, and nothing else; the checker still checks `.env` for it |
| Device credentials | `data/lists/<slug>/devices.csv` | **encrypted** (raw Fernet fields) | the key + file mode |
| The Fernet key itself | `data/key.key` | — | file mode, and nothing else |
| Credential profiles, device overrides, template secrets, SDN controller connections' credentials (PHASE8_PLAN 17.1 S2: `controller_credentials`, keyed `<network>/<connection>`, the user's name encrypted too) | `data/credential_profiles.json` | **encrypted** (`enc:v1:` Fernet) | the key + file mode |
| SNMP communities (RO and RW) for the collectors | `data/lists/<slug>/collector_config.json` | **plaintext**: the same values are in every device's config and golden, which are plaintext by design (masking is outbound) | file mode (created `0600`, atomically, since register C55); was **write-only on every route**, never returned to a browser or the model. Undeclared here and unclassified by the checker until 2026-09-27. No writer or reader since the AI family's removal (D15, 2026-10-14) took `modules/collector_config.py`; an install may still hold the file, and the checker still classifies it |
| Received SNMP traps, each carrying its community | `data/lists/<slug>/snmp_traps.json` (and a top-level `data/snmp_traps.json`) | **plaintext** | file mode; the community was masked on `GET /monitoring/snmp/traps` (C56). Unclassified until 2026-09-27, found by deriving the stores from the code's writers. No writer since the trap receiver left with the AI family (D15, 2026-10-14); an install may still hold the file, and the checker still classifies it |
| Device credentials, the pre-lists legacy file | `data/Devices.csv` | **encrypted** (raw Fernet fields), when it exists | the key + file mode. Nothing writes it since lists existed; declared so a leftover copy is checked |
| **The B2 application key** (off-box NetBox dailies) | `~/.config/rclone/rclone.conf` | **plaintext** (rclone obscures, it does not encrypt) | file mode, and nothing else. The key has no `deleteFiles`, and whether it can HIDE is register B9 |
| **Every imported device's golden (its credential lines) and SNMP communities** | NetBox, `local_context_data` on each device (`running_config`, `snmp.communities`), and so every P.2 NetBox backup | **plaintext**: measured 2026-09-27, all 10 devices, credential-slot lines unmasked | NetBox's own access control, and nothing else. Register C95 (a decision: mask on the way in, then re-import) |
| **Each golden's archive copy** (C730) | Mercury's MinIO bucket, `goldens/<network>/<device>/<stamp>.masked.cfg` | **masked** (`redact.redact_text`) since the C730 release; the copies written before it, `<stamp>.cfg`, every version, hold each device's communities and type-9 hashes **plaintext** and stay until the operator decides (`scripts/host-steps/c730-golden-archive-census.sh` counts them) | the bucket's policy (Mercury's key reads and writes, never deletes) and MinIO's access control (C749) |
| NetBox's `SECRET_KEY`, API token pepper, DB password | `~/netbox-docker/env/netbox.env`, `postgres.env` | plaintext | file mode (B4) |
| The backup push key (rrsync -wo to Proxmox) | `~/.ssh/nmas_netbox_backup` | plaintext | file mode, plus `from=`, `restrict` and a forced command on the Proxmox side |

**Required modes: `0600` for every file above, `0700` for `data/`.** These are
applied **at creation**, by `config.open_secure()` and `config.secure_dir()`.

---

## The golden archive is masked (C730)

**The operator's decision D6, 2026-10-15.** The `s3-archive` post-commit hook
(`modules/nsot/archive.py`) copies each committed golden to MinIO. Goldens are verbatim in the
repository by design (masking is outbound), so the bucket was a second copy of every device's
SNMP communities and type-9 hashes, outside the repository's protections. The archive is an
outbound path, and is masked as every other one is.

- **One write path.** A golden reaches the bucket only through
  `S3ArchiveIntegration.put_golden`, which masks the committed bytes with `redact.redact_text`
  (by position, and by every value the installation holds) and has no unmasked form. It refuses
  a golden that is not UTF-8 text, or one a second pass would still change (masking twice changes
  nothing, C743), and writes nothing of it. `put` refuses any key under `goldens/`, and the one
  call that writes an object is reached only through those two (`tests/test_s3_archive.py`,
  `TestOneWritePath`).
- **The marker.** The key ends `.masked.cfg` and the object's metadata says
  `masking: redact_text`, so a listing or a read tells a masked copy from one written before.
- **What is lost.** The archive no longer restores a device's secrets: a masked copy holds
  `<redacted:…>` where the community, hash or key was. Nothing reads goldens back from the
  archive: restore, recreate and every deploy read the repository's committed goldens and tags,
  and no code lists or reads `goldens/` except the operator's census step (read-only). The
  repository's goldens remain the record, verbatim, and the key-sealed break-glass export
  (`scripts/nmas-breakglass`) carries the credentials and the key.
- **What masking does not know is not masked.** The archive is as masked as every other
  outbound path, no more. C745 (2026-10-28) added the IOS shapes masking did not know (an
  interface's OSPF keys, a neighbor's password, an SNMPv3 user's passwords, an IKE key, a
  server block's key, an HSRP, VRRP or GLBP string, an NTP key: `redact._POSITIONAL`, every
  form in `tests/test_redact_ios_shapes.py`), and the archive's own test of the first three
  holds them masked there (`tests/test_s3_archive.py`,
  `test_c745_shapes_reach_the_archive_masked`). C2074 (2026-10-28) added those still in clear
  after it (a TACACS or RADIUS server's key on its host line or `server-private` line, a
  dynamic-authorization client's `server-key`, a RADIUS `pac key`, `key config-key
  password-encrypt`, NHRP's string, IKEv2's keyring and profile keys and the ISAKMP keyring's
  IPv6 and hostname forms, an OSPF virtual link's keys, OSPFv3's IPsec keys, and a server
  block's key of digits alone, read by its block). The shapes still unknown are the register's.
- **What is already in the bucket stays.** The copies written before this release (every
  version of each `<stamp>.cfg`) are plaintext, and Mercury's key cannot delete. The operator's
  read-only measurement, `scripts/host-steps/c730-golden-archive-census.sh`, counts the versions
  under `goldens/` that masking would still change, by device folder, never a value; deleting
  them is the operator's (deleting backups is theirs).

## Why `ANTHROPIC_API_KEY` stayed in `.env`, in plaintext

**Moot since 2026-10-14:** the key left with the AI family (D15); the D15 host step
(`scripts/host-steps/d15-ai-archive.sh`) archived it sealed by the application key and
deleted its `.env` line. The decision is kept below as history.

**Decision, 2026-09-23.** It stays where it is.

An env-style secret is a normal pattern for a process credential, and moving
it into the encrypted store would buy nothing. The app would decrypt its own
API key at startup, using a key that sits **in the same directory, readable
by the same user, protected by the same mode**. Anyone who can read the
ciphertext can read the key beside it. That is not encryption at rest; it is
a longer path to the same plaintext, with a startup dependency added.

So the file mode is the whole control, which means it has to be right and has
to be checked rather than assumed. `nmas-check-secret-storage` reports it as
*"plaintext by design, mode ok"* and **flags it only when the mode is wrong**
— a permanent warning about an accepted design is a warning that gets
ignored, and then the mode regression it exists to catch is ignored with it.

**What this decision does not cover:** rotation. A key readable for a period
stays exposed after a `chmod`, because anything that read it still has it.
Tightening the mode fixes the next three weeks; rotating fixes the last
three. Both, in that order.

## Why the Jenkins credentials *were* encrypted

**Retired in P.4 (2026-09-26):** Jenkins was removed, and nothing reads or
writes `data/jenkins_checks.json` now. A credential left in a store nothing
reads has no owner, so `nmas-check-secret-storage` reports the file as a
finding until it is deleted. The history below is kept for why the store
was encrypted while it lived.

Opposite conclusion, for a concrete reason: they were in a store that
encrypted nothing.

`/settings` routes them to `data/jenkins_checks.json`, not to
`user_settings.json`, so they never reached `secrets_store.SECRET_KEYS` and
`migrate_plaintext()` never saw them. Measured on the live install they were
**unset** — which is luck, not design. The next person to fill the field
would have landed in a store with none of the other store's guarantees, and
nothing would have said so.

`jenkins_runner.save_config()` now encrypts `SECRET_FIELDS` and
`load_config()` decrypts them. Legacy plaintext reads back unchanged and is
upgraded on the next save, the same contract `secrets_store.decrypt_value()`
already offers.

Unlike `.env`, there is no startup-dependency argument here: the value is
read when Jenkins is contacted, not when the process starts.

## `data/key.key` is the floor

Everything marked *encrypted* above is encrypted **with this key**. A
group-readable `key.key` means the ciphertext beside it was never
meaningfully protected — the encryption and the mode are not two independent
controls, they are one control and a filing convention.

The checker therefore tests `key.key` and `data/` **first and separately**,
and a failure there is reported as invalidating the rest rather than as one
finding among several.

`key.key` has **two producers** — `device.load_key()` and
`secrets_store._get_fernet()`, kept separate deliberately so settings code
does not import device-list side effects. Both create it owner-only, and
`device.load_key()` also tightens an existing file, because a key created
before this existed is the common case. A fix in one producer is not a fix.

## A second copy of `key.key`, and proving it is the right one

**Why it has to stay on the box.** NMAS decrypts secrets with nobody present:
the drift schedule, the redaction value table (every secret, every 30 s), the
NetBox inventory refresh and the freshness signal. So the key is readable by
the process, and whoever holds the disk holds every secret. The encryption
protects copies of `data/` that travel without the key, and nothing on the
live disk. Supplying the key at start-up (a passphrase or a TPM seal) was
considered and declined on 2026-09-25: it costs a person at every reboot and
buys nothing a deployment running unattended can use.

**Why a key copy alone is not a backup.** On 2026-09-25 no vzdump job existed,
so the key and everything it opens were single copies on one disk. After a
disk loss, the key without the ciphertext recovers nothing. The key copy and
a copy of `data/` (the VM image, B6) are one fix.

**The escrow is the break-glass record.** Its passphrase and scrypt are
independent of `key.key` by design, so the record can carry the key without
depending on it. On the NMAS host:

```bash
python3 scripts/nmas-breakglass export --list Default --out /tmp/breakglass.bg   # outside the repo
python3 scripts/nmas-breakglass verify /tmp/breakglass.bg --live                  # OPENS -- N of N
sha256sum /tmp/breakglass.bg
```

Copy it to the laptop, check the sha256 matches, run `verify` there, and check
that the key fingerprint matches the one the host printed. Then delete the
host copy. `--live` decrypts the values actually stored on the host with the
key the RECORD carries, never the one on disk:

- `OPENS`: every stored value opened. This is the key.
- `WRONG KEY`: none opened. Restoring it would lose every secret.
- `MIXED`: some opened. Values under two keys exist; not proven.
- `UNPROVEN` (exit 2): nothing to test against, or a store was unreadable.
  Zero is what a wrong data directory looks like.

A fingerprint match says which file was copied. Only the decrypt says the
copy is of the right key.

**Re-export whenever a device credential rotates.** The device credentials in
the record go stale; the key does not.

**Restoring:** `nmas-breakglass restore-key <record> --out <data dir>/key.key`
writes the key owner-only and refuses to replace an existing file (a fresh
start may have generated one; moving it aside is a person's decision). Then
run `verify <record> --live`.

## Modes are set at creation, not by hand

Nothing in this program set a mode before 2026-09-23. `os.makedirs()` and
`open()` take the process umask; on the deployment host that meant `data/`
at `0755` and every file in it at `0644` — world-readable, including
`key.key` and `.env`.

Fixing modes by hand fixes one install. The creation sites fix every install,
which is why `config.open_secure()` exists and why the callers are:

- `config.save_user_settings()` → `user_settings.json`
- `secrets_store._get_fernet()` and `device.load_key()` → `key.key`
- `app.save_settings()` → `.env` (until the AI family's removal, D15, 2026-10-14: it wrote
  the AI key there, and nothing writes `.env` now)

`open_secure()` applies the mode **before** writing, via `os.open(..., 0o600)`.
Creating at `0644` and chmod-ing afterwards leaves a window in which the
secret is on disk and world-readable, which is the original defect in
miniature.

On Windows `chmod` cannot express owner-only and the call is a no-op. It is
made anyway and its failure ignored: the deployment target is Linux, and a
development box raising here would be the tail wagging the dog. The checker
is what reports a mode that could not be set.

## Secrets compared by keyed hash: a key held nowhere (C1693, C1792)

A masked text cannot show a change inside a secret's value, so where Mercury must say whether a
secret stayed the same (Normalise's proof, C1693; the baseline comparison, C924), it compares
the values by keyed hash: `modules/secret_compare.py`, HMAC-SHA256 over each value in a masked
position, the positions `redact.redact_text` masks (a test holds the two to one output).

**The key is not a store.** It is 32 random bytes drawn when the process starts and held in its
memory only: never written to `data/`, logged, shown or returned, so it is not in the table
above and the checker has nothing to classify. No hash is stored or returned either: a caller
gets counts and the lines that differ, by line number and masked text. Both values are always
read in the same call (a golden from git, a render hydrated from the credential store), so a
key that outlived the process would buy nothing; and a hash that escaped by mistake means
nothing outside the process that made it. Deriving one from `data/key.key` was not chosen: it
would put the Fernet key to a second use. A key file was not chosen: it would be one more
owner-only secret to create and back up, for nothing a comparison needs.

## What none of this covers

- **A secret in a store this list does not name is not reported as safe — it
  is not reported at all.** The table above is the whole claim.
- **Exposure already incurred.** See the rotation note above.
- **Backups.** A copy of `data/` taken before the modes were tightened has
  the old ones inside it.

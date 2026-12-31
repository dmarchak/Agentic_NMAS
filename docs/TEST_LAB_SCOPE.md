# The test lab: its scope (C41)

**Status: scoped, not built.** The operator's decision of 2026-09-27 for C41: "scope it, do not
build it yet: after Stage 7". Stage 7 has closed, so this document is the scope. Building it is
a later decision, made against this scope, and nothing here commits Mercury to a date.

## 1. Its purpose, in one sentence

The test lab covers the boundary the suite structurally cannot reach: **not a second opinion on
the configuration, a first opinion on the interaction** (the operator, 2026-09-26).

The suite proves the PROGRAM is correct: what is sent, in what order, under which refusals.
Every SSH, NETCONF and HTTP call in it is mocked (docs/TESTING.md, "What is NOT tested",
item 1), so it cannot prove that a device or a service ACCEPTS what is sent, or that a
reading of a real answer means what the code assumes.

## 2. The justification: 15 defects the suite missed

docs/PHASE2_DHCP.md, section 10, counts 15 defects found by walking the onboarding path live
while the suite stayed green at every commit. Each sits in a seam between two halves that were
each tested on their own. Grouped by seam, with what now holds each class:

| Seam | Ledger rows | Held today by |
|---|---|---|
| A form and the server reading it | 4, 11, 12 | tests/test_server_reads_nothing_the_form_cannot_send.py; the browser tests |
| A value and the store it is keyed in | 9, 13 | per-row tests; no general check |
| Mercury and a service's own answer | 1, 15 | fixtures captured from the real service; **nothing runs the real service** |
| A function and a caller that no longer supplies what it reads | 7, 8 | per-row tests; walks |
| A check and the spelling it is pointed at | 2 | fixtures captured from real devices |
| A message and the state that occurred | 5, 6, 10 | tests/test_results_are_drawn.py; walks |
| A script's entry point and its imports | 14 | tests/test_script_entry_points.py |
| The repository and a constraint living in a running daemon | 3 | **nothing but a walk** |

The two rows in bold are the test lab's: a real service, and a real running system, are the
only things that answer them.

## 3. What already reaches the boundary, and where each stops

- **Walks on the lab** (docs/LESSONS.md, "Walk the path for real"): a person, or the agent under
  the Phase 7 operating mode, runs each operation on the lab's devices through Mercury. They
  find these defects, but run when someone runs them, and leave no repeatable result.
- **Measured probes** (`scripts/nmas-removal-probe`, `nmas-replace-probe`, `nmas-revert-probe`,
  `nmas-cli-grammar-probe`, `nmas-read-account-probe`, `nmas-tier2-probe`,
  `nmas-telemetry-reset-probe`): each measures one device behaviour once and commits what it
  found (for example `privileged_measured.json`, `removal_measured.json`), which the code then
  trusts. A probe is re-run by hand, so a new release of a platform is not measured again.
- **The container harness** (tests/containers/, `scripts/nmas-harness check`): Mercury's own
  Ryu driver against real Ryu and real Open vSwitch, and the controller apply script as root
  in a container. This is the pattern the test lab extends: real software, an internal
  network with no route off it, run by a command, its checks kept out of the suite.
- **Real PostgreSQL** (tests/test_records_db.py): the records database's own engine, skipped
  where its library is absent.
- **The browser tests**: the shipped pages in a real Firefox, so the form-and-server seam is
  run end to end on the page.

## 4. What the test lab would run

The operations whose device half no check runs today, each through Mercury's own code path
(never a parallel test client), against nodes that exist for the test lab alone:

1. **Onboarding:** static and DHCP, the bootstrap fetched, Verify, the device in the inventory.
2. **Deploy:** preview, confirm by hash, apply holding the device, verify, the receipt; and a
   change built to fail verify, so the rollback path runs on a device.
3. **Restore intent and Revert:** the replace path, its verify and its rollback.
4. **Mode B removal:** each measured shape removing exactly itself, read back.
5. **Retirement:** every per-device artefact gone, the name free.
6. **The services:** Kea's answers to a reload it refuses (ledger row 1); NetBox's record of a
   leased address against the interface's prefix (row 15).

Each run records its result as a run record does today, so a result is readable later and a
platform release that changes an answer is seen at its first run.

## 5. Its constraints (the lab's standing facts)

- Nothing in the nightly backup window, 02:30 to 03:30 America/Denver.
- Never on the node carrying the fleet's management path; test-lab nodes are their own,
  outside every network a person works in.
- A node is restarted only by a reload from its own CLI or the one redeploy command, each in a
  planned-restart window declared first (lab/REDEPLOY.md).
- No route from the test lab's network to anything outside the lab; no real credential reused.
- The lab host's memory bounds how many nodes it can hold; the node count is measured against
  it before any is added, never assumed.
- Lab tooling stays under `lab/` (the lab-specifics rule): the product learns nothing of the
  test lab, which reaches Mercury only as a network like any other.

## 6. Not in scope

- A second check of what the suite already proves (render, refusals, ordering).
- Performance figures: the lab's routers forward at most about 10 Mbit/s (CLAUDE.md, standing
  facts), so a throughput number measures that limit.
- Replacing walks: a walk is how a defect is first found; the test lab keeps a found
  interaction from coming back.

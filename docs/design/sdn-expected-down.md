# A port that is down on purpose, in the SDN analyst's facts (C4408; design note, no build)

Written 2026-12-01 from the operator's Lab 9 demo rehearsal (2026-12-01 ~02:00 to 03:15 UTC,
network lab9): B1 ("Analyse this network", Haiku) spent its findings on ports that are down on
purpose (AristaSW1 Et17, switch3 enp5s0f0, the HP switch's port 4, h1 unplugged) and missed the
planted drops in 3 of 4 runs. Nothing here is built until the operator says so.

## 1. Judged against the charter first

- **CORE: NetBox's `enabled: false` reaching the facts.** Whether an interface is meant to be up
  is a NetBox fact (the charter's sources of truth: devices and their records are NetBox's), and
  every network has ports shut on purpose. A down port NetBox disables is not a finding on any
  network; drawing it as one is a wrong thing looking right (CLAUDE.md). Network-agnostic: no
  lab name, no port list in the product.
- **FUTURE: a mark for "enabled but expected down"** (a host port with nothing plugged in, h1's
  case). NetBox has no field for it; a tag (`mercury-expected-down`, in the shape of
  `mercury-protected`) needs the NSOT export to carry interface tags, which it does not yet
  (modules/protected.py's note on tags). Recorded, not designed further here.
- **LAB: whether lab9's NetBox marks these four ports disabled.** That is the operator's data;
  the design reads whatever NetBox says.

## 2. The path, reusing what exists (CORE part)

1. **Read once, at collection.** `analyst.build_snapshot` already takes `netbox=known.read(network)`
   (the committed NSOT export, `known.rows_of`). The export's `interfaces` already hold
   `enabled` per device and name (modules/nsot/export.py). `known` gains the disabled ports per
   switch, matched by datapath id (`known.names_for`'s map) and port name, the way it matches
   hosts. No new read and no NetBox call per view.
2. **Kept in the seal.** The snapshot keeps, beside its `netbox` block, `expected_down`:
   `[{"dpid_hex", "port_name", "why": "NetBox: disabled"}]`. Expand only: a snapshot without the
   key reads as today (none expected down), so every kept snapshot and B4's evaluation cases
   still verify.
3. **Said in the facts.** `analyst.facts` ends such a port's line with "expected down (NetBox:
   disabled)". Its evidence id is unchanged, so a finding may still cite it.
4. **Out of `abnormal_ids`.** `sdn_analyst_tools.abnormal_ids` leaves out a port expected down
   whose link and admin state agree with NetBox (down). A port NetBox disables that is UP is the
   opposite finding (running against intent) and stays abnormal, said so.
5. **The prompt.** B1's and B4's next candidate versions say a port marked expected down is not
   a finding unless traffic still depends on it (a flow outputs to it, or a link a trace would
   cross ends on it); measured as candidates before adoption (`--prompt`, `--tools-prompt`).

## 3. How it would be measured

- B1 and B4 on the rehearsal's snapshots, with lab9's four ports disabled in NetBox, 5 runs each
  (scripts/nmas-sdn-b4-eval), against today's misses: findings on the four ports, and the
  planted drops found (1 of 4 today).
- Tests: a disabled port's fact line and its absence from `abnormal_ids`; a disabled port that is
  up stays abnormal; an export without `enabled` (older) reads as none expected down; IPv4 and
  IPv6 hosts beside the ports unchanged; a kept snapshot from before the key still verifies.

## 4. What it would not do

- Never hide a fact: the line stays, marked. Never infer "expected" from the port having been
  down for long: CLAUDE.md, "Define a population by the property, never a proxy".
- Never a setting in Mercury listing ports: NetBox owns the fact.

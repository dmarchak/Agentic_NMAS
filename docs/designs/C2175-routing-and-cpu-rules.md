# C2175: routing and CPU alert rules (design note; the generator built, not installed)

**Built 2026-12-28:**
- `scripts/nmas-routing-rules`, with its tests in `tests/test_routing_rules.py`.
- The install step's `routing` kind.

**Not yet:**
- its `--check` as a job-health unit (a systemd file, a host-installed one);
- the install, which is the operator's;
- OSPF.

The register's row C2175 says there is no BGP, OSPF or CPU alert rule. An adjacency loss
opens a Needs attention row and self-healing, but no alert. Explain (alerts) therefore has
no evidence pack for the commonest outage class, a routing change. A CPUHOG line is
severity 3, below Critical syslog's 0 to 2, so a busy control plane raises nothing.

This note records what was measured, the rules proposed, and what the first build leaves out.
It was written 2026-12-28 by the evening session. Installing the rules is the operator's
decision (docs/handoff/OPERATOR.md, c2175-routing-cpu-alerts): a firing rule opens an
incident, Explain and self-healing.

## The need

A routing peer or neighbour lost, and a control plane pinned at full CPU, are the first
alerts most network monitoring products ship enabled. Established tools carry them as
built-in templates: BGP peer down, OSPF neighbour down, and CPU above a threshold for a
sustained time. Mercury improves on those templates in two ways. Its expected set comes from
what the network declares, never from what happened to be seen, and each alert lands in an
incident with its evidence pack.

## Measured (2026-12-28 about 18:4x UTC, on the NMAS host, read-only)

The reads went through Prometheus's query and configuration APIs. They printed label names,
counts and state values, never an address.

| Series | Series now | Devices | Labels beside `device` | Values now | Scrape |
|---|---|---|---|---|---|
| `cbgpPeer2State` | 4 | 2 routers | `cbgpPeer2RemoteAddr`, `role` | all 6 (established) | 30 s |
| `cbgpPeer2AdminStatus` | 4 | 2 routers | `cbgpPeer2RemoteAddr`, `role` | all 2 (start) | 30 s |
| `ospfNbrState` | 36 | 8 | `ospfNbrIpAddr`, `ospfNbrRtrId`, `ospfNbrAddressLessIndex`, `role` | 24 at 8 (full), 12 at 4 (two-way) | 1 min |
| `ospfv3NbrState` | 18 | 6 | `ospfv3NbrIfIndex`, `ospfv3NbrIfInstId`, `ospfv3NbrRtrId`, `role` | 16 at 8, 2 at 4 | 30 s |
| `cpmCPUTotal1minRev` | 7 | 7 routers | `cpmCPUTotalIndex`, `role` | 62 to 78 % (median 73) | 30 s |
| `cpmCPUTotal5minRev` | 7 | 7 routers | `cpmCPUTotalIndex`, `role` | 61 to 68 % (median 67) | 30 s |

- No `bgpPeerState` (BGP4-MIB) series exists, and no RIP series.
- The switches report no `cpm` series.
- Every series carries `device`, which the targets keeper sets. The scrape jobs' names are
  this installation's (one is a platform name), so no rule keys on a job.

## The rules proposed

One generated group, `nmas-routing`, with one multi-dimensional rule per kind. Grafana makes
one alert instance per series, and each instance names its device by its `device` label.

1. **A BGP peer, administratively started, not established.** The expression is
   `(cbgpPeer2State != bool 6) * on(device, cbgpPeer2RemoteAddr) (cbgpPeer2AdminStatus == bool 2)`.
   - It yields 1 for each such peer and 0 for every other configured peer, and the rule
     fires above 0.
   - A configured peer keeps its row in the CISCO-BGP4 peer table when it drops, so the
     loss is seen in the state itself.
   - A peer a person shut down (admin `stop`, 1) never fires.
   - `for: 90s`, three scrapes of the 30 s job, so one missed scrape never fires.
   - The router itself declares a loss only after its hold time (180 s by default), so the
     alert follows the router's own judgement by at most 90 s.
   - Severity `critical`: a lost peer loses every route it carried.
2. **A control plane busy for ten minutes.** The expression is `cpmCPUTotal5minRev >= 90`
   with `for: 10m`, severity `warning`.
   - The threshold sits 22 points above the highest idle five-minute reading measured (68 %).
     These routers idle high: the lab's C8000vs run at 61 to 78 %. A threshold of 80, a
     common default, would sit inside the one-minute idle range.
   - The five-minute average and ten minutes held keep a single busy poll from firing.
3. **OSPF: not in the first build.** Two measured facts rule out a rule on the state value:
   - Two-way (4) is the normal steady state between two routers that are neither DR nor BDR
     on a broadcast segment (12 of 36 neighbours now), so "not full" would fire on a healthy
     network.
   - A neighbour lost on a broadcast or point-to-point link is expected to leave
     `ospfNbrTable` once its dead interval passes. That is to be measured on the lab at the
     build's walk. If it holds, no state threshold sees the loss at all.

   An OSPF rule needs an expected set. The candidate is the adjacencies reader's expected
   adjacencies, which already drive the Needs attention row and self-healing, exported as a
   series the rule compares with. A `max_over_time` lookback is rejected for the reason
   C168's repair gave: a lookback makes a long outage its own excuse.

## Where it lives

The generator is a new script beside `scripts/nmas-telemetry-rules`. It reuses that script's
Grafana datasource read (`grafana_datasource`), its YAML rendering and
`modules/grafana_rule_deletes`. The routing rules need no per-device population (the series
are the population), so there is no per-device loop. The file is installed by the same root
step as the other generated rules (`scripts/host-steps/c1419-install-alert-rules.sh`'s
pattern, rendered with this file's name). Job health gets the generator's `--check`, as the
telemetry rules have it.

## What makes a wrong one visible

- **A rule installed and not current** (for example a severity label changed by hand): the
  generator's `--check` names it, as the telemetry check does.
- **The BGP rule cannot see what is not scraped.** If the peer series stop altogether (the
  scrape job removed, or the exporter's module failing), the rule has no instance and stays
  quiet. Its NoData state is OK, because a network without BGP has no series either. This is
  the state in which the rule is wrong and looks right. The check therefore reads, when it
  runs, which devices Prometheus holds peer series of, beside the devices whose committed
  configuration holds `router bgp`. A device that declares BGP and has no peer series is a
  finding line.
- **CPU:** a device whose `cpm` series stop is the same case. No configuration line declares
  that a device's CPU is polled (the switches report none today), so the check says which
  devices have no CPU series, as information, not a finding.

## Left for the operator

- Installing the group: it opens incidents and self-healing on the first firing.
- The two severities above (critical for a lost peer, warning for a busy control plane) are
  proposals, to be logged in docs/STANDING_APPROVAL_LOG.md when the build takes them.

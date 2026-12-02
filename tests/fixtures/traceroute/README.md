# Traceroute's shapes, as the devices answered them (C4436)

Read on 2026-12-02 (04:57 to 04:58 UTC) through Mercury's read engine
(`modules.nsot.reads.run`, recorded runs on History › Reads), after the assistant's first
traceroutes on the lab's switches came back `% Invalid input`. Used by
tests/test_ai_engineer_reads.py. The answers are as read, except that the lab's private hop
addresses are replaced by documentation addresses (192.0.2.x), marked below.

| File | Device, read, run | What it is |
|---|---|---|
| `s1_trace_options_refused.txt` | s1 (IOSvL2 15.2), `traceroute 8.8.8.8 source Vlan10 numeric timeout 2 probe 1 ttl 1 16`, the assistant's read:2 of 2026-12-02T03:02:30Z | the whole answer, 63 bytes as the AI read log counted them: the caret under the first word after the destination, then the refusal. The read log keeps sizes, not answers; the bytes were rebuilt from the probe's answer to the same refusal (below) at the logged size |
| `s1_trace6_options_refused.txt` | s1, `traceroute ipv6 2001:4860:4860::8888 source Vlan10 numeric timeout 2 probe 1 ttl 1 16`, read:3 of the same turn | the same refusal, 81 bytes: the caret 18 columns further on, the IPv6 destination's extra length, so again at the first option |
| `s1_trace_plain.txt` | s1, `traceroute 8.8.8.8`, run `20261202T045802392909Z-694f014703974fe78923f73a9d4f30c4` | the plain form answered in 6.5 s: 4 hops, 3 probes each. **Hops 1 and 2 edited** (lab addresses to 192.0.2.10 and 192.0.2.14) |
| `s1_trace6_plain.txt` | s1, `traceroute ipv6 2001:4860:4860::8888`, the same run | the plain IPv6 form answered in 3.6 s: 4 hops, no edit (the lab's IPv6 is documentation space) |
| `r2_trace_options.txt` | r2 (IOS-XE 17.6), `traceroute 8.8.8.8 source Loopback0 numeric timeout 2 probe 1 ttl 1 16`, run `20261202T045802648785Z-73d23136d5a2415993941925c213d4b6` | the options taken: 3 hops, one probe each, 0.45 s. **Hop 1 edited** (to 192.0.2.14) |

Measured beside them on s1, run `20261202T045717485788Z-6c227202ee734a0795abc8afe169fcef`, each
answered `% Invalid input` at the first word after the destination:
`traceroute 8.8.8.8 numeric timeout 2 probe 1 ttl 1 16`,
`traceroute 8.8.8.8 numeric timeout 2 probe 1 ttl 1 16 source Vlan10`,
`traceroute ip 8.8.8.8 source Vlan10 numeric timeout 2 probe 1 ttl 1 16`,
`traceroute ipv6 2001:4860:4860::8888 timeout 2 probe 1 ttl 1 16 source Vlan10`.
On r2 the same run also took `traceroute 8.8.8.8 numeric timeout 2 probe 1 ttl 1 16` and the
IPv6 form with `source Loopback0`.

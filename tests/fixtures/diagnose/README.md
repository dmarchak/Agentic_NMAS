# The diagnosis runbooks' captures (H18; C2414, C2415, C2681, C2695)

Real device output for the reads the diagnosis runbooks send (docs/HEAL_TO_INTENT.md 19.3,
"What a Diagnose… run reads"), captured read-only on 2026-11-07 between 20:33 and 20:51 UTC
from the home lab, through Mercury's own reads engine on the NMAS host (`reads.run`, kind
`agent`, the Default network), each answer masked by the engine before it was kept. r2 and r4
are IOS-XE (C8000v); s1 is IOS (vIOS-L2). Never s3, never a CU lab device. Each run is on the
host's History › Reads under its id.

One file per device and command, `<host>__<command slug>.txt`, byte for byte as the engine
recorded it. Two commands share a slug's shape, so two files are named by what they ask:
`r2__show_ipv6_route_unspecified.txt` is `show ipv6 route ::` and
`…__show_ipv6_route_default_prefix.txt` is `show ipv6 route ::/0`. Most commands were sent with
the addresses upper case, as the device prints them; the runbooks render an IPv6 address in
Python's form (lower case), which r4 answered the same (its two lower-case captures), and the
tests key a capture by the rendered command: the answer is the device's.

**Edits (the documentation range, for the publication scan):** `s1__show_ip_arp.txt`, the two
management-segment lines, their lab addresses written as 192.0.2.2 and 192.0.2.18 (columns
kept); `r4__show_ip_access_lists_NAT_PRIVATE.txt`, entry 10, the private /8 it permits written
as `192.0.2.0, wildcard bits 0.0.0.255`. Nothing else is edited.

## What was measured with them

- **`show ip route <address>` never matches the default route** on either platform: r2 prints
  `% Network not in table` for 198.51.100.1 and s1 `% Subnet not in table` for 10.255.1.14,
  while each one's CEF forwards both by 0.0.0.0/0. `show ip route 0.0.0.0` reads the default
  (`Routing entry for 0.0.0.0/0, supernet`). **`show ipv6 route <address>` does match it** (s1,
  `Routing entry for ::/0`), and `show ipv6 route ::` is not the default but `::/127`.
- **IPv6 CEF names link-local next hops** (`nexthop FE80::… GigabitEthernet2`), which no intent
  holds; `show ospfv3 neighbor detail` (IOS-XE) names each neighbour's link-local address
  beside its router id. A discard route prints `attached to Null0` (r4, 2001:DB8::/32).
- **vIOS-L2 refuses the bounded traceroute:** `traceroute <a> numeric timeout 2 probe 1 ttl 1
  16` and the same without `numeric` print IOS's invalid-input marker at the first option, for
  IPv4 and IPv6. A plain `traceroute <a>` answers (three probes a hop).
- **vIOS-L2 refuses `show ipv6 neighbors <address>`**; `show ipv6 neighbors <interface>`
  answers on both platforms.
- **vIOS-L2 refuses `show ipv6 ospf neighbor detail`** (captured on s1 on 2026-12-12, C2742),
  so on a switch a link-local next hop on a shared segment is not named by its OSPFv3
  neighbour.
- **The lab's IPv6 is not whole:** r2 does not reach s1's 2001:DB8:1::21 (`XXXXX`; r2's CEF
  takes 2001:DB8::/32 to r3 and r4, and r4 discards it at Null0), and s1 does not reach r4's
  2001:DB8:1::14 (`.....`), while both reach by IPv4.
- **No access list on these devices printed a match count**, so the counters' shape is not
  captured.

## The captures

| File | Device | Command | UTC | Reads run |
|---|---|---|---|---|
| r2__ping_10.255.1.14_source_Loopback0_repeat_5_timeout_2.txt | r2 | `ping 10.255.1.14 source Loopback0 repeat 5 timeout 2` | 2026-11-07T20:35Z | 20261107T203522323880Z-3d90c6fd |
| r2__ping_10.255.1.21_source_Loopback0_repeat_5_timeout_2.txt | r2 | `ping 10.255.1.21 source Loopback0 repeat 5 timeout 2` | 2026-11-07T20:36Z | 20261107T203557841196Z-2b27cef1 |
| r2__ping_10.255.3.14_size_1500_df_bit_repeat_2_timeout_2.txt | r2 | `ping 10.255.3.14 size 1500 df-bit repeat 2 timeout 2` | 2026-11-07T20:36Z | 20261107T203557841196Z-2b27cef1 |
| r2__ping_10.255.3.14_source_GigabitEthernet2_repeat_5_timeout_2.txt | r2 | `ping 10.255.3.14 source GigabitEthernet2 repeat 5 timeout 2` | 2026-11-07T20:36Z | 20261107T203557841196Z-2b27cef1 |
| r2__ping_10.255.3.99_repeat_5_timeout_2.txt | r2 | `ping 10.255.3.99 repeat 5 timeout 2` | 2026-11-07T20:35Z | 20261107T203522323880Z-3d90c6fd |
| r2__ping_ipv6_2001_DB8_1_14_source_Loopback0_repeat_5_timeout_2.txt | r2 | `ping ipv6 2001:DB8:1::14 source Loopback0 repeat 5 timeout 2` | 2026-11-07T20:35Z | 20261107T203522323880Z-3d90c6fd |
| r2__ping_ipv6_2001_DB8_1_21_source_Loopback0_repeat_5_timeout_2.txt | r2 | `ping ipv6 2001:DB8:1::21 source Loopback0 repeat 5 timeout 2` | 2026-11-07T20:36Z | 20261107T203557841196Z-2b27cef1 |
| r2__ping_ipv6_2001_DB8_3_99_repeat_5_timeout_2.txt | r2 | `ping ipv6 2001:DB8:3::99 repeat 5 timeout 2` | 2026-11-07T20:35Z | 20261107T203522323880Z-3d90c6fd |
| r2__show_interfaces_GigabitEthernet2.txt | r2 | `show interfaces GigabitEthernet2` | 2026-11-07T20:35Z | 20261107T203557841196Z-2b27cef1 |
| r2__show_ip_access_lists_meraki_fqdn_dns.txt | r2 | `show ip access-lists meraki-fqdn-dns` | 2026-11-07T20:36Z | 20261107T203557841196Z-2b27cef1 |
| r2__show_ip_cef_10.255.1.21.txt | r2 | `show ip cef 10.255.1.21` | 2026-11-07T20:33Z | 20261107T203316551852Z-4334740c |
| r2__show_ip_cef_198.51.100.1.txt | r2 | `show ip cef 198.51.100.1` | 2026-11-07T20:35Z | 20261107T203459259479Z-61250b9e |
| r2__show_ip_ospf_interface_GigabitEthernet2.txt | r2 | `show ip ospf interface GigabitEthernet2` | 2026-11-07T20:36Z | 20261107T203557841196Z-2b27cef1 |
| r2__show_ip_route_0.0.0.0.txt | r2 | `show ip route 0.0.0.0` | 2026-11-07T20:35Z | 20261107T203459259479Z-61250b9e |
| r2__show_ip_route_10.255.1.14.txt | r2 | `show ip route 10.255.1.14` | 2026-11-07T20:33Z | 20261107T203316551852Z-4334740c |
| r2__show_ip_route_10.255.1.21.txt | r2 | `show ip route 10.255.1.21` | 2026-11-07T20:33Z | 20261107T203316551852Z-4334740c |
| r2__show_ip_route_10.255.3.14.txt | r2 | `show ip route 10.255.3.14` | 2026-11-07T20:35Z | 20261107T203459259479Z-61250b9e |
| r2__show_ip_route_198.51.100.1.txt | r2 | `show ip route 198.51.100.1` | 2026-11-07T20:35Z | 20261107T203459259479Z-61250b9e |
| r2__show_ipv6_cef_2001_DB8_1_12.txt | r2 | `show ipv6 cef 2001:DB8:1::12` | 2026-11-07T20:35Z | 20261107T203459259479Z-61250b9e |
| r2__show_ipv6_cef_2001_DB8_1_14.txt | r2 | `show ipv6 cef 2001:DB8:1::14` | 2026-11-07T20:33Z | 20261107T203316551852Z-4334740c |
| r2__show_ipv6_cef_2001_DB8_1_21.txt | r2 | `show ipv6 cef 2001:DB8:1::21` | 2026-11-07T20:35Z | 20261107T203459259479Z-61250b9e |
| r2__show_ipv6_cef_2001_DB8_FFFF_1.txt | r2 | `show ipv6 cef 2001:DB8:FFFF::1` | 2026-11-07T20:35Z | 20261107T203459259479Z-61250b9e |
| r2__show_ipv6_interface_GigabitEthernet2.txt | r2 | `show ipv6 interface GigabitEthernet2` | 2026-11-07T20:36Z | 20261107T203557841196Z-2b27cef1 |
| r2__show_ipv6_neighbors_FE80_A8C1_ABFF_FE7B_A0DB.txt | r2 | `show ipv6 neighbors FE80::A8C1:ABFF:FE7B:A0DB` | 2026-11-07T20:35Z | 20261107T203502943450Z-9118167f |
| r2__show_ipv6_neighbors_GigabitEthernet2.txt | r2 | `show ipv6 neighbors GigabitEthernet2` | 2026-11-07T20:35Z | 20261107T203502943450Z-9118167f |
| r2__show_ipv6_ospf_interface_GigabitEthernet2.txt | r2 | `show ipv6 ospf interface GigabitEthernet2` | 2026-11-07T20:36Z | 20261107T203557841196Z-2b27cef1 |
| r2__show_ipv6_route_2001_DB8_1_14.txt | r2 | `show ipv6 route 2001:DB8:1::14` | 2026-11-07T20:33Z | 20261107T203316551852Z-4334740c |
| r2__show_ipv6_route_2001_DB8_3_14.txt | r2 | `show ipv6 route 2001:DB8:3::14` | 2026-11-07T20:35Z | 20261107T203502943450Z-9118167f |
| r2__show_ipv6_route_2001_DB8_FFFF_1.txt | r2 | `show ipv6 route 2001:DB8:FFFF::1` | 2026-11-07T20:35Z | 20261107T203502943450Z-9118167f |
| r2__show_ipv6_route_default_prefix.txt | r2 | `show ipv6 route ::/0` | 2026-11-07T20:35Z | 20261107T203522323880Z-3d90c6fd |
| r2__show_ipv6_route_unspecified.txt | r2 | `show ipv6 route ::` | 2026-11-07T20:35Z | 20261107T203502943450Z-9118167f |
| r2__show_ospfv3_neighbor_detail.txt | r2 | `show ospfv3 neighbor detail` | 2026-11-07T20:35Z | 20261107T203502943450Z-9118167f |
| r2__traceroute_10.255.1.21_numeric_timeout_2_probe_1_ttl_1_16.txt | r2 | `traceroute 10.255.1.21 numeric timeout 2 probe 1 ttl 1 16` | 2026-11-07T20:35Z | 20261107T203522323880Z-3d90c6fd |
| r2__traceroute_ipv6_2001_DB8_1_21_numeric_timeout_2_probe_1_ttl_1_16.txt | r2 | `traceroute ipv6 2001:DB8:1::21 numeric timeout 2 probe 1 ttl 1 16` | 2026-11-07T20:35Z | 20261107T203522323880Z-3d90c6fd |
| r4__show_ip_access_lists_NAT_PRIVATE.txt | r4 | `show ip access-lists NAT-PRIVATE` | 2026-11-07T20:37Z | 20261107T203738396213Z-ca7aaae4 |
| r4__show_ip_cef_10.255.1.21.txt | r4 | `show ip cef 10.255.1.21` | 2026-11-07T20:36Z | 20261107T203603517658Z-da1654bd |
| r4__show_ip_route_10.255.1.12.txt | r4 | `show ip route 10.255.1.12` | 2026-11-07T20:37Z | 20261107T203738396213Z-ca7aaae4 |
| r4__show_ip_route_10.255.1.21.txt | r4 | `show ip route 10.255.1.21` | 2026-11-07T20:36Z | 20261107T203603517658Z-da1654bd |
| r4__show_ipv6_cef_2001_DB8_1_12.txt | r4 | `show ipv6 cef 2001:DB8:1::12` | 2026-11-07T20:36Z | 20261107T203603517658Z-da1654bd |
| r4__show_ipv6_cef_2001_DB8_1_21.txt | r4 | `show ipv6 cef 2001:DB8:1::21` | 2026-11-07T20:36Z | 20261107T203603517658Z-da1654bd |
| r4__show_ipv6_route_2001_DB8_1_12.txt | r4 | `show ipv6 route 2001:DB8:1::12` | 2026-11-07T20:37Z | 20261107T203738396213Z-ca7aaae4 |
| r4__show_ipv6_route_2001_DB8_1_21.txt | r4 | `show ipv6 route 2001:DB8:1::21` | 2026-11-07T20:36Z | 20261107T203603517658Z-da1654bd |
| r4__show_ip_arp_10.255.3.11.txt | r4 | `show ip arp 10.255.3.11` | 2026-11-07T20:51Z | 20261107T205112942292Z-5d98ce7d |
| r4__show_ip_arp_10.255.3.12.txt | r4 | `show ip arp 10.255.3.12` | 2026-11-07T20:51Z | 20261107T205112942292Z-5d98ce7d |
| r4__show_interfaces_GigabitEthernet3.txt | r4 | `show interfaces GigabitEthernet3` | 2026-11-07T20:51Z | 20261107T205112942292Z-5d98ce7d |
| r4__show_ip_interface_GigabitEthernet3.txt | r4 | `show ip interface GigabitEthernet3` | 2026-11-07T20:51Z | 20261107T205112942292Z-5d98ce7d |
| r4__show_ip_route_10.255.1.11.txt | r4 | `show ip route 10.255.1.11` | 2026-11-07T20:51Z | 20261107T205112942292Z-5d98ce7d |
| r4__show_ip_cef_10.255.1.11.txt | r4 | `show ip cef 10.255.1.11` | 2026-11-07T20:51Z | 20261107T205112942292Z-5d98ce7d |
| r4__show_ipv6_neighbors_fe80_a8c1_abff_feea_39ae.txt | r4 | `show ipv6 neighbors fe80::a8c1:abff:feea:39ae` (the rendered, lower-case form: answered) | 2026-11-07T20:51Z | 20261107T205112942292Z-5d98ce7d |
| r4__show_ipv6_interface_GigabitEthernet3.txt | r4 | `show ipv6 interface GigabitEthernet3` | 2026-11-07T20:51Z | 20261107T205112942292Z-5d98ce7d |
| r4__show_ipv6_cef_2001_db8_1_12.txt | r4 | `show ipv6 cef 2001:db8:1::12` (lower case: answered) | 2026-11-07T20:51Z | 20261107T205112942292Z-5d98ce7d |
| s1__ping_10.10.10.3_source_Loopback0_repeat_5_timeout_2.txt | s1 | `ping 10.10.10.3 source Loopback0 repeat 5 timeout 2` | 2026-11-07T20:44Z | 20261107T204417834229Z-8ccc8081 |
| s1__ping_10.255.1.14_source_Loopback0_repeat_5_timeout_2.txt | s1 | `ping 10.255.1.14 source Loopback0 repeat 5 timeout 2` | 2026-11-07T20:36Z | 20261107T203619928412Z-2a4f824f |
| s1__ping_ipv6_2001_DB8_1_14_source_Loopback0_repeat_5_timeout_2.txt | s1 | `ping ipv6 2001:DB8:1::14 source Loopback0 repeat 5 timeout 2` | 2026-11-07T20:36Z | 20261107T203619928412Z-2a4f824f |
| s1__show_interfaces_GigabitEthernet0_2.txt | s1 | `show interfaces GigabitEthernet0/2` | 2026-11-07T20:37Z | 20261107T203702978918Z-7e1d5ddf |
| s1__show_interfaces_Vlan10.txt | s1 | `show interfaces Vlan10` | 2026-11-07T20:44Z | 20261107T204417834229Z-8ccc8081 |
| s1__show_ip_access_lists_CISCO_CWA_URL_REDIRECT_ACL.txt | s1 | `show ip access-lists CISCO-CWA-URL-REDIRECT-ACL` | 2026-11-07T20:37Z | 20261107T203702978918Z-7e1d5ddf |
| s1__show_ip_arp.txt | s1 | `show ip arp` (two lines edited, above) | 2026-11-07T20:37Z | 20261107T203728162183Z-2a62fb41 |
| s1__show_ip_arp_10.10.10.3.txt | s1 | `show ip arp 10.10.10.3` | 2026-11-07T20:44Z | 20261107T204417834229Z-8ccc8081 |
| s1__show_ip_cef_10.10.10.3.txt | s1 | `show ip cef 10.10.10.3` | 2026-11-07T20:44Z | 20261107T204417834229Z-8ccc8081 |
| s1__show_ip_cef_10.255.1.14.txt | s1 | `show ip cef 10.255.1.14` | 2026-11-07T20:36Z | 20261107T203619928412Z-2a4f824f |
| s1__show_ip_interface_GigabitEthernet0_2.txt | s1 | `show ip interface GigabitEthernet0/2` | 2026-11-07T20:44Z | 20261107T204417834229Z-8ccc8081 |
| s1__show_ip_interface_Vlan10.txt | s1 | `show ip interface Vlan10` | 2026-11-07T20:44Z | 20261107T204417834229Z-8ccc8081 |
| s1__show_ip_ospf_interface_GigabitEthernet0_2.txt | s1 | `show ip ospf interface GigabitEthernet0/2` | 2026-11-07T20:37Z | 20261107T203702978918Z-7e1d5ddf |
| s1__show_ip_route_0.0.0.0.txt | s1 | `show ip route 0.0.0.0` | 2026-11-07T20:36Z | 20261107T203619928412Z-2a4f824f |
| s1__show_ip_route_10.10.10.3.txt | s1 | `show ip route 10.10.10.3` | 2026-11-07T20:44Z | 20261107T204417834229Z-8ccc8081 |
| s1__show_ip_route_10.10.10.5.txt | s1 | `show ip route 10.10.10.5` | 2026-11-07T20:37Z | 20261107T203702978918Z-7e1d5ddf |
| s1__show_ip_route_10.255.1.14.txt | s1 | `show ip route 10.255.1.14` | 2026-11-07T20:33Z | 20261107T203319786668Z-04d7d535 |
| s1__show_ipv6_access_list_preauth_ipv6_acl.txt | s1 | `show ipv6 access-list preauth_ipv6_acl` | 2026-11-07T20:37Z | 20261107T203702978918Z-7e1d5ddf |
| s1__show_ipv6_cef_2001_DB8_1_14.txt | s1 | `show ipv6 cef 2001:DB8:1::14` | 2026-11-07T20:33Z | 20261107T203319786668Z-04d7d535 |
| s1__show_ipv6_interface_GigabitEthernet0_2.txt | s1 | `show ipv6 interface GigabitEthernet0/2` | 2026-11-07T20:37Z | 20261107T203702978918Z-7e1d5ddf |
| s1__show_ipv6_neighbors_FE80_A8C1_ABFF_FE93_3623.txt | s1 | `show ipv6 neighbors FE80::A8C1:ABFF:FE93:3623` | 2026-11-07T20:36Z | 20261107T203619928412Z-2a4f824f |
| s1__show_ipv6_neighbors_GigabitEthernet0_2.txt | s1 | `show ipv6 neighbors GigabitEthernet0/2` | 2026-11-07T20:36Z | 20261107T203619928412Z-2a4f824f |
| s1__show_ipv6_ospf_interface_GigabitEthernet0_2.txt | s1 | `show ipv6 ospf interface GigabitEthernet0/2` | 2026-11-07T20:37Z | 20261107T203702978918Z-7e1d5ddf |
| s1__show_ipv6_ospf_neighbor_detail.txt | s1 | `show ipv6 ospf neighbor detail` (refused: vIOS-L2 has no such read; C2742) | 2026-12-12T20:17Z | 20261212T201718498795Z-e77dcbad |
| r4__show_ip_bgp_neighbors_198.51.100.3.txt | r4 | `show ip bgp neighbors 198.51.100.3` (its eBGP session, Established; C2414) | 2026-12-12T23:01Z | 20261212T230128178264Z-ed9b3be3 |
| r4__ping_198.51.100.3_repeat_5_timeout_2.txt | r4 | `ping 198.51.100.3 repeat 5 timeout 2` (the BGP peer's ping; C2414) | 2026-12-12T23:01Z | 20261212T230128178264Z-ed9b3be3 |
| s1__show_ipv6_route_2001_DB8_1_14.txt | s1 | `show ipv6 route 2001:DB8:1::14` | 2026-11-07T20:33Z | 20261107T203319786668Z-04d7d535 |
| s1__show_ipv6_route_default_prefix.txt | s1 | `show ipv6 route ::/0` | 2026-11-07T20:37Z | 20261107T203702978918Z-7e1d5ddf |
| s1__show_mac_address_table_address_0c00.6f31.800a.txt | s1 | `show mac address-table address 0c00.6f31.800a` | 2026-11-07T20:36Z | 20261107T203619928412Z-2a4f824f |
| s1__show_mac_address_table_dynamic.txt | s1 | `show mac address-table dynamic` | 2026-11-07T20:33Z | 20261107T203319786668Z-04d7d535 |
| s1__show_spanning_tree_interface_GigabitEthernet0_3.txt | s1 | `show spanning-tree interface GigabitEthernet0/3` | 2026-11-07T20:36Z | 20261107T203619928412Z-2a4f824f |
| s1__traceroute_10.255.1.14.txt | s1 | `traceroute 10.255.1.14` | 2026-11-07T20:37Z | 20261107T203728162183Z-2a62fb41 |
| s1__traceroute_10.255.1.14_numeric_timeout_2_probe_1_ttl_1_16.txt | s1 | `traceroute 10.255.1.14 numeric timeout 2 probe 1 ttl 1 16` | 2026-11-07T20:36Z | 20261107T203619928412Z-2a4f824f |
| s1__traceroute_10.255.1.14_timeout_2_probe_1_ttl_1_16.txt | s1 | `traceroute 10.255.1.14 timeout 2 probe 1 ttl 1 16` | 2026-11-07T20:37Z | 20261107T203702978918Z-7e1d5ddf |
| s1__traceroute_ipv6_2001_DB8_1_14_numeric_timeout_2_probe_1_ttl_1_16.txt | s1 | `traceroute ipv6 2001:DB8:1::14 numeric timeout 2 probe 1 ttl 1 16` | 2026-11-07T20:36Z | 20261107T203619928412Z-2a4f824f |
| s1__traceroute_ipv6_2001_DB8_1_14_timeout_2_probe_1_ttl_1_16.txt | s1 | `traceroute ipv6 2001:DB8:1::14 timeout 2 probe 1 ttl 1 16` | 2026-11-07T20:37Z | 20261107T203702978918Z-7e1d5ddf |

## Loki (C2695)

Read 2026-11-07 ~20:40 UTC from the lab's Loki through Mercury's own `LokiIntegration` and
`device_logs.selector` (the device's label), each line masked by `redact_text`, kept in Loki's
answer shape (`tests/fixtures/loki/lines_r4.json`'s):

- `loki_updown_r4.json`: r4's UPDOWN lines, 18:00 to 18:15 UTC (the operator's bounce of
  GigabitEthernet4, 18:05 to 18:08): `%LINEPROTO-5-UPDOWN` down and up twice and
  `%LINK-3-UPDOWN` up twice, as Loki stores them, by severity stream;
- `loki_gigabitethernet4_r4.json`: every r4 line naming GigabitEthernet4, 18:05 to 18:09 UTC:
  the same lines with OSPF's and OSPFv3's ADJCHG between them (OSPFv3's in a stream with no
  severity label).

The shutdown printed no `%LINK-5-CHANGED ... administratively down` line in Loki, and no
`%LINK-3-UPDOWN ... down`. s1's window (GigabitEthernet1/1, 18:09 to 18:13 UTC) holds no
UPDOWN line at all: its lines there are the configuration and rollback timer's own.

## A lost telemetry stream (C2828)

- `r6__show_telemetry_ietf_subscription_all.txt`: r6's (IOS-XE) `show telemetry ietf
  subscription all`, read through Mercury's Show commands on 2026-10-17 at 06:01:53 UTC (W3's
  step 35, after r6's boot): subscriptions 101 and 102, Configured and Valid. **Edit:** the
  walk's record put one heading line (time, device, command, duration) and a blank line before
  the answer; both are removed, and nothing of the device's answer is edited.
- `r2__show_telemetry_ietf_subscription_{101,102}_receiver.txt` and
  `r7__show_telemetry_ietf_subscription_{101,102}_receiver.txt` (C2890, C2838): `show telemetry
  ietf subscription <id> receiver` on r2 and r7 (both IOS-XE, C8000v), read through Mercury's
  reads engine (`modules.nsot.reads.run`, recorded as run
  20261110T165759372688Z-3f052671b0794d71b8b5bd024461b576) on 2026-11-10 at 16:57:59 UTC.
  Unedited, the device's trailing spaces after "Profile:" and "Explanation:" kept. r2 was
  streaming, State Connected on connection 984. r7 was not: Prometheus held no series for its
  101 or 102 in the day before. Yet r7 reads State Connected on connection 496, the connection id
  it was given at the operator's hand fix on 2026-11-08 ~20:59 UTC (C2838's amendment). So a
  device's "Connected" is not a stream, and a re-subscribe that worked shows a new connection
  id.
- `r7__show_telemetry_ietf_subscription_101_receiver.disconnected.txt` and
  `r7__show_telemetry_ietf_subscription_102_receiver.connecting.txt` (C3025): the same command
  on r7 while its receiver was down, from Mercury's record of its own reads (Show commands, run
  20261108T204653430524Z-8ee2a650e55540c9a8642ee8bf0634be on 2026-11-08, State Disconnected on
  connection 496 with "Connection is not up"; the diagnosis's read, run
  20261111T200951708284Z-8e5549961dc04326813c596e93e0933a on 2026-11-11, State Connecting on
  connection 65535). **Edit:** the collector's address to 192.0.2.10; nothing else.
- `r7__show_telemetry_internal_connection.typed.txt` (C3640): **TYPED FROM A READ, NOT A
  CAPTURE.** One line, as the operator gave it from r7's `show telemetry internal connection`
  (IOS-XE 17) through Mercury's Show commands on 2026-11-14: "496 10.255.1.10:57000 source
  10.255.4.6 Disconnecting" (the index is the connection id r7's receiver reads give, 496 in
  the captures above). The device's heading, columns and spacing are not known from it, so
  `diagnose_parse.telemetry_connection` is held to this line's words only, and says so. It is
  replaced by the device's whole answer, read through the reads engine, before the parser is
  called measured.
- `r2__show_telemetry_internal_connection.txt` (C3641): **the device's whole answer**, r2
  (IOS-XE 17.6), `show telemetry internal connection`, captured 2026-12-12 07:16 UTC through
  `scripts/nmas-capture-output` (read-only, masked: nothing masked). A heading ("Telemetry
  connections"), a column line (Index, Peer Address, Port, VRF, Source Address, State), and
  one Active row with the VRF column (0) between the port and the source. The parser reads it
  as the typed line's facts; an answer holding no row is still not captured, so a heading
  alone stays unread, never "none held".
- `collector/`: the collector's side, the kernel's socket tables on Mercury's host
  (`collector/README.md`).

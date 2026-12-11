# Cisco Packet Tracer Feasibility & Gap Analysis

This document maps every feature in the project proposal to its support status in **Cisco Packet Tracer** (tested/targeted for PT 8.x / 9.0.1) and defines the exact Packet Tracer workaround and post-migration target.

## 1. Feature Compatibility Matrix

| Proposal Feature | Proposed Command(s) | Packet Tracer Status | Packet Tracer Implementation / Workaround | Post-Migration Target (GNS3 / EVE-NG / CML) |
| :--- | :--- | :--- | :--- | :--- |
| **Dual-homed physical topology** (`ISP-A`, `ISP-B`, `R1`, `R2`, `SW1`, PCs, Internet target) | N/A | **Supported** | Use Cisco `2911` ISR routers (3 onboard GE ports), `2960-24TT` switch, `PC-PT`, and `Server-PT`. | Same topology; add `ISP-A <-> Internet-Router` indirect failure tests. |
| **NAT/PAT at Edge** | `ip nat inside source list 1 interface Gi0/1 overload` | **Supported** | Implemented on `R1` and `R2` so return traffic always traverses the active ISP without asymmetric routing. | Same config. |
| **HSRP Virtual Gateway + Preempt** | `standby 10 ip ...`, `standby 10 priority 110`, `standby 10 preempt` | **Supported** | Fully supported on `2911` `GigabitEthernet` interfaces. | Same config. |
| **OSPFv2 Internal Routing & Default Propagation** | `router ospf 1`, `default-information originate` | **Supported** | Area `0` across inter-router link (`Gi0/2`), LAN (`passive-interface Gi0/0`), `ip ospf network point-to-point`. | Same config. |
| **Cisco IP SLA Active ICMP Telemetry** | `ip sla 1` / `icmp-echo ...` / `ip sla schedule` | **Not Supported** | Cannot probe remote/upstream IPs in Packet Tracer. Replace with direct WAN interface tracking (`standby 10 track Gi0/1 20`). | Enable `ip sla 1` on `R1` probing `172.16.1.2` (`Internet-Router` on `ISP-A` path) every 5s (or 1s). |
| **Boolean Object Tracking (`track` + IP SLA)** | `track 1 ip sla 1 reachability` | **Not Supported** | Global `track <id> ip sla` is absent in PT; use legacy interface tracking `standby 10 track GigabitEthernet0/1 20`. | Enable `track 1 ip sla 1 reachability` + `standby 10 track 1 decrement 20`. |
| **Silent Upstream Black-Hole Detection** | `R1 <-> ISP-A` stays `up/up`, link beyond `ISP-A` fails | **Not Supported** | Because IP SLA is missing, PT can only detect **direct link failures** on `R1 Gi0/1` (`shutdown` or cable delete). | Fully testable in GNS3/EVE-NG by shutting `ISP-A Gi0/1 <-> Internet-Router Gi0/0`. |
| **OSPFv2 Sub-Second Fast-Hello** | `ip ospf dead-interval minimal hello-multiplier 4` | **Not Supported** | `minimal` keyword is rejected in PT. Use whole-second minimum timers: `ip ospf hello-interval 1` and `ip ospf dead-interval 3` (cuts 40s → 3s). | Enable `ip ospf dead-interval minimal hello-multiplier 4` (250 ms hello / 1 s dead). |
| **HSRP Millisecond Timers** | `standby 10 timers msec 200 msec 750` | **Version-Dependent / Limited** | Default PT-tuned config uses whole-second minimum `standby 10 timers 1 3` (1s hello / 3s hold) for reliability; test `msec` in PT 9.0.1 CLI optionally. | Enable `standby 10 timers msec 200 msec 750`. |
| **Simulation Mode Millisecond Logging** | Complex PDU continuous ICMP stream | **Supported** | Fully supported in Packet Tracer Simulation Mode with millisecond event-list timestamps. | Use Wireshark packet captures + `show` timestamps in GNS3/EVE-NG. |

## 2. What You Can Prove in Packet Tracer vs. After Migration

### Provable Right Now in Packet Tracer
1. **Baseline Vulnerability (Phase 1):**
   - Without tracking, shutting down `R1`'s WAN interface (`Gi0/1`) causes a **permanent HSRP black hole** for LAN clients unless `R1` falls back via OSPF `0.0.0.0/0` across the inter-router link (`Gi0/2`) — and with default OSPF timers (`10s / 40s`), any OSPF-dependent failover takes up to **40 seconds**.
   - Shutting down `R1`'s LAN interface (`Gi0/0`) with default HSRP timers (`3s / 10s`) demonstrates a **~10-second** gateway failover delay.
2. **PT-Tuned Automated Failover (Phase 2–3):**
   - With `standby 10 track GigabitEthernet0/1 20`, shutting down `R1`'s WAN interface (`Gi0/1`) immediately decrements R1's HSRP priority (`110 -> 90`), triggering `R2` (`priority 100`) to preempt as Active gateway within **~1–3 seconds** (`standby 10 timers 1 3`).
   - Simultaneously, `R1`'s static default route is withdrawn and `R1` switches to `R2`'s OSPF default route across `Gi0/2` (`10.0.12.2`), protecting any in-flight packets during HSRP transition (`ip ospf hello-interval 1` / `dead-interval 3`).

### Deferred Until Migration (GNS3 / EVE-NG / CML)
1. **Indirect / Upstream Black-Hole Elimination:** Proving that `R1` fails over to `R2` even when `R1 Gi0/1` stays physically `up/up` (e.g., `ISP-A Gi0/1` fails upstream), using `ip sla 1` + `track 1 ip sla 1 reachability`.
2. **True Sub-Second (< 1,000 ms) Convergence:** Achieving `< 1 s` failover using `standby 10 timers msec 200 msec 750` and `ip ospf dead-interval minimal hello-multiplier 4`.

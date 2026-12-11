# Simulation Mode Test Plan & Empirical Measurement Log

Use this procedure in Packet Tracer **Simulation Mode** to collect the millisecond timestamps required by Section 8 of [Resilient Edge Architecture.odt](file:///run/media/zlightning/Academics/university/7th-semester/CN/cn-project-resource/Resilient%20Edge%20Architecture.odt):

$$\Delta t = t_{\text{rerouted}} - t_{\text{failure}}, \quad \text{Packet Loss} = \text{count of dropped ICMP PDUs}$$

## 1. Simulation Mode Setup

1. Switch Packet Tracer from **Realtime** to **Simulation** mode.
2. Click **Edit Filters** → **IPv4** → enable **ICMP** only (optionally enable **HSRP** and **OSPF** if you want to watch control-plane frames alongside data packets).
3. Create a **Complex PDU** (open envelope with `+` icon):
   - Source: `PC1`
   - Destination IP: `8.8.8.8`
   - Application / Type: `PING`
   - Simulation Settings: **Periodic**, Interval: `0.5` seconds (500 ms) or `1` second (1000 ms) — note the chosen interval in your results table.
4. Confirm steady-state traffic flows `PC1 → SW1 → R1 → ISP-A → Internet-Router → Cloud-Server` and replies return cleanly before inducing each failure.

---

## 2. Test Cases

### Test 1 (Phase 1 Baseline): Silent Upstream Black Hole (`ISP-A Gi0/1` Down)
- **Setup:** Phase 1 Baseline configs (`phase1-baseline.pkt`).
- **Action:** On `ISP-A`, shut down `GigabitEthernet0/1` (`interface Gi0/1` → `shutdown`).
- **Expected Result in Phase 1:** `R1` keeps `Gi0/1` up/up, stays HSRP Active (`110`), and continues forwarding client ICMP packets to `ISP-A`, where they are dropped (**100% black hole**; recovery never happens automatically).

### Test 2 (Phase 1 Baseline): HSRP Default Failover (`R1 Gi0/0` Down)
- **Setup:** Phase 1 Baseline configs (restore `ISP-A Gi0/1` first with `no shutdown`).
- **Action:** Shut down `R1 GigabitEthernet0/0` (`shutdown`) or delete the `R1 <-> SW1` link. Record $t_{\text{failure}}$.
- **Expected Result:** `R2` waits out the default **10-second** HSRP Hold timer before becoming Active (~10,000 ms gap).

### Test 3 (Phase 1 Baseline): Silent OSPF Dead Timer (`40s` Convergence)
- **Setup:** Phase 1 Baseline configs.
- **Action:** Simulate a silent one-way/control-plane drop on the `R1 <-> R2` link without bringing `Gi0/2` physically down by applying a temporary hello-blocking ACL on `R2 Gi0/2`:
  ```ios
  access-list 101 deny ospf any any
  access-list 101 permit ip any any
  interface GigabitEthernet0/2
   ip access-group 101 in
  ```
  Record $t_{\text{failure}}$ when `R1` or `R2` stops receiving OSPF hellos and watch `show ip ospf neighbor` until `R2` declares `1.1.1.1` DEAD (~**40,000 ms**).
- **Cleanup:** `interface Gi0/2` → `no ip access-group 101 in`, `no access-list 101`.

### Test 4 (Phase 2–3 PT-Tuned): Automated WAN Link Failover (`R1 Gi0/1` Down)
- **Setup:** Phase 2–3 PT-Tuned configs (`phase2-3-pt-tuned.pkt`).
- **Action:** Shut down `R1 GigabitEthernet0/1` (`shutdown`). Record $t_{\text{failure}}$.
- **Expected Result:**
  1. `R1` immediately detects `Gi0/1` down, decrements HSRP priority (`110 → 90`), and withdraws its static default route.
  2. In-flight packets arriving at `R1` hairpin across `Gi0/2` (`10.0.12.2`) to `R2 → ISP-B`.
  3. `R2` (`priority 100`) preempts as HSRP Active within **~1–3 seconds** (`standby 10 timers 1 3`), shifting traffic directly onto `PC1 → SW1 → R2 → ISP-B → Internet-Router → Cloud-Server`.
- **Recovery Test:** Re-enable `R1 Gi0/1` (`no shutdown`) and verify `R1` restores priority to `110` and preempts back to Active.

### Test 5 (Phase 2–3 PT-Tuned): Tuned OSPF Dead Timer (`3s` Convergence)
- **Setup:** Phase 2–3 PT-Tuned configs.
- **Action:** Repeat the `access-list 101 deny ospf any any` test from Test 3 on `R2 Gi0/2`.
- **Expected Result:** OSPF neighbor timeout drops from **~40,000 ms** to **~3,000 ms** (`ip ospf dead-interval 3`).

### Test 6 (Post-Migration GNS3 / EVE-NG Only): Silent Upstream Black Hole + Sub-Second Failover
- **Setup:** Migrated topology with `configs/migration-ios-xe/R1-full-sla.ios` and `R2-full-sla.ios`.
- **Action:** Shut down `ISP-A Gi0/1` (`ISP-A <-> Internet-Router`) while leaving `R1 Gi0/1` physically `up/up`.
- **Expected Result:** `IP SLA 1` detects `172.16.1.2` unreachable → `Track 1` transitions `DOWN` → `R1` withdraws `0.0.0.0/0` and decrements HSRP (`110 → 90`) → `R2` preempts (`timers msec 200 msec 750`) → OSPF Fast-Hello (`250 ms` / `1 s`).

---

## 3. Empirical Results Table

| Test Case | Environment | Failure Mode | PDU Interval (ms) | $t_{\text{failure}}$ (s) | $t_{\text{rerouted}}$ (s) | $\Delta t$ (ms) | Dropped PDUs | Notes / Screenshot Ref |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Test 1 | PT Baseline | Upstream `ISP-A Gi0/1` down | | | N/A (Black Hole) | ∞ | 100% | |
| Test 2 | PT Baseline | `R1 Gi0/0` LAN down (HSRP 3/10) | | | | | | |
| Test 3 | PT Baseline | Silent OSPF loss (10/40) | | | | | | |
| Test 4 | PT Tuned | `R1 Gi0/1` WAN down (Track + 1/3) | | | | | | |
| Test 5 | PT Tuned | Silent OSPF loss (1/3) | | | | | | |
| Test 6 | GNS3/EVE-NG | Upstream `ISP-A Gi0/1` down (IP SLA + msec) | | | | | | Deferred until migration |

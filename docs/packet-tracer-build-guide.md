# Cisco Packet Tracer Build & Verification Guide

## 1. Assemble the Topology in Packet Tracer

1. Launch Cisco Packet Tracer (`packettracer`).
2. Place the following devices on the Logical workspace:
   - **5 × `2911` Routers:** Rename to `R1`, `R2`, `ISP-A`, `ISP-B`, `Internet-Router`.
   - **1 × `2960-24TT` Switch:** Rename to `SW1`.
   - **2 × `PC-PT`:** Rename to `PC1`, `PC2`.
   - **1 × `Server-PT`:** Rename to `Cloud-Server`.
3. Cable the devices using the exact port mapping in [topology-and-addressing.md](topology-and-addressing.md).

## 2. Configure End Hosts (`PC1`, `PC2`, `Cloud-Server`)

Open each device → **Desktop** → **IP Configuration**:

- **`PC1`**:
  - IPv4 Address: `192.168.10.10`
  - Subnet Mask: `255.255.255.0`
  - Default Gateway: `192.168.10.1`
- **`PC2`**:
  - IPv4 Address: `192.168.10.11`
  - Subnet Mask: `255.255.255.0`
  - Default Gateway: `192.168.10.1`
- **`Cloud-Server`**:
  - IPv4 Address: `8.8.8.8`
  - Subnet Mask: `255.255.255.0`
  - Default Gateway: `8.8.8.1`

## 3. Apply Phase 1 Baseline IOS Configs

On each router and switch, open the **CLI** tab (answer `no` if prompted by the initial configuration dialog) and paste the corresponding file from `configs/packet-tracer/phase1-baseline/`:

1. `SW1.ios` → `SW1`
2. `Internet-Router.ios` → `Internet-Router`
3. `ISP-A.ios` → `ISP-A`
4. `ISP-B.ios` → `ISP-B`
5. `R1.ios` → `R1`
6. `R2.ios` → `R2`

Save the `.pkt` file as `phase1-baseline.pkt` inside this repository once verified.

## 4. Baseline Connectivity & State Verification

Wait ~30–40 seconds (or click **Fast Forward Time**) for OSPF and HSRP to converge, then verify:

### On `R1`
```ios
show standby brief
```
Expected: `Gi0/0`, Group `10`, Priority `110` (`P` preempt), State `Active`, Standby `192.168.10.3`, Virtual IP `192.168.10.1`.

```ios
show ip ospf neighbor
```
Expected: `2.2.2.2` in state `FULL` on `GigabitEthernet0/2`.

```ios
show ip route
```
Expected: `S* 0.0.0.0/0 [1/0] via 203.0.113.1`.

### On `PC1` (Command Prompt)
```text
ping 192.168.10.1
ping 8.8.8.8
tracert 8.8.8.8
```
Expected `tracert` hop order: `192.168.10.2` (`R1`) → `203.0.113.1` (`ISP-A`) → `172.16.1.2` (`Internet-Router`) → `8.8.8.8` (`Cloud-Server`).

### On `R1` (NAT Check)
```ios
show ip nat translations
```
Expected: ICMP entries translating `192.168.10.10` to `203.0.113.2`.

## 5. Upgrade to Phase 2–3 Packet Tracer Tuned Configs

Apply the commands in `configs/packet-tracer/phase2-3-pt-tuned/README-delta.md` (or paste `phase2-3-pt-tuned/R1.ios` and `R2.ios`), save as `phase2-3-pt-tuned.pkt`, and verify:

```ios
show standby
```
Expected on `R1`:
- `Hello time 1 sec, hold time 3 sec` (or millisecond timers if accepted by your PT build)
- `Track interface GigabitEthernet0/1 state Up decrement 20`

```ios
show ip ospf interface GigabitEthernet0/2
```
Expected: `Network Type POINT_TO_POINT`, `Hello 1, Dead 3`.

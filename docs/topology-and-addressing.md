# Topology & IPv4 Addressing Blueprint

## 1. Logical Topology

```text
                     ┌──────────────────────┐
                     │  Cloud-Server        │
                     │  8.8.8.8 /24         │
                     │  GW: 8.8.8.1         │
                     └──────────┬───────────┘
                                │ Fa0 <-> Gi0/2 (8.8.8.0/24)
                     ┌──────────┴───────────┐
                     │   Internet-Router    │
                     └────┬────────────┬────┘
         172.16.1.0/30    │            │    172.16.2.0/30
        (Gi0/0 <-> Gi0/1) │            │ (Gi0/1 <-> Gi0/1)
                     ┌────┴─────┐ ┌────┴─────┐
                     │  ISP-A   │ │  ISP-B   │
                     └────┬─────┘ └────┬─────┘
         203.0.113.0/30   │            │   198.51.100.0/30
        (Gi0/0 <-> Gi0/1) │            │ (Gi0/0 <-> Gi0/1)
                     ┌────┴─────┐ ┌────┴─────┐
                     │   R1     ├─┤   R2     │
                     │ (Active) │ │(Standby) │
                     └────┬─────┘ └────┬─────┘
              Gi0/0       │  Gi0/2     │       Gi0/0
       192.168.10.2/24    │ 10.0.12/30 │  192.168.10.3/24
                          └─────┬──────┘
                     VIP: 192.168.10.1 (HSRP Group 10)
                                │
                     ┌──────────┴───────────┐
                     │   SW1 (2960-24TT)    │
                     └───┬──────────────┬───┘
                  Fa0/3  │              │ Fa0/4
               ┌─────────┴──┐        ┌──┴─────────┐
               │    PC1     │        │    PC2     │
               │ .10 /24    │        │ .11 /24    │
               └────────────┘        └────────────┘
```

> **Why `Internet-Router` is included:**
> Connecting both `ISP-A` and `ISP-B` to `Internet-Router` with `Cloud-Server` (`8.8.8.8`) behind it gives you a single consistent destination for continuous ICMP PDUs in Packet Tracer **and** creates an upstream link (`ISP-A Gi0/1 <-> Internet-Router Gi0/0`) for testing silent upstream black-hole failures after migrating to GNS3/EVE-NG.

## 2. Packet Tracer Device Inventory

| Device Name | Packet Tracer Model | Role |
| :--- | :--- | :--- |
| `R1` | `2911` (ISR Router) | Primary Edge Router (HSRP Active, Priority 110) |
| `R2` | `2911` (ISR Router) | Backup Edge Router (HSRP Standby, Priority 100) |
| `ISP-A` | `2911` (ISR Router) | Primary Upstream ISP Transit |
| `ISP-B` | `2911` (ISR Router) | Secondary Upstream ISP Transit |
| `Internet-Router` | `2911` (ISR Router) | Simulated Internet Core |
| `SW1` | `2960-24TT` | Enterprise Access Layer Switch |
| `PC1` | `PC-PT` | Primary Test Client |
| `PC2` | `PC-PT` | Secondary Test Client |
| `Cloud-Server` | `Server-PT` | Simulated Internet Target (`8.8.8.8`) |

> **Hardware note:** The Cisco `2911` has **3 built-in GigabitEthernet ports** (`Gi0/0`, `Gi0/1`, `Gi0/2`), so no extra HWIC modules need to be installed.

## 3. Physical Cabling Table

| Source Device | Source Port | Destination Device | Destination Port | Cable Type (PT) |
| :--- | :--- | :--- | :--- | :--- |
| `R1` | `GigabitEthernet0/0` | `SW1` | `FastEthernet0/1` | Copper Straight-Through |
| `R2` | `GigabitEthernet0/0` | `SW1` | `FastEthernet0/2` | Copper Straight-Through |
| `PC1` | `FastEthernet0` | `SW1` | `FastEthernet0/3` | Copper Straight-Through |
| `PC2` | `FastEthernet0` | `SW1` | `FastEthernet0/4` | Copper Straight-Through |
| `R1` | `GigabitEthernet0/2` | `R2` | `GigabitEthernet0/2` | Copper Cross-Over (or Auto) |
| `R1` | `GigabitEthernet0/1` | `ISP-A` | `GigabitEthernet0/0` | Copper Cross-Over (or Auto) |
| `R2` | `GigabitEthernet0/1` | `ISP-B` | `GigabitEthernet0/0` | Copper Cross-Over (or Auto) |
| `ISP-A` | `GigabitEthernet0/1` | `Internet-Router` | `GigabitEthernet0/0` | Copper Cross-Over (or Auto) |
| `ISP-B` | `GigabitEthernet0/1` | `Internet-Router` | `GigabitEthernet0/1` | Copper Cross-Over (or Auto) |
| `Internet-Router` | `GigabitEthernet0/2` | `Cloud-Server` | `FastEthernet0` | Copper Cross-Over (or Auto) |

## 4. IPv4 Addressing Plan

| Segment | Subnet / Mask | Device | Interface | IP Address | Gateway / Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Enterprise LAN** | `192.168.10.0/24` | HSRP VIP (Group 10) | Virtual | `192.168.10.1` | Virtual GW for LAN |
| | `255.255.255.0` | `R1` | `Gi0/0` | `192.168.10.2` | HSRP Priority `110` |
| | | `R2` | `Gi0/0` | `192.168.10.3` | HSRP Priority `100` |
| | | `PC1` | `Fa0` | `192.168.10.10` | GW `192.168.10.1` |
| | | `PC2` | `Fa0` | `192.168.10.11` | GW `192.168.10.1` |
| **Inter-Router** | `10.0.12.0/30` | `R1` | `Gi0/2` | `10.0.12.1` | OSPF Area `0` (P2P) |
| | `255.255.255.252` | `R2` | `Gi0/2` | `10.0.12.2` | OSPF Area `0` (P2P) |
| **WAN-A** | `203.0.113.0/30` | `ISP-A` | `Gi0/0` | `203.0.113.1` | Upstream GW for `R1` |
| | `255.255.255.252` | `R1` | `Gi0/1` | `203.0.113.2` | NAT Outside |
| **WAN-B** | `198.51.100.0/30` | `ISP-B` | `Gi0/0` | `198.51.100.1` | Upstream GW for `R2` |
| | `255.255.255.252` | `R2` | `Gi0/1` | `198.51.100.2` | NAT Outside |
| **ISP-A Core** | `172.16.1.0/30` | `ISP-A` | `Gi0/1` | `172.16.1.1` | — |
| | `255.255.255.252` | `Internet-Router` | `Gi0/0` | `172.16.1.2` | IP SLA probe target (migration) |
| **ISP-B Core** | `172.16.2.0/30` | `ISP-B` | `Gi0/1` | `172.16.2.1` | — |
| | `255.255.255.252` | `Internet-Router` | `Gi0/1` | `172.16.2.2` | — |
| **Cloud Target** | `8.8.8.0/24` | `Internet-Router` | `Gi0/2` | `8.8.8.1` | GW for `Cloud-Server` |
| | `255.255.255.0` | `Cloud-Server` | `Fa0` | `8.8.8.8` | GW `8.8.8.1` |

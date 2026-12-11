# Resilient Dual-Homed Enterprise Edge Architecture

Implementation workspace for the project proposal in [Resilient Edge Architecture.odt](file:///run/media/zlightning/Academics/university/7th-semester/CN/cn-project-resource/Resilient%20Edge%20Architecture.odt).

This repository takes the architecture as far as **Cisco Packet Tracer (9.0.1)** supports natively, while keeping the addressing, topology, and configuration structure clean for a later migration to **GNS3 / EVE-NG / Cisco Modeling Labs (CML) / physical IOS-XE**.

## Directory Structure

- `docs/`
  - [packet-tracer-gap-analysis.md](docs/packet-tracer-gap-analysis.md) — Exact breakdown of what works in Packet Tracer, what requires PT-adapted equivalents, and what is deferred until migration.
  - [topology-and-addressing.md](docs/topology-and-addressing.md) — Device models, cabling, and IPv4 addressing plan.
  - [packet-tracer-build-guide.md](docs/packet-tracer-build-guide.md) — Step-by-step Packet Tracer assembly, verification commands, and troubleshooting.
  - [simulation-test-plan.md](docs/simulation-test-plan.md) — Simulation Mode experiment procedure, failure-injection cases, and results table.
- `configs/packet-tracer/phase1-baseline/` — Baseline configs (default 10s/40s OSPF, default 3s/10s HSRP, no tracking) to measure the ~30–40 s failure & black-hole baseline.
- `configs/packet-tracer/phase2-3-pt-tuned/` — Maximum Packet Tracer implementation (HSRP direct interface tracking, 1s/3s HSRP timers, 1s/3s OSPF timers, OSPF default-route fallback).
- `configs/migration-ios-xe/` — Drop-in configs for GNS3 / EVE-NG / real IOS adding `ip sla`, `track ... ip sla ... reachability`, sub-second OSPF (`dead-interval minimal hello-multiplier 4`), and millisecond HSRP timers (`timers msec 200 msec 750`).

## Recommended Execution Order

1. Build the physical topology in Cisco Packet Tracer following [topology-and-addressing.md](docs/topology-and-addressing.md).
2. Paste the configs from `configs/packet-tracer/phase1-baseline/` and record baseline failover / black-hole metrics using [simulation-test-plan.md](docs/simulation-test-plan.md).
3. Apply the delta / full configs from `configs/packet-tracer/phase2-3-pt-tuned/` and re-test local WAN link failover (`R1 <-> ISP-A`).
4. When migrating to GNS3 / EVE-NG / CML, apply `configs/migration-ios-xe/` on `R1` and `R2` to enable upstream IP SLA probing and sub-second convergence.

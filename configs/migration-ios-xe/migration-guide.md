# Migration Guide: Packet Tracer -> GNS3 / EVE-NG / CML

When you migrate off Cisco Packet Tracer to an emulator running real Cisco IOS / IOS-XE images (such as `c7200`, `IOSv`, or `CSR1000v` / `C8000v`), keep the exact same topology, IPv4 plan, `ISP-A`, `ISP-B`, `Internet-Router`, `SW1`, `PC1`, `PC2`, and `Cloud-Server` configs, and apply:

- [R1-full-sla.ios](R1-full-sla.ios) on `R1`
- [R2-full-sla.ios](R2-full-sla.ios) on `R2`

## What Changes on Migration

1. **Active Upstream Telemetry (`ip sla 1` + `track 1`):**
   - `R1` continuously probes `172.16.1.2` (`Internet-Router` on the `ISP-A` path) via `Gi0/1`.
   - A dedicated static route (`ip route 172.16.1.0 255.255.255.252 203.0.113.1`) ensures the probe never bypasses `ISP-A` through `R2`.
   - Both `standby 10 track 1 decrement 20` and `ip route 0.0.0.0 0.0.0.0 203.0.113.1 track 1` bind to `Track 1`, eliminating silent upstream black holes even when `R1 Gi0/1` stays `up/up`.
2. **True Sub-Second OSPF Fast-Hello:**
   - Replaces `ip ospf hello-interval 1` / `dead-interval 3` with `ip ospf dead-interval minimal hello-multiplier 4` (250 ms hello, 1 s dead).
3. **Millisecond HSRP Timers:**
   - Replaces `standby 10 timers 1 3` with `standby 10 timers msec 200 msec 750` (and `standby version 2`).

## Migration Verification Commands

```ios
show ip sla summary
show ip sla statistics 1
show track 1
show standby brief
show ip ospf interface GigabitEthernet0/2
show ip route 0.0.0.0
```

# Phase 2–3 Packet Tracer Delta (From Phase 1 Baseline)

If you already loaded `configs/packet-tracer/phase1-baseline/` onto all devices, you do **not** need to touch `ISP-A`, `ISP-B`, `Internet-Router`, `SW1`, `PC1`, `PC2`, or `Cloud-Server`. Only apply these updates to `R1` and `R2`.

## R1 Delta Commands

```ios
configure terminal
interface GigabitEthernet0/0
 standby 10 timers 1 3
 standby 10 track GigabitEthernet0/1 20
exit
interface GigabitEthernet0/2
 ip ospf network point-to-point
 ip ospf hello-interval 1
 ip ospf dead-interval 3
exit
end
write memory
```

## R2 Delta Commands

```ios
configure terminal
interface GigabitEthernet0/0
 standby 10 timers 1 3
exit
interface GigabitEthernet0/2
 ip ospf network point-to-point
 ip ospf hello-interval 1
 ip ospf dead-interval 3
exit
end
write memory
```

> **Optional PT 9.0.1 Check:** On `R1` and `R2` `GigabitEthernet0/0`, test `standby 10 timers msec 200 msec 750`. If Packet Tracer accepts it on both routers, keep it; if it prints `% Invalid input detected`, leave `standby 10 timers 1 3` in place.

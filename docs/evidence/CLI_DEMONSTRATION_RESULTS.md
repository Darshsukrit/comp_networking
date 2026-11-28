# CLI Demonstration Results

**Project:** VLANWeaver — IEEE 802.1Q VLAN Tagging & Inter-VLAN Trunking Backend  
**Version:** 1.0.0  
**Date:** 2026-11-28  
**Command:** `python -c "from vlanweaver.cli import main; main(['demo'])"`  
**Note:** `python -m vlanweaver` does not work (no `__main__.py`); use the `vlanweaver.cli.main` entry point instead.

---

## Topology built (campus demo)

| Component | Value |
|-----------|-------|
| VLANs | 10, 20, 30, 40 |
| Switches | SW1, SW2 |
| End devices | PC1–PC8 |
| Trunk | SW1:Trunk1 ↔ SW2:Trunk2 (allowed VLANs 10, 20, 30, 40) |

Configuration validated: **OK**

---

## Scenario results

| Test | Scenario | Result | Key detail |
|------|----------|--------|------------|
| 1 | Same-VLAN unicast (PC1 → PC2, VLAN 10) | DELIVERED | 1 forwarding decision; flooded within VLAN 10 on unknown unicast |
| 2 | Cross-switch same-VLAN unicast (PC1 → PC5, VLAN 10) | DELIVERED | 1 trunk crossing; tagged on SW1:Trunk1, untagged on SW2:Trunk2 egress |
| 3 | Broadcast isolation (broadcast in VLAN 10 from PC1) | DELIVERED | Flooded within VLAN 10; no VLAN 20 leakage; no ingress loopback |
| 4 | Cross-VLAN isolation (PC1 VLAN 10 → PC3 VLAN 20) | DROPPED | `Drop reason: Destination not reached`; Layer 2 only, no routing |

---

## MAC tables after demo

| Switch | Entries |
|--------|---------|
| SW1 | `00:00:00:00:00:01@10` → Port1 |
| SW2 | `00:00:00:00:00:01@10` → Trunk2 |

MAC learning is VLAN-scoped: `MAC@20` is not present in either table (no cross-VLAN association).

---

## Simulation state

| Metric | Value |
|--------|-------|
| State | RUNNING |
| Packets processed | 4 |
| Packets delivered | 3 |
| Packets dropped | 1 |

---

## PCAP export

| Field | Value |
|-------|-------|
| File | `evidence/pcap/campus_demo.pcap` |
| Packets | 6 |
| VLAN-tagged | 0 (campus demo egress frames are untagged at access ports) |
| Format | libpcap, link type Ethernet (1) |

---

## Conclusion

**All 4 campus demo scenarios pass.** The backend correctly delivers same-VLAN unicast, crosses switches over a trunk, isolates broadcasts within a VLAN, and blocks cross-VLAN traffic. MAC tables are populated correctly and VLAN-scoped on both switches.

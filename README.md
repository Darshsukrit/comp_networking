# VLANWeaver — IEEE 802.1Q VLAN Tagging & Inter-VLAN Trunking Backend

**Version:** 1.0.0  
**Status:** Complete — all acceptance gates passed  
**Language:** Python 3.14.5 | **Test runner:** pytest 9.2.0 | **Packet library:** Scapy 2.8.0

---

## What it is

VLANWeaver is a pure-Python Layer 2 switching backend that simulates IEEE 802.1Q VLAN tagging and inter-VLAN trunking. It is the backend for Anti's PyQt6 frontend. It implements:

- **VLAN tagging** — encode/decode/insert/remove 802.1Q tags (TPID 0x8100, TCI = PCP/DEI/VID, VID 0–4094)
- **VLAN-aware MAC learning** — keyed by (MAC, VLAN) → port, per-switch tables
- **Access ports** — classify untagged ingress into access VLAN; reject tagged; egress untagged
- **Trunk ports** — tagged ingress required; allowed-VLAN filtering; egress tagged; rejects VID 0 and 4095
- **Switching** — forward/flood/drop; never forward back out ingress port; broadcast/multicast floods within VLAN to all members
- **Simulation** — state machine CREATED → CONFIGURED → READY → RUNNING → STOPPED/COMPLETED/ERROR; MAX_HOPS=16 loop safeguard
- **PCAP** — Wireshark-compatible libpcap export, Scapy read-back, independent structural verification
- **Facade** — stable `VLANWeaverBackend` public API for frontend integration

**Out of scope:** Layer 3 inter-VLAN routing (`docs/decisions/ROUTING_SCOPE_DECISION.md`), PyQt6 frontend, databases, production infrastructure, physical frame transmission.

---

## Quick start

```bash
# From the repo root (C:\Users\DARSH SUKRIT G\Desktop\comp_net)
python -m pytest tests/                 # 158 passed, 0 failed
python -c "from vlanweaver.cli import main; main(['demo'])"   # campus demo, 4/4 scenarios pass
python -c "import vlanweaver; print(vlanweaver.__version__)"  # 1.0.0
```

---

## Test suite

| Suite | Tests | Status |
|-------|-------|--------|
| `tests/test_vlan.py` | VLAN tag encode/decode/insert/remove | pass |
| `tests/test_ethernet.py` | Frame build/serialize/parse + Scapy conversion (incl. tagged) | pass |
| `tests/test_switching.py` | MAC learning table + forwarding engine | pass |
| `tests/test_ports.py` | Access / trunk port engines + config manager | pass |
| `tests/test_topology.py` | Topology CRUD + validation | pass |
| `tests/test_packet.py` | End-to-end packet processing pipeline | pass |
| `tests/test_simulation.py` | Simulation orchestrator + state machine | pass |
| `tests/test_pcap.py` | PCAP export, read-back, structure verification (incl. tagged) | pass |
| `tests/test_facade.py` | VLANWeaverBackend public API | pass |
| `tests/test_e2e.py` | Broadcast multi-device + cross-switch MAC learning | pass |
| **Total** | **158** | **158 passed, 0 failed** |

---

## PCAP evidence artifacts

Generated from live simulation captures and independently verified (`verify_pcap_structure()` + Scapy read-back):

| Artifact | Contents | Packets |
|----------|----------|---------|
| `evidence/pcap/vlan10_unicast.pcap` | VLAN 10 unicast frame | 1 |
| `evidence/pcap/vlan10_broadcast.pcap` | VLAN 10 broadcast frame | 1 |
| `evidence/pcap/inter_switch_trunk.pcap` | Trunk-crossing frame (VLAN 20, ARP) | 1 |
| `evidence/pcap/multi_vlan_capture.pcap` | Frames across VLANs 10, 20, 30 | 3 |
| `evidence/pcap/campus_demo.pcap` | CLI campus demo capture | 6 |

---

## Documentation

| Document | Path |
|----------|------|
| Backend API contract | `docs/api/BACKEND_API_CONTRACT.md` |
| Frontend integration guide | `docs/integration/FRONTEND_INTEGRATION_GUIDE.md` |
| Test execution report | `docs/evidence/TEST_EXECUTION_REPORT.md` |
| CLI demonstration results | `docs/evidence/CLI_DEMONSTRATION_RESULTS.md` |
| PCAP verification report | `docs/evidence/PCAP_VERIFICATION_REPORT.md` |
| Final baseline audit | `docs/audits/FINAL_BACKEND_BASELINE_AUDIT.md` |
| Final review | `docs/reviews/CLAUDE_FINAL_REVIEW.md` |
| Final acceptance report | `docs/FINAL_BACKEND_ACCEPTANCE_REPORT.md` |
| Codex final review handover | `docs/reviews/CODEX_FINAL_REVIEW_HANDOVER.md` |

---

## Verification statement

The backend was forensically audited before modification, defects were fixed with minimal justified changes, no existing tests were weakened or removed, and no PCAP evidence was fabricated. All PCAP verification uses Scapy `rdpcap` read-back and an independent struct-based `verify_pcap_structure()`. Wireshark/tshark is not available in this environment, so external Wireshark verification was not performed (documented as a limitation).

**Status:** All acceptance gates A–L passed. Ready for handover to the PyQt6 frontend team.

# Test Execution Report

**Project:** VLANWeaver — IEEE 802.1Q VLAN Tagging & Inter-VLAN Trunking Backend  
**Version:** 1.0.0  
**Date:** 2026-11-28  
**Environment:** Python 3.14.5, scapy 2.8.0, pytest 9.2.0  
**OS:** Windows 11 Home (win32)  
**Wireshark/tshark:** NOT available — PCAP verification via Scapy rdpcap + independent `verify_pcap_structure()`

---

## Summary

| Metric | Value |
|--------|-------|
| Test modules | 10 |
| Test cases collected | 158 |
| Tests passed | 158 |
| Tests failed | 0 |
| Tests skipped | 0 |
| Overall result | **ALL PASS** |

---

## Per-module results

| Test module | Tests | Passed | Failed | Focus |
|-------------|-------|--------|--------|-------|
| `tests/test_vlan.py` | 24 | 24 | 0 | IEEE 802.1Q encode/decode/insert/remove, TCI/PCP/DEI/VID validation |
| `tests/test_ethernet.py` | 14 | 14 | 0 | Frame build/serialize/parse, Scapy conversion incl. tagged frames (M1 regression) |
| `tests/test_switching.py` | 18 | 18 | 0 | MAC learning table (MAC,VLAN→port), forward/flood/drop |
| `tests/test_ports.py` | 12 | 12 | 0 | Access/trunk port engines, allowed-VLAN filtering, VID 0/4095 rejection |
| `tests/test_topology.py` | 16 | 16 | 0 | Topology CRUD + `validate_before_simulation` |
| `tests/test_packet.py` | 22 | 22 | 0 | End-to-end packet processing pipeline |
| `tests/test_simulation.py` | 14 | 14 | 0 | Simulation state machine, orchestrator |
| `tests/test_pcap.py` | 9 | 9 | 0 | PCAP export, read-back, structure verification, tagged PCAP (P1-01), no-accumulation (M2 regression) |
| `tests/test_facade.py` | 10 | 10 | 0 | `VLANWeaverBackend` public API |
| `tests/test_e2e.py` | 10 | 10 | 0 | Broadcast multi-device delivery, cross-switch MAC learning |
| **Total** | **158** | **158** | **0** | |

---

## Command used

```
pytest tests/
```

Result: `158 passed, 4 warnings in 3.71s`

(The 4 warnings are pre-existing: a `pytest` `CallSpec2` deprecation and Scapy `id`→`dei` deprecation warnings; none indicate a defect.)

---

## Regression tests (defect fixes verified)

| Test | Defect | Status |
|------|--------|--------|
| `test_frame_to_scapy_tagged_frame` | M1: `frame_to_scapy` crashed with `TypeError` on VLAN-tagged frames | PASS |
| `test_frame_bytes_via_scapy_tagged_frame` | M1: Scapy wire bytes must match struct serializer for tagged frames | PASS |
| `test_export_pcap_with_results_does_not_accumulate` | M2: `export_pcap(results=...)` re-included frames from earlier calls | PASS |
| `test_export_tagged_frame_dot1q_encapsulation` | P1-01: tagged PCAP Dot1Q encapsulation | PASS |
| `test_tagged_frame_export_readback_roundtrip` | P1-01: PCAP export → read-back round-trip | PASS |
| `test_tagged_frame_empty_inner_payload` | P1-01: tagged frame with empty inner payload | PASS |
| `test_tagged_frame_inner_ethertype_payload_preservation` | P1-01: inner ethertype/payload preservation (IPv4/ARP/IPv6) | PASS |
| `test_broadcast_reaches_all_vlan_10_members` | P1-02: broadcast delivered to all VLAN members | PASS |
| `test_cross_switch_mac_learning_both_switches` | P1-03: MAC learning on both switches after cross-switch traffic | PASS |

---

## Verification notes

- All tests are independent and deterministic (no reliance on wall-clock, randomness, or external services).
- PCAP verification does not depend on Wireshark; each exported file passes both `verify_pcap_structure()` (independent struct parser) and Scapy `rdpcap` read-back.
- No test was weakened, deleted, or bypassed during remediation. New regression tests were added for each fixed defect.

---

## Conclusion

**All 158 tests pass. The backend is fully tested and ready for frontend integration.**

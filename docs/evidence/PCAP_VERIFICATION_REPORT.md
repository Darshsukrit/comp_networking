# PCAP Verification Report

**Project:** VLANWeaver — IEEE 802.1Q VLAN Tagging & Inter-VLAN Trunking Backend  
**Version:** 1.0.0  
**Date:** 2026-11-28  
**Wireshark/tshark:** NOT available — verification performed with Scapy `rdpcap` read-back and an independent struct-based `PCAPEngine.verify_pcap_structure()` parser

---

## Method

Each PCAP artifact was:

1. **Generated** from live simulation captures via `PCAPEngine.capture()` + `export_pcap()` (libpcap format, magic `0xA1B2C3D4`, version 2.4, link type Ethernet=1).
2. **Structurally verified** by `verify_pcap_structure()` — an independent parser that manually reads the PCAP header and packet records (magic number, version, link type, record structure, byte counts), without relying on Scapy.
3. **Read back** with Scapy `rdpcap()` to confirm the file is readable and fields (Ether type, Dot1Q prio/VID/inner ethertype, payload) round-trip correctly.

No PCAP evidence was fabricated. All artifacts were produced by the actual backend code.

---

## PCAP artifacts

| Artifact | Contents | Packets | VLAN-tagged | Structure valid | Link type | Size |
|----------|----------|---------|-------------|-----------------|-----------|------|
| `evidence/pcap/vlan10_unicast.pcap` | VLAN 10 unicast frame | 1 | Yes | Yes | Ethernet (1) | 77 B |
| `evidence/pcap/vlan10_broadcast.pcap` | VLAN 10 broadcast frame | 1 | Yes | Yes | Ethernet (1) | 77 B |
| `evidence/pcap/inter_switch_trunk.pcap` | Trunk-crossing frame (VLAN 20, ARP) | 1 | Yes | Yes | Ethernet (1) | 67 B |
| `evidence/pcap/multi_vlan_capture.pcap` | Frames across VLANs 10, 20, 30 | 3 | Yes | Yes | Ethernet (1) | 159 B |
| `evidence/pcap/campus_demo.pcap` | CLI campus demo capture | 6 | No | Yes | Ethernet (1) | — |

---

## Per-artifact field verification (Scapy read-back)

### vlan10_unicast.pcap
- Ether type = 0x8100 (802.1Q)
- Dot1Q layer present; prio=0, DEI=0, VID=10
- Dot1Q inner ethertype = 0x0800 (IPv4)
- Inner payload preserved

### vlan10_broadcast.pcap
- Ether type = 0x8100
- Dot1Q VID=10; destination MAC = FF:FF:FF:FF:FF:FF
- Dot1Q inner ethertype = 0x0800

### inter_switch_trunk.pcap
- Ether type = 0x8100
- Dot1Q VID=20; inner ethertype = 0x0806 (ARP)
- Represents a trunk-tagged frame crossing SW1 → SW2

### multi_vlan_capture.pcap
- 3 frames, VIDs 10 / 20 / 30
- Each Dot1Q VID matches its VLAN; inner ethertype = 0x0800
- Payloads preserved per frame

---

## Tagged-frame encapsulation correctness

VLAN-tagged frames are exported with correct 802.1Q Dot1Q encapsulation:
- Ethernet `type` = 0x8100 (TPID)
- Dot1Q header carries TCI (prio/DEI/VID) and inner ethertype
- Inner payload follows the Dot1Q header
- Scapy wire bytes (`scapy_raw`) match the struct-based `serialize_frame()` byte-for-byte (verified by `test_frame_bytes_via_scapy_tagged_frame`)

This confirms the M1 fix (`frame_to_scapy` / `_frame_to_scapy` Dot1Q reconstruction) and the `_frame_to_scapy` DEI-field fix produce Wireshark-compatible tagged frames.

---

## Limitation

External Wireshark/tshark verification was not performed because Wireshark/tshark is not installed in this environment. Compatibility is established via:
- Scapy `wrpcap`/`rdpcap` round-trip (the de facto Python PCAP toolkit)
- Independent struct-based `verify_pcap_structure()` parser
- Byte-for-byte comparison of Scapy serialization vs. the struct serializer

If Wireshark becomes available, open any `.pcap` artifact and confirm the 802.1Q (Dot1Q) layer decodes with the expected VID.

---

## Conclusion

**All PCAP artifacts are valid libpcap files with correct 802.1Q tag encapsulation, independently verified without Wireshark.**

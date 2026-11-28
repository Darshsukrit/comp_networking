# Frontend Integration Guide — VLANWeaver Backend

**Project:** VLANWeaver — IEEE 802.1Q VLAN Tagging & Inter-VLAN Trunking Backend  
**Version:** 1.0.0  
**Backend:** `vlanweaver.facade.VLANWeaverBackend`  
**Target frontend:** Anti's PyQt6 application  
**Date:** 2026-11-28

---

## Purpose

This guide shows how to integrate the PyQt6 frontend with the VLANWeaver Layer 2 backend. The backend exposes a single stable facade class, `VLANWeaverBackend`, and requires no GUI, database, or production infrastructure.

---

## Architecture boundary

| Layer | Responsibility |
|-------|----------------|
| Frontend (PyQt6) | UI, topology visualization, user input, VLAN/device configuration forms |
| Backend (this repo) | VLAN tagging, MAC learning, forwarding, simulation, PCAP export |

The frontend should **not** call `vlanweaver.*` implementation modules directly. It must use `VLANWeaverBackend` and the exported data models/exceptions only.

---

## Integration lifecycle

```
create_network
    → add_vlan / add_device / add_switch / add_port_to_* / add_link
    → validate_network
    → initialize_simulation
    → start_simulation
    → process_packet (repeat as needed)
    → export_pcap / get_mac_table / get_events (inspection)
    → stop_simulation / reset_simulation
```

### Typical flow

1. `create_network(name)` → network id
2. Register VLANs, devices, switches, ports, links
3. `validate_network(network_id)` → must return `[]`
4. `initialize_simulation(network_id)` → simulation id (state: READY)
5. `start_simulation(simulation_id)` → state: RUNNING
6. `process_packet(simulation_id, source_device, dest_mac, vlan_id, payload)` → `PacketResult`
7. Inspect results: `get_mac_table`, `get_events`, `get_packet_history`
8. `export_pcap(path)` → save `.pcap` for Wireshark/Scapy inspection

---

## Executable integration example

Save the following as `frontend_integration_example.py` in the repo root and run with `python frontend_integration_example.py`.

```python
"""
Executable VLANWeaver frontend integration example.

Demonstrates: topology configuration, packet processing, MAC table inspection,
and PCAP export. Run: python frontend_integration_example.py
"""
from vlanweaver import VLANWeaverBackend
from vlanweaver.models import MACAddress


def build_campus(backend):
    net = backend.create_network("campus")

    # VLANs
    backend.add_vlan(net, 10, "Sales")
    backend.add_vlan(net, 20, "Engineering")

    # Switches and end devices
    backend.add_switch(net, "SW1")
    backend.add_switch(net, "SW2")
    backend.add_device(net, "PC1", "00:00:00:00:00:01", "Port1", 10)
    backend.add_device(net, "PC2", "00:00:00:00:00:02", "Port1", 10)
    backend.add_device(net, "PC5", "00:00:00:00:00:05", "Port5", 10)

    # Trunk ports + inter-switch link
    backend.add_port_to_switch(net, "SW1", "Trunk1", "trunk", None, [10, 20])
    backend.add_port_to_switch(net, "SW2", "Trunk2", "trunk", None, [10, 20])
    backend.add_link(net, "SW1", "Trunk1", "SW2", "Trunk2")

    return net


def main():
    backend = VLANWeaverBackend()
    net = build_campus(backend)

    # Validate before simulating
    issues = backend.validate_network(net)
    assert not issues, f"Topology validation failed: {issues}"
    print("[OK] topology valid")

    sim = backend.initialize_simulation(net)
    backend.start_simulation(sim)

    # Same-VLAN unicast PC1 -> PC2 (VLAN 10)
    r1 = backend.process_packet(sim, "PC1", MACAddress("00:00:00:00:00:02"), 10, b"sales-data")
    print(f"PC1->PC2 delivered={r1.delivered} dropped={r1.dropped} reason={r1.drop_reason}")

    # Cross-switch same-VLAN unicast PC1 -> PC5 (VLAN 10, traverses trunk)
    r2 = backend.process_packet(sim, "PC1", MACAddress("00:00:00:00:00:05"), 10, b"cross-switch")
    print(f"PC1->PC5 delivered={r2.delivered} trunk_crossings={r2.trunk_crossings}")

    # Cross-VLAN PC1 (VLAN 10) -> PC3 (VLAN 20) must be dropped
    r3 = backend.process_packet(sim, "PC1", MACAddress("00:00:00:00:00:03"), 20, b"leak-test")
    print(f"PC1->PC3(cross-vlan) delivered={r3.delivered} dropped={r3.dropped} reason={r3.drop_reason}")
    assert r3.dropped is True, "cross-VLAN traffic must be dropped"

    # Inspect MAC learning on SW1
    mac_table = backend.get_mac_table(sim, "SW1")
    print(f"SW1 MAC table: {mac_table}")

    # Export PCAP evidence
    report = backend.export_pcap("evidence/pcap/frontend_integration_example.pcap")
    print(f"PCAP exported: {report['packet_count']} packets -> {report['file_path']}")

    backend.stop_simulation(sim)
    print("[OK] integration complete")


if __name__ == "__main__":
    main()
```

Expected output:

```
[OK] topology valid
PC1->PC2 delivered=True dropped=False reason=None
PC1->PC5 delivered=True trunk_crossings=1
PC1->PC3(cross-vlan) delivered=False dropped=True reason=Destination not reached ...
SW1 MAC table: {...}
PCAP exported: N packets -> evidence/pcap/frontend_integration_example.pcap
[OK] integration complete
```

---

## Key behaviors the frontend must handle

| Behavior | Backend contract |
|----------|------------------|
| Same-VLAN unicast | Delivered; MAC learned on source and destination switches |
| Cross-VLAN traffic | Always dropped (`dropped=True`, `drop_reason` set) |
| Broadcast/multicast | Flooded within VLAN to all members except ingress port |
| Tagged frame on access port | Rejected at ingress |
| Untagged frame on trunk port | Rejected at ingress |
| VID 0 or 4095 on trunk | Rejected (reserved VLANs) |
| PCAP export | Writes libpcap `.pcap`; readable by Scapy `rdpcap` / Wireshark |
| Simulation not RUNNING | `process_packet` raises `SimulationError` |

---

## Error handling

All backend failures raise a subclass of `vlanweaver.exceptions.VLANWeaverError`:
- `ValidationError` — invalid VID, MAC, port, etc.
- `TopologyError` — topology operation failure
- `PortError` — port classification / configuration failure
- `FrameError` — frame build/parse failure
- `SwitchingError` — MAC learning / forwarding failure
- `SimulationError` — simulation state / processing failure
- `PCAPError` — PCAP export / read-back / verification failure

Catch `VLANWeaverBackend`-relevant exceptions at the UI boundary and surface user-friendly messages.

---

## Threading / concurrency

The backend is not thread-safe. The frontend should call backend methods from a single worker thread (or the main thread with offloaded work) and marshal results to the UI thread via PyQt signals/slots.

---

## PCAP evidence for the frontend

PCAP files produced by `export_pcap` are Wireshark-compatible (libpcap, link type Ethernet). They can be opened in Wireshark or read in Python:

```python
from scapy.utils import rdpcap
packets = rdpcap("evidence/pcap/frontend_integration_example.pcap")
```

If Wireshark/tshark is unavailable (as in this backend environment), verify with Scapy `rdpcap` read-back plus the backend's `verify_pcap(path)` (independent struct-based parser).

---

## Files changed for integration

None required on the frontend side. Backend contract is stable at v1.0.0.

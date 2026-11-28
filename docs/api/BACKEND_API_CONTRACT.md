# VLANWeaver Backend API Contract

**Project:** VLANWeaver — IEEE 802.1Q VLAN Tagging & Inter-VLAN Trunking Backend  
**Version:** 1.0.0  
**Interface:** `vlanweaver.facade.VLANWeaverBackend`  
**Audience:** Frontend (PyQt6) integration team

---

## Stability contract

`VLANWeaverBackend` is the stable public facade. All other modules (`vlanweaver.vlan`, `vlanweaver.ethernet`, `vlanweaver.pcap`, `vlanweaver.switching`, `vlanweaver.ports`, `vlanweaver.topology`, `vlanweaver.packet`, `vlanweaver.simulation`, `vlanweaver.history`) are implementation details and may change; rely only on the facade and the exported data models/exceptions.

**No breaking changes will be made to the facade without a major version bump.**

---

## Package exports (`vlanweaver/__init__.py`, `__version__ = "1.0.0"`)

### Data models

| Export | Description |
|--------|-------------|
| `MACAddress` | Validated MAC address (colon-hex string) |
| `VLANTag` | VLAN tag fields (PCP, DEI, VID) |
| `EthernetFrame` | Ethernet frame: dst_mac, src_mac, ethertype, payload |
| `VLAN` | VLAN definition (id, name) |
| `Port` | Port definition (id, type, vlan, allowed_vlans) |
| `Device` | End device (name, mac, port, vlan) |
| `Link` | Switch-to-switch link |
| `Topology` | Topology aggregate (devices, switches, links, vlans) |
| `PacketResult` | Result of processing one packet |
| `ForwardingDecision` | Per-hop forwarding decision |
| `BROADCAST_MAC` | `"FF:FF:FF:FF:FF:FF"` |

### Exceptions

| Export | Base | When raised |
|--------|------|-------------|
| `VLANWeaverError` | `Exception` | Base |
| `ValidationError` | `VLANWeaverError` | Invalid input value |
| `TopologyError` | `VLANWeaverError` | Topology operation failure |
| `VLANError` | `VLANWeaverError` | VLAN tag / VID invalid |
| `PortError` | `VLANWeaverError` | Port classification / configuration |
| `FrameError` | `VLANWeaverError` | Ethernet frame build/parse failure |
| `SwitchingError` | `VLANWeaverError` | MAC learning / forwarding failure |
| `SimulationError` | `VLANWeaverError` | Simulation state / processing failure |
| `PCAPError` | `VLANWeaverError` | PCAP export / read-back / verification failure |

---

## VLANWeaverBackend — public methods

### Lifecycle

| Method | Signature | Purpose |
|--------|-----------|---------|
| `create_network` | `(name: str) -> str` | Create a new network; returns network id |
| `load_network` | `(path: str) -> str` | Load network from JSON file; returns network id |
| `load_topology` | `(topology: Topology) -> str` | Load network from a `Topology` object; returns network id |
| `initialize_simulation` | `(network_id: str) -> str` | Move network to READY; returns simulation id |
| `start_simulation` | `(simulation_id: str) -> None` | Move simulation to RUNNING |
| `stop_simulation` | `(simulation_id: str) -> None` | Move simulation to STOPPED |
| `reset_simulation` | `(simulation_id: str) -> None` | Reset to CREATED; clears transient state |
| `get_simulation_state` | `(simulation_id: str) -> str` | Current state (CREATED/CONFIGURED/READY/RUNNING/STOPPED/COMPLETED/ERROR) |

### Topology (configuration) — call before `initialize_simulation`

| Method | Signature | Purpose |
|--------|-----------|---------|
| `add_vlan` | `(network_id, vlan_id, name) -> None` | Register a VLAN |
| `add_device` | `(network_id, name, mac, port, vlan_id) -> None` | Register an end device |
| `add_switch` | `(network_id, name) -> None` | Register a switch |
| `add_port_to_device` | `(network_id, device_name, port_id, port_type, vlan_id, allowed_vlans) -> None` | Add a port to a device |
| `add_port_to_switch` | `(network_id, switch_name, port_id, port_type, vlan_id, allowed_vlans) -> None` | Add a port to a switch |
| `add_link` | `(network_id, src_switch, src_port, dst_switch, dst_port) -> None` | Create a trunk link between switches |
| `validate_network` | `(network_id: str) -> List[str]` | Validate configuration; returns list of issues (empty = valid) |

### Packet processing

| Method | Signature | Purpose |
|--------|-----------|---------|
| `process_packet` | `(simulation_id, source_device, dest_mac, vlan_id, payload) -> PacketResult` | Process one packet through the switching pipeline |

### PCAP

| Method | Signature | Purpose |
|--------|-----------|---------|
| `export_pcap` | `(path, include_tagged=True, include_untagged=True) -> dict` | Export captured frames to a libpcap `.pcap` file |
| `verify_pcap` | `(path: str) -> dict` | Independently verify PCAP file structure |
| `read_pcap` | `(path: str) -> list` | Read back a PCAP file via Scapy (list of packets) |
| `clear_captures` | `(simulation_id: str) -> None` | Clear captured frames |

### Inspection

| Method | Signature | Purpose |
|--------|-----------|---------|
| `get_mac_table` | `(simulation_id, switch_id) -> dict` | MAC learning table for a switch |
| `get_events` | `(simulation_id) -> list` | History events for a simulation |
| `get_packet_history` | `(simulation_id) -> list` | Packet history for a simulation |
| `inspect_frame` | `(frame: EthernetFrame) -> dict` | Human-readable frame inspection |

---

## Result semantics

`PacketResult.delivered == True` means the packet reached its destination device. `PacketResult.dropped == True` means it was dropped (with `drop_reason` set). For broadcast/multicast, `delivered` is True when at least one eligible member received it; `egress_ports` lists every port the frame was forwarded to.

Cross-VLAN traffic is always dropped (Layer 2 only — no routing). Tagged frames on access ports and untagged frames on trunk ports are rejected at ingress. VID 0 and 4095 are rejected on trunk ports.

---

## Frontend integration example (executable)

```python
from vlanweaver import VLANWeaverBackend, MACAddress, BROADCAST_MAC
from vlanweaver.models import EthernetFrame
from vlanweaver.ethernet import ETHERTYPE_VLAN_TAGGED
import struct

backend = VLANWeaverBackend()

# 1. Configure topology
net = backend.create_network("campus")
for vid, name in [(10, "Sales"), (20, "Engineering")]:
    backend.add_vlan(net, vid, name)
backend.add_switch(net, "SW1")
backend.add_switch(net, "SW2")
backend.add_device(net, "PC1", "00:00:00:00:00:01", "Port1", 10)
backend.add_device(net, "PC2", "00:00:00:00:00:02", "Port1", 10)
backend.add_port_to_switch(net, "SW1", "Trunk1", "trunk", None, [10, 20])
backend.add_port_to_switch(net, "SW2", "Trunk2", "trunk", None, [10, 20])
backend.add_link(net, "SW1", "Trunk1", "SW2", "Trunk2")

issues = backend.validate_network(net)
assert not issues, issues

# 2. Initialize and run
sim = backend.initialize_simulation(net)
backend.start_simulation(sim)

# 3. Process a packet
result = backend.process_packet(sim, "PC1", MACAddress("00:00:00:00:00:02"), 10, b"hello")
assert result.delivered is True

# 4. Export PCAP evidence
report = backend.export_pcap("evidence/pcap/integration_example.pcap")
assert report["packet_count"] >= 1

print("Integration OK:", result.delivered, report["packet_count"], "packets exported")
```

Run it:

```bash
python -c "from vlanweaver.cli import main; main(['demo'])"
```

or the example above (save to a `.py` file and execute).

---

## Scope boundaries (honored)

- **No Layer 3 routing** — VLAN-to-VLAN traffic is dropped, not routed (`docs/decisions/ROUTING_SCOPE_DECISION.md`)
- **No hardware FCS** — frames are software-simulated; the 4-byte FCS is omitted (documented in `vlanweaver/ethernet.py`)
- **No native VLAN on trunks** — untagged trunk ingress is rejected; native VLAN not implemented (`vlanweaver/ports.py`)
- **No GUI, databases, cloud, or physical transmission**

---

## Verification evidence

- `pytest tests/`: **158 passed, 0 failed**
- CLI campus demo: **4/4 scenarios pass**
- PCAP export verified via Scapy `rdpcap` read-back and independent `verify_pcap_structure()`

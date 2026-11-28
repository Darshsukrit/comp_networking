# VLANWeaver — Frontend Integration Forensic Audit

**Phase:** 0 — Repository and Backend Forensic Audit  
**Date:** 2026-11-29  
**Backend Version:** `1.0.0` (`vlanweaver/__init__.py`)  
**Python Environment:** Python 3.14.5 | pytest 9.2.0 | Scapy 2.8.0  

---

## 1. Executive Summary

A forensic audit of the `vlanweaver` package and existing test suite was completed before any frontend architecture or implementation.

- **Existing test baseline:** `python -m pytest -q` passed **161 tests** (0 failed, 3 warnings) in 3.88s.
- **Critical finding:** The documentation in `docs/api/BACKEND_API_CONTRACT.md` and `docs/integration/FRONTEND_INTEGRATION_GUIDE.md` does **not** match the actual method signatures in `vlanweaver/facade.py`. All frontend code must integrate against the **actual `vlanweaver/facade.py` (`VLANWeaverBackend`)** implementation, not the outdated contract examples.
- **Scope:** VLANWeaver is strictly a **Layer 2 IEEE 802.1Q VLAN switching and trunking simulator**. Layer 3 inter-VLAN routing, native VLANs, hardware FCS, and physical packet transmission are out of scope.

---

## 2. Actual Public Backend API (`vlanweaver.facade.VLANWeaverBackend`)

### 2.1 Network Configuration Methods

| Method | Actual Signature | Return / Behavior |
|---|---|---|
| `create_network` | `() -> NetworkConfig` | Creates and returns an empty `NetworkConfig` dataclass (takes no arguments). |
| `add_vlan` | `(config: NetworkConfig, vid: int, name: str) -> None` | Appends `VLANConfig(vid, name)` to `config.vlans`. |
| `add_device` | `(config: NetworkConfig, device_id: str, device_type: str, mac_address: str) -> None` | Appends `DeviceConfig` (`device_type` must be `"switch"` or `"end_device"`). No separate `add_switch` method exists. |
| `add_port` | `(config: NetworkConfig, device_id: str, port_id: str, port_type: str = "access", access_vlan: Optional[int] = None, allowed_vlans: Optional[list] = None) -> None` | Appends `PortConfig` to matching device; raises `VLANWeaverError` if device not found. |
| `add_link` | `(config: NetworkConfig, link_id: str, endpoint_a_device: str, endpoint_a_port: str, endpoint_b_device: str, endpoint_b_port: str, link_type: str = "access") -> None` | Appends `LinkConfig` to `config.links`. |
| `validate_network` | `(config: NetworkConfig) -> None` | Runs `ConfigValidator(config).validate()`. Raises `ValidationError` with bulleted details on failure; returns `None` on success. |
| `save_network` | `(config: NetworkConfig, path: str) -> None` | Serializes `NetworkConfig` to JSON file via `ConfigPersistence.save_to_file`. |
| `load_network` | `(path: str) -> NetworkConfig` | Loads `NetworkConfig` from JSON file. |
| `config_to_topology` | `(config: NetworkConfig) -> Topology` | Converts `NetworkConfig` to `Topology` aggregate. |

### 2.2 Simulation Lifecycle Methods

| Method | Actual Signature | Return / Behavior |
|---|---|---|
| `initialize_simulation` | `(simulation_id: str = "default") -> str` | Resets orchestrator to `CREATED` state, clears results/history/PCAP captures, returns `simulation_id`. |
| `load_topology` | `(topology: Topology) -> None` | Loads `Topology` into orchestrator, clears MAC tables, transitions to `CONFIGURED`. |
| `validate_topology` | `() -> None` | Validates connectivity and link state; raises `TopologyError` or `SimulationError` on failure; transitions to `READY`. |
| `start_simulation` | `() -> None` | Transitions from `READY` or `STOPPED` to `RUNNING`. |
| `stop_simulation` | `() -> None` | Transitions from `RUNNING` to `STOPPED`. |
| `reset_simulation` | `() -> None` | Clears MAC tables, history, PCAP captures, and results; transitions to `CREATED` (preserves `config_loaded` flag). |
| `get_simulation_state` | `() -> dict` | Returns `state`, `simulation_id`, `config_loaded`, `topology_validated`, `packets_processed`, `packets_delivered`, `packets_dropped`. |

**State Machine:** `CREATED -> CONFIGURED -> READY -> RUNNING -> STOPPED / COMPLETED / ERROR`.  
Note: `load_network(topology)` only accepts states `("CREATED", "CONFIGURED", "STOPPED", "COMPLETED", "ERROR")`. Calling `initialize_simulation()` before `load_topology()` is the cleanest way to reload an edited topology.

### 2.3 Packet Generation & Processing

| Method | Actual Signature | Return / Behavior |
|---|---|---|
| `generate_packet` | `(src_mac: str = "00:00:00:00:00:01", dst_mac: str = "00:00:00:00:00:02", ethertype: int = 0x0800, payload: bytes = b"", packet_id: Optional[str] = None) -> EthernetFrame` | Validates MACs (`FrameError` on invalid) and returns `EthernetFrame`. |
| `process_packet` | `(frame: EthernetFrame, source_device: str, source_port: str, dst_mac: Optional[str] = None, packet_id: Optional[str] = None) -> PacketResult` | Requires `RUNNING` state (`SimulationError` otherwise). Runs full synchronous pipeline and returns `PacketResult`. |
| `get_last_result` | `() -> Optional[PacketResult]` | Returns most recent `PacketResult` or `None`. |

### 2.4 Inspection & Observability

| Method | Actual Signature | Return / Behavior |
|---|---|---|
| `inspect_topology` | `() -> dict` | Returns `{"devices": {...}, "links": {...}, "vlans": {...}}`. |
| `inspect_vlans` | `() -> dict` | Returns `{vid: {"name": str, "member_ports": list[str]}}`. |
| `inspect_switches` | `() -> dict` | Returns `{switch_id: Device}` (note: values are `Device` dataclass instances). |
| `inspect_ports` | `(device_id: str) -> dict` | Returns `{port_id: {"type": str, "access_vlan": Optional[int], "allowed_vlans": list[int]}}`. |
| `get_mac_table` | `(switch_id: str) -> dict` | Returns `{"MAC@VID": {"port": str, "switch": str, "learned_at": int}}`. |
| `get_packet_history` | `() -> list[PacketHistoryEntry]` | Returns recorded packet summaries. |
| `get_event_history` | `() -> list[Event]` | Returns ordered `Event` objects (`event_id`, `sequence`, `timestamp`, `device_id`, `port_id`, `vlan_id`, `event_type`, `details`). |
| `get_events_by_type` | `(event_type: str) -> list[Event]` | Filters events by `event_type`. |
| `get_drop_reason` | `(packet_id: str) -> Optional[str]` | Returns drop reason string or `None`. |
| `get_forwarding_trace` | `(packet_id: str) -> list[dict]` | Returns forwarding decision dicts for `packet_id`. |

### 2.5 PCAP Export & Verification

| Method | Actual Signature | Return / Behavior |
|---|---|---|
| `export_pcap` | `(path: str, include_tagged: bool = True, include_untagged: bool = True) -> dict` | Writes libpcap `.pcap` file (drops are excluded; empty capture writes valid 24-byte header). Returns stats dict. |
| `verify_pcap` | `(path: str) -> dict` | Independent struct-based verification of PCAP header and packet records. |
| `read_pcap` | `(path: str) -> list` | Scapy `rdpcap` read-back returning list of Scapy packets. |

---

## 3. Supported Entities, Protocols, and Constraints

- **Device types:** `"switch"` and `"end_device"` only.
- **Port types:** `"access"` (single `access_vlan: int`, rejects tagged ingress, strips tag on egress) and `"trunk"` (`allowed_vlans: list[int]`, requires 802.1Q tagged ingress, rejects VID 0 and VID 4095, tags on egress).
- **802.1Q Tag:** TPID `0x8100`, 16-bit TCI (`PCP` 3 bits 0–7, `DEI` 1 bit 0–1, `VID` 12 bits 0–4094; VID 0 priority-tagged; VID 4095 reserved).
- **MAC format:** Uppercase colon-separated hex `AA:BB:CC:DD:EE:FF` (note `MACAddress.is_valid` requires 6 two-char hex groups).
- **Loop prevention:** `MAX_HOPS = 16`, never forwards back out ingress port.
- **No Layer 3 routing:** Cross-VLAN unicast/broadcast is dropped (`delivered=False`, `dropped=True`).

---

## 4. Missing Capabilities & Backend Limitations (No Backend Edits)

1. **No facade-level CRUD removal/edit methods:** `VLANWeaverBackend` has `add_vlan`, `add_device`, `add_port`, `add_link`, but no `remove_*` or `update_*` methods.
   - *Frontend strategy:* Manage the editable `NetworkConfig` dataclass (which holds plain Python lists `vlans`, `devices`, `links`, `ports`), and when configuration changes, re-validate via `validate_network(config)` and reload into the orchestrator via `initialize_simulation()` → `config_to_topology(config)` → `load_topology(topology)` → `validate_topology()`.
2. **No `inspect_frame` or `clear_captures` on `VLANWeaverBackend`:** Documented in `BACKEND_API_CONTRACT.md` but absent in `facade.py`.
   - *Frontend strategy:* Use `vlanweaver.ethernet.inspect_frame` / `vlanweaver.vlan.get_vlan_from_frame` (or `EthernetFrame.serialize()` + `VLANTag` inspection) for packet hex/field inspection without modifying the backend. Use `reset_simulation()` to clear captures.
3. **Synchronous packet processing:** `process_packet()` runs to completion synchronously and returns the full `PacketResult` with `processing_trace`. It does not support pausing or stepping mid-execution.
   - *Frontend strategy:* Execute `process_packet()` in a background worker (`QThread`), then provide **Trace Playback** (Play / Pause / Step Forward / Step Back / Reset) over the actual backend-returned `processing_trace` and `Event` sequence.
4. **No native VLAN, no port speed/duplex/link-up metrics, no MAC aging/static entries:** UI must not fabricate these fields.
5. **Thread safety:** Backend is not thread-safe. All backend calls will be serialized through a single controller / worker queue, with Qt signals marshaling results safely to the GUI thread.

---

## 5. Dependency & Platform Audit

- **Python:** 3.14.5 on Windows.
- **Backend dependencies:** `scapy 2.8.0` (installed), `pytest 9.2.0` (installed).
- **Frontend dependency:** `PyQt6` (installing via `pip install PyQt6` — required by locked decision).
- **Wireshark/tshark:** Not assumed present; PCAP export uses `export_pcap()`, `verify_pcap()`, and `read_pcap()`, plus OS-default file opening (`QDesktopServices.openUrl`) when requested by the user.

---

## 6. Explicit Scope Boundaries

- **In scope:** Layer 2 topology building, VLAN management (1–4094), Access/Trunk port configuration, MAC table inspection, Guided/Trace-playback and Manual packet simulation, 802.1Q packet hex/field inspection, PCAP export & structural verification, JSON network save/load, built-in Campus Demo preset.
- **Out of scope:** Layer 3 IP routing, gateway interfaces, native VLANs, PCAP re-import, databases, cloud/network I/O, fabricated metrics.

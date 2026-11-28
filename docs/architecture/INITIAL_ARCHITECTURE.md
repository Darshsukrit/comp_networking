# INITIAL ARCHITECTURE — VLANWEAVER BACKEND

**Project:** VLANWeaver — IEEE 802.1Q VLAN Tagging & Inter-VLAN Trunking Packet Router  
**Date:** 2026-11-28  
**Status:** INITIAL — Phase 1 deliverable  
**Scope:** Complete Backend Only (PyQt6 frontend excluded)

---

## 1. DESIGN PRINCIPLES

- **Modular**: Clear module responsibilities with explicit data models.
- **Deterministic**: Simulation execution is reproducible given the same configuration and packet inputs.
- **Explicit state management**: Simulation state transitions are defined; minimal global state.
- **Testable components**: Each subsystem can be unit-tested independently.
- **Clear dependency direction**: Dependencies flow from facade → orchestration → engines → models. No circular dependencies.
- **Consistent error handling**: Custom exceptions with descriptive messages; validation before processing.
- **No duplicated forwarding logic**: All forwarding decisions route through the Switching and Forwarding Engine.
- **No hidden packet-processing side effects**: Every stage of the packet lifecycle is observable through event history.

---

## 2. MODULE STRUCTURE

```
vlanweaver/
├── __init__.py          # Package public API exports
├── exceptions.py        # Custom exceptions (VLANWeaverError, ValidationError, etc.)
├── models.py            # Data models: MACAddress, EthernetFrame, VLANTag, VLAN, Port, Device, Switch, Link, Topology, PacketResult
├── ethernet.py          # Ethernet Frame Engine: construction, parsing, serialization
├── vlan.py              # IEEE 802.1Q VLAN Engine: tag encoding/decoding, TPID/PCP/DEI/VID
├── config.py            # Network Configuration Manager: JSON import/export, validation
├── topology.py          # Virtual Topology Engine: device/switch/port/link management
├── ports.py             # Port Configuration Manager: access/trunk port behavior, VLAN classification
├── switching.py         # MAC Learning Table + Switching and Forwarding Engine
├── packet.py            # Packet Generation Engine + Packet Processing Engine (pipeline)
├── simulation.py        # Simulation Orchestrator: state machine, packet processing coordination
├── history.py           # Event and Packet History Engine: event logging, trace retrieval
├── pcap.py              # PCAP Capture and Export Engine: Wireshark-compatible PCAP generation
├── facade.py            # Backend Application Facade: stable public Python API
└── cli.py               # CLI Interface: command-line demonstration and inspection
```

### Module responsibilities

| Module | Logical Subsystems (from directive) | Responsibility |
|--------|-------------------------------------|----------------|
| `exceptions.py` | Validation and Error Handling Layer | Custom exception types |
| `models.py` | Virtual Network Device Model, VLAN, Link, Topology | All data models and type definitions |
| `ethernet.py` | Ethernet Frame Engine | Frame construction, parsing, serialization, MAC validation |
| `vlan.py` | IEEE 802.1Q VLAN Engine | Tag encoding/decoding, TPID/PCP/DEI/VID handling, validation |
| `config.py` | Network Configuration Manager | JSON config persistence, validation, schema |
| `topology.py` | Virtual Topology Engine | Device/switch/port/link CRUD, topology inspection, connectivity validation |
| `ports.py` | Access Port Engine, Trunk Port Engine, Port Configuration Manager | Port VLAN assignment, tagging/untagging, VLAN classification, filtering |
| `switching.py` | MAC Learning Table, Switching and Forwarding Engine | MAC learning, VLAN-aware FDB, unicast forwarding, flooding, broadcast isolation |
| `packet.py` | Packet Generation Engine, Packet Processing Engine | Packet creation, end-to-end processing pipeline |
| `simulation.py` | Simulation Orchestrator | Simulation state machine, packet processing coordination, start/stop/reset |
| `history.py` | Event and Packet History Engine | Event logging, packet history, filtering, trace inspection |
| `pcap.py` | PCAP Capture and Export Engine | Wireshark-compatible PCAP export, read-back |
| `facade.py` | Backend Application Facade | Stable public Python API for frontend integration |
| `cli.py` | CLI Interface | Command-line demonstration and inspection |

---

## 3. DATA MODELS

### 3.1 MACAddress
- 6-byte MAC address with validation
- Format: `AA:BB:CC:DD:EE:FF`
- Broadcast: `FF:FF:FF:FF:FF:FF`

### 3.2 EthernetFrame
- `dst_mac: MACAddress`
- `src_mac: MACAddress`
- `ethertype: int` (0x0800 IPv4, 0x8100 VLAN-tagged, etc.)
- `payload: bytes`
- Methods: `serialize()`, `parse(data: bytes)`, `bytes` property

### 3.3 VLANTag
- `tpid: int` (0x8100)
- `pcp: int` (0-7)
- `dei: int` (0 or 1)
- `vid: int` (0-4094; 0 = priority-tagged, 4095 = reserved)
- `tci: int` computed as `(pcp << 13) | (dei << 12) | vid`
- Methods: `encode() -> bytes`, `decode(data: bytes) -> VLANTag`

### 3.4 VLAN
- `vid: int`
- `name: str`
- `member_ports: set[port_id]`

### 3.5 Port
- `port_id: str`
- `device_id: str` (parent switch)
- `port_type: str` ("access" or "trunk")
- `access_vlan: Optional[int]` (for access ports)
- `allowed_vlans: set[int]` (for trunk ports)
- `native_vlan: Optional[int]` (not implemented by default — documented as out of scope)

### 3.6 Device / Switch / EndDevice
- `device_id: str`
- `device_type: str` ("switch" or "end_device")
- `mac_address: MACAddress`
- `ports: dict[port_id, Port]`
- `vlans: dict[vid, VLAN]` (switches only)

### 3.7 Link
- `link_id: str`
- `endpoint_a: (device_id, port_id)`
- `endpoint_b: (device_id, port_id)`
- `link_type: str` ("access" or "trunk")

### 3.8 Topology
- `devices: dict[device_id, Device]`
- `links: dict[link_id, Link]`
- `vlans: dict[vid, VLAN]`

### 3.9 PacketResult
- `packet_id: str`
- `source_device: str`
- `destination_device: Optional[str]`
- `src_mac: MACAddress`
- `dst_mac: MACAddress`
- `ingress_switch: str`
- `ingress_port: str`
- `assigned_vlan: Optional[int]`
- `frame: EthernetFrame`
- `forwarding_decisions: list[dict]`
- `egress_ports: list[str]`
- `trunk_crossings: int`
- `tagging_operations: list[dict]`
- `dropped: bool`
- `delivered: bool`
- `drop_reason: Optional[str]`
- `processing_trace: list[dict]`

---

## 4. DATA FLOW — END-TO-END PACKET LIFECYCLE

```
SOURCE DEVICE
    ↓ (packet.py: generate_packet)
SOURCE ACCESS PORT
    ↓ (ports.py: validate_ingress)
INGRESS VALIDATION
    ↓ (ports.py: classify_ingress)
VLAN CLASSIFICATION
    ↓ (switching.py: learn_mac)
SOURCE MAC LEARNING
    ↓ (switching.py: lookup_destination)
DESTINATION LOOKUP
    ↓ (switching.py: make_forwarding_decision)
FORWARDING DECISION
    ↓ (ports.py: apply_egress_tagging)
EGRESS TAGGING OR UNTAGGING
    ↓ (topology.py: traverse_link)
LINK TRANSMISSION
    ↓ (ports.py: validate_ingress on remote switch)
REMOTE SWITCH INGRESS
    ↓ (ports.py: classify_ingress on remote switch)
REMOTE VLAN CLASSIFICATION
    ↓ (switching.py: learn_mac on remote switch)
REMOTE MAC LEARNING
    ↓ (switching.py: lookup_destination on remote switch)
REMOTE FORWARDING
    ↓ (ports.py: apply_egress_tagging on remote switch)
DESTINATION ACCESS PORT
    ↓ (packet.py: mark_delivered)
DESTINATION DELIVERY
```

Each stage logs an event via `history.py`. Every forwarding decision is traceable.

---

## 5. SIMULATION STATE MACHINE

| State | Description | Valid Transitions |
|-------|-------------|-------------------|
| CREATED | Simulation object instantiated | → CONFIGURED |
| CONFIGURED | Network configuration loaded | → READY, → ERROR |
| READY | Topology validated, ready to run | → RUNNING, → ERROR |
| RUNNING | Packets being processed | → STOPPED, → COMPLETED, → ERROR |
| STOPPED | Simulation halted by user | → READY, → ERROR |
| COMPLETED | All packets processed | → CREATED (reset) |
| ERROR | Invalid state encountered | → CREATED (reset) |

Reset clears transient simulation state (MAC tables, packet history, event history) but preserves persistent network configuration.

---

## 6. DEPENDENCY DIAGRAM

```
cli.py ─────────────┐
                    ↓
facade.py ────────→ simulation.py ────→ packet.py ────→ switching.py
   ↑                  ↑                   ↑             ↑
   │                  │                   │             │
   │                  │                   │             │
   └──── history.py ←─┘                   │             │
                      ↓                   │             │
                  pcap.py ◄───────────────┘             │
                      ↓                                 │
                  config.py ◄───────────────────────────┘
                      ↓
                  topology.py ◄─────────────────────────┐
                      ↓                               │
                  ports.py ◄──────────────────────────┘
                      ↓
                  vlan.py ◄────────────────────────────┐
                      ↓                               │
                  ethernet.py ◄───────────────────────┘
                      ↓
                  models.py ◄──────────────────────────┘
                      ↓
                  exceptions.py ◄───────────────────────┘
```

Dependencies flow downward. `models.py` and `exceptions.py` are at the bottom (no dependencies on other vlanweaver modules). `facade.py` and `cli.py` are at the top (depend on everything below).

---

## 7. ERROR HANDLING

Custom exception hierarchy:
- `VLANWeaverError` — base exception
- `ValidationError` — configuration or input validation failure
- `TopologyError` — topology-related errors (missing device, invalid link, etc.)
- `VLANError` — VLAN-related errors (invalid VID, missing VLAN, etc.)
- `PortError` — port-related errors (invalid port, wrong port type, etc.)
- `FrameError` — Ethernet frame errors (malformed frame, bad MAC, etc.)
- `SwitchingError` — forwarding errors (unknown destination, no path, etc.)
- `SimulationError` — simulation state errors (invalid transition, etc.)
- `PCAPError` — PCAP export/read errors

All validation occurs before state mutation. No partial state changes on validation failure.

---

## 8. SCOPE BOUNDARIES

### In scope (backend only)
- All 25 mandatory Layer 2 capabilities from the faculty specification
- JSON configuration import/export
- Wireshark-compatible PCAP export
- Python API and CLI interfaces
- Automated test suite (pytest)

### Out of scope (frontend workstream — Anti)
- PyQt6 GUI
- HTTP API / web server
- Real network transmission
- Physical network interface modification

### Deferred (routing scope decision)
- Layer 3 inter-VLAN routing — see `docs/decisions/ROUTING_SCOPE_DECISION.md`

---

## 9. TEST STRUCTURE

```
tests/
├── test_ethernet.py        # Ethernet frame construction, parsing, serialization
├── test_vlan.py            # 802.1Q tag encoding/decoding, boundary values
├── test_config.py          # Configuration validation, JSON import/export
├── test_topology.py        # Topology engine, device/switch/port/link management
├── test_ports.py           # Access port, trunk port behavior
├── test_switching.py       # MAC learning, forwarding decisions, flooding
├── test_packet.py          # Packet processing pipeline
├── test_simulation.py      # Simulation orchestrator, state machine
├── test_history.py         # Event and packet history
├── test_pcap.py            # PCAP export and read-back
├── test_facade.py          # Backend API facade
├── test_cli.py             # CLI interface
└── test_e2e_campus.py      # End-to-end campus scenario
```

---

## 10. EVIDENCE LOCATIONS

| Evidence Type | Path |
|---------------|------|
| PHASE 0 Audit | `docs/audits/PHASE_0_REPOSITORY_AUDIT.md` |
| Architecture | `docs/architecture/INITIAL_ARCHITECTURE.md` |
| Routing Decision | `docs/decisions/ROUTING_SCOPE_DECISION.md` |
| API Contract | `docs/api/BACKEND_API_CONTRACT.md` |
| Data Models | `docs/api/DATA_MODELS.md` |
| Frontend Integration Guide | `docs/integration/FRONTEND_INTEGRATION_GUIDE.md` |
| Claude Review | `docs/reviews/CLAUDE_REVIEW_01.md` |
| Codex Handover | `docs/reviews/CODEX_REVIEW_HANDOVER.md` |
| Final Report | `docs/FINAL_BACKEND_VERIFICATION_REPORT.md` |
| Test results | `evidence/unit-tests/`, `evidence/integration-tests/`, `evidence/end-to-end/` |
| PCAP artifacts | `evidence/pcap/` |
| Packet bytes | `evidence/packet-bytes/` |

---

**Next:** Create `docs/decisions/ROUTING_SCOPE_DECISION.md`, then proceed to Phase 2 implementation.
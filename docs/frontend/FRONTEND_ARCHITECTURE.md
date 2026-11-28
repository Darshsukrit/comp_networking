# VLANWeaver — Frontend Architecture

**Phase:** 1 — Frontend Architecture  
**Framework:** PyQt6  
**Backend Entry Point:** `from vlanweaver import VLANWeaverBackend` (`vlanweaver.facade.VLANWeaverBackend`)  

---

## 1. Architectural Principles

1. **Backend as Single Source of Truth:** All VLAN tagging, MAC learning, port ingress/egress validation, switching/flooding, and PCAP serialization execute exclusively in `VLANWeaverBackend`. The frontend never duplicates networking logic.
2. **Visual Layout Decoupled from Logical Topology:** Node `(x, y)` coordinates live in `UIState.node_positions` (and optional `.layout.json` sidecar/UI state) so dragging a node on the canvas never alters logical network configuration.
3. **Serialized Thread-Safe Backend Access:** Because `VLANWeaverBackend` is not thread-safe, all backend calls are coordinated by `ApplicationController`, with blocking/heavy operations (`process_packet`, `export_pcap`, `verify_pcap`, `read_pcap`) executed on a dedicated `QThread` worker (`BackendWorker`) and marshaled back to the GUI thread via Qt signals/slots.
4. **Honest Execution Model:** `process_packet()` is synchronous. Guided Simulation runs the real packet through the backend and provides **Trace Playback** (Play, Pause, Step Forward, Step Back, Reset) over the actual backend-recorded `processing_trace` and `Event` list.

---

## 2. Package Structure

```text
frontend/
├── __init__.py
├── __main__.py                 # python -m frontend entry point
├── app.py                      # QApplication bootstrap, font & theme setup
├── main_window.py              # Main workbench shell (Sidebar, Header, StackedViews, StatusBar)
├── core/
│   ├── __init__.py
│   ├── backend_adapter.py      # Facade wrapper, NetworkConfig CRUD, Campus Demo builder
│   ├── ui_state.py             # Observable UI state (selected items, positions, playback)
│   └── application_controller.py # QThread worker + signal coordination + error handling
├── styles/
│   ├── __init__.py
│   ├── palette.py              # Deep graphite/charcoal/electric cyan & VLAN color tokens
│   ├── typography.py           # Inter / sans-serif & monospace font helpers
│   └── theme.py                # Centralized QSS stylesheet
├── components/
│   ├── __init__.py
│   ├── icons.py                # Custom QPainter vector icon factory (no emojis)
│   ├── sidebar.py              # Left navigation rail
│   ├── header.py               # Top workspace header & simulation controls
│   ├── status_bar.py           # Real backend state & counts status bar
│   ├── device_node.py          # Custom QGraphicsItem for Switch & End Device
│   ├── connection_item.py      # Custom QGraphicsPathItem (access/trunk + packet pulse)
│   ├── device_palette.py       # Floating canvas tool palette
│   ├── simulation_panel.py     # Right-side simulation & trace playback panel
│   └── inspector_panel.py      # Contextual property inspector
├── views/
│   ├── __init__.py
│   ├── overview_view.py        # Workbench overview & quick start
│   ├── topology_view.py        # Interactive QGraphicsView canvas + palette + panels
│   ├── vlan_view.py            # VLAN management & 802.1Q reference
│   ├── switch_view.py          # Switch & port configuration
│   ├── simulator_view.py       # Guided & manual packet simulation
│   ├── mac_table_view.py       # Per-switch VLAN-aware MAC forwarding table
│   ├── packet_inspector_view.py # 802.1Q frame decoder & hex/ASCII dump
│   └── pcap_view.py            # PCAP export, structural verify, Scapy read-back
└── dialogs/
    ├── __init__.py
    ├── device_dialog.py        # Add/edit switch or end device
    ├── vlan_dialog.py          # Add/edit VLAN (VID 1-4094)
    ├── port_dialog.py          # Add/edit access or trunk port
    ├── link_dialog.py          # Connect two ports
    └── confirmation_dialog.py  # Destructive action confirmation
```

---

## 3. Data & State Flow

```text
User Action (View / Canvas / Dialog)
   │
   ▼
ApplicationController
   ├── Synchronous config/inspection OR
   └── BackendWorker (QThread) for process_packet / export_pcap / verify_pcap
          │
          ▼
   BackendAdapter ──► VLANWeaverBackend (vlanweaver/facade.py)
          │
          ▼ (Qt Signals on Main Thread)
   UIState updated ──► Views & Canvas refresh from actual backend state
```

### Configuration Sync Strategy
Because `VLANWeaverBackend` exposes `add_*` methods on `NetworkConfig` without `remove_*` or `update_*` facade methods, `BackendAdapter` maintains the active `NetworkConfig` object, applies validated edits/removals cleanly, and syncs to the orchestrator via:
`initialize_simulation()` → `config_to_topology(config)` → `load_topology(topology)` → `validate_topology()`.
Validation errors (`ValidationError`, `TopologyError`, `VLANError`, `PortError`, `SimulationError`, `PCAPError`) are caught at the controller boundary and surfaced via clear inline/banner/dialog error messages without crashing or silently swallowing exceptions.

---

## 4. Testing Strategy

- **Existing Backend Tests:** `tests/test_*.py` remain untouched and must continue passing (161 tests).
- **Frontend Unit & Integration Tests (`tests/frontend/`):**
  - Headless Qt testing (`QT_QPA_PLATFORM=offscreen` or `QApplication` fixture)
  - `BackendAdapter` CRUD, validation, demo loading, simulation lifecycle, packet processing, PCAP export
  - `MainWindow` startup, navigation across all 8 views
  - Topology canvas node/link rendering, selection, and layout updates
  - VLAN/Port/Simulator/MAC Table/Packet Inspector/PCAP view integration with real `VLANWeaverBackend`
  - Error handling (invalid MAC, invalid VID, cross-VLAN drop, simulation not running)

# VLANWeaver — Frontend Implementation Report

**Project:** VLANWeaver — IEEE 802.1Q VLAN Tagging & Inter-VLAN Trunking Simulator  
**Frontend Framework:** PyQt6 (`6.12.1`)  
**Backend Entry Point:** `vlanweaver.facade.VLANWeaverBackend` (`v1.0.0`)

---

## 1. Implemented Features

- **Main Desktop Shell (`frontend/main_window.py`):** Navigation sidebar (8 views), workspace header with live simulation state pill (`CREATED`/`CONFIGURED`/`READY`/`RUNNING`/`STOPPED`) and JSON/Validate/Start/Stop/Reset controls, dismissible inline error banner, and real-data status bar.
- **Interactive Topology Canvas (`frontend/views/topology_view.py`):** Near-black dot-grid `QGraphicsView` with smooth zoom/pan/fit, custom `DeviceNodeItem` cards (switches & end devices with VLAN accents and port attachment handles), Bezier `ConnectionItem` links (access vs `802.1Q TRUNK` with packet pulse), floating `DevicePalette`, and tabbed `SimulationPanel` + `InspectorPanel`.
- **VLAN Management (`frontend/views/vlan_view.py`):** Create, edit, and delete VLANs (VID 1–4094), deterministic VLAN colors, port membership table, and 802.1Q TPID/TCI/VID reference.
- **Switches & Ports (`frontend/views/switch_view.py`):** Master-detail device manager with Access/Trunk port configuration and port-to-port link creation.
- **Packet Simulator (`frontend/views/simulator_view.py` & `SimulationPanel`):** Guided canonical L2 scenarios, Manual Packet Builder, async `QThread` execution, and Trace Playback (Play, Pause, Step Forward, Step Back, Reset) synchronized with canvas highlights.
- **MAC Address Table (`frontend/views/mac_table_view.py`):** Per-switch VLAN-aware FDB with switch filter and search.
- **Packet & 802.1Q Inspector (`frontend/views/packet_inspector_view.py`):** Decoded Ethernet + 802.1Q header fields, tagging operations, forwarding decisions, and raw hex/ASCII dump.
- **PCAP Export (`frontend/views/pcap_view.py`):** Async `.pcap` export, independent `verify_pcap` structural verification, Scapy `rdpcap()` summary, and OS default app launch.

---

## 2. Backend & Dependency Changes

- **Backend modifications:** None. All backend files in `vlanweaver/` remain untouched.
- **Dependencies:** Installed `PyQt6` (`6.12.1`) in the Python 3.14 environment as required by the locked GUI framework decision.

---

## 3. Run Instructions

```powershell
python -m frontend
```

---

## 4. Known Limitations & Scope Boundaries

- **Layer 2 only:** No Layer 3 inter-VLAN routing; cross-VLAN traffic is dropped.
- **Synchronous backend packet pipeline:** `process_packet()` runs to completion; Guided Simulation steps through the recorded backend trace rather than pausing mid-execution inside the backend.
- **No Native VLAN, PCAP re-import, or fabricated port/aging metrics:** Strictly bounded to actual backend capabilities.

# VLANWeaver — Frontend Visual Review

**Phase:** 11 — Visual Polish and Quality Review  
**Resolution Inspected:** `1440×900` desktop rendering via PyQt6 (`WA_DontShowOnScreen` on Windows QPA for real system fonts)  
**Screenshot Directory:** `C:\Users\DARSH SUKRIT G\.gemini\antigravity\brain\1caf7bdd-504e-4fda-86d2-c9d82b59098c\scratch\screenshots\`

---

## 1. Screenshots Captured & Inspected

1. `01_topology_selected.png` — Topology Canvas with Campus Demo (2 switches, 8 PCs, 9 links), selected `SW1` with cyan outline, and Inspector tab showing all 5 ports.
2. `02_topology_trace_playback.png` — Trace playback at step 7/17 (`mac_learning` on `SW1:Port1`), green delivery banner, active node highlight, and event table.
3. `03_overview.png` — Workbench Overview with real topology & simulation counts (`2` switches, `8` end devices, `4` VLANs, `9` links, `RUNNING`, `1 (1 ok / 0 drop)`), plus Layer 2 Switching Boundary notice.
4. `04_vlans.png` — IEEE 802.1Q VLAN Management table with color-coded VIDs (10, 20, 30, 40) and member ports.
5. `05_switches_ports.png` — Master-detail Switches & Ports view showing `SW1` ports and peer connections.
6. `06_simulator.png` — Guided Scenarios & Manual Packet Builder alongside full 17-stage backend trace table.
7. `07_mac_table.png` — VLAN-aware MAC Address Table showing learned `00:00:00:00:00:01` on VLAN 10 across `SW1:Port1` and `SW2:Trunk2`.
8. `08_packet_inspector.png` — Packet & 802.1Q Frame Inspector showing decoded fields, tagging operations, forwarding decisions, and hex/ASCII dump.
9. `09_pcap_export.png` — PCAP Capture & Export showing libpcap export stats, independent `verify_pcap` structural report (`structure_valid: True`), and Scapy `rdpcap()` summary.
10. `10_empty_and_error.png` — Empty topology overlay ("No Topology Loaded") and inline dismissible error banner (`VLAN ID must be between 1 and 4094 (got 4095)`).

---

## 2. Findings & Fixes Applied During Visual Review

1. **Offscreen font fallback defect:** Initial capture under `QT_QPA_PLATFORM=offscreen` rendered glyph boxes (`□□□`). Switched screenshot capture to native Windows QPA with `WA_DontShowOnScreen` to verify real `Segoe UI` / `Consolas` rendering.
2. **Canvas width crowding:** Having both `InspectorPanel` and `SimulationPanel` side-by-side reduced central canvas space. Unified them into a single `356px` right-side `QTabWidget` (`Simulation` / `Inspector`) that auto-switches to `Inspector` on node/link click.
3. **Playback `QToolButton` styling:** Playback controls initially inherited default light button backgrounds. Added explicit dark `QToolButton` QSS rules in `frontend/styles/theme.py`.
4. **Qt `&` mnemonic rendering:** Single `&` in `Switches & Ports`, `Send & Trace Packet`, and `Export & Verify PCAP` was interpreted as a mnemonic accelerator. Escaped as `&&` in `sidebar.py`, `simulation_panel.py`, and `pcap_view.py`.
5. **Sidebar width:** Widened `Sidebar` from `216px` to `228px` for balanced label padding.

---

## 3. Remaining Visual Limitations

- External Wireshark GUI launch was not tested because Wireshark is not assumed installed in this environment.
- `DeviceNodeItem` uses two-sided (left/right) port attachment handles rather than per-port individual pins when a switch has >2 links, keeping the node compact and uncluttered.

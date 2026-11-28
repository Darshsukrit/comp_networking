# VLANWeaver — Final Workflow Verification Matrix

**Verification Method:** Live PyQt6 `MainWindow` execution (`verify_release_workflows.py`) + `python -m pytest -q` (176 tests) + `1440×900` visual inspection.

| # | Workflow | Valid Case | Invalid / Error Case | Status |
|---|---|---|---|---|
| 1 | Create network | `new_empty_network()` clears devices/links/VLANs | — | **VERIFIED** |
| 2 | Add & remove devices | `add_device` (switch & end_device), `remove_device` | Invalid MAC rejected (`ValidationError`) | **VERIFIED** |
| 3 | Configure VLANs | `add_vlan`, `update_vlan`, `remove_vlan` | Reserved VID `4095` rejected | **VERIFIED** |
| 4 | Configure switch ports | Access & Trunk port configuration | Undefined VLAN rejected & rolled back | **VERIFIED** |
| 5 | Connect devices & switches | Access & Trunk links created | Self-link rejected | **VERIFIED** |
| 6 | Same-VLAN packet simulation | `PC1 -> PC2` (VLAN 10) `delivered=True` | Processing before `Start Sim` raises `SimulationError` | **VERIFIED** |
| 7 | Cross-VLAN packet simulation | `PC1 (V10) -> PC3 (V20)` `dropped=True` (L2 isolation) | — | **VERIFIED** |
| 8 | Inspect metadata & trace | `PacketInspectorView`, `MACTableView`, `SimulationPanel` populated | Empty state shown when no packets | **VERIFIED** |
| 9 | Reset simulation | Clears MAC tables, `active_result`, and outcome banner | — | **VERIFIED** |
| 10 | Export PCAP | File created (`>24` bytes), `verify_pcap` + Scapy `rdpcap()` pass | Invalid path/extension raises `PCAPError` | **VERIFIED** *(Wireshark GUI: **NOT VERIFIED**)* |
| 11 | Save & reload config | `save_network_file` + `open_network_file` restores 10 devices | Invalid JSON rejected; prior state preserved | **VERIFIED** |

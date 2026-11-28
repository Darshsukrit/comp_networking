# VLANWeaver — Frontend Remediation Report

**Audit Date:** 2026-11-29  
**Scope:** Defects discovered and remediated during the independent Forensic Acceptance Audit.

---

## Defects Discovered & Remediated

| ID | Severity | Component | Defect | Remediation Applied |
|---|---|---|---|---|
| **F-01** | Medium | `frontend/core/application_controller.py` | Topology edits re-initialized the backend simulation but left stale `UIState.active_result` and playback state visible. | Added `_after_topology_edit()` to stop playback and clear `active_result` on every topology/VLAN/port/link mutation. |
| **F-02** | High | `frontend/core/backend_adapter.py` | `load_network_file()` replaced `self.config` before validating the loaded `NetworkConfig`, allowing invalid JSON configs to silently replace valid state. | Added `self.backend.validate_network(loaded)` before assigning `self.config`. |
| **F-03** | Medium | `frontend/core/backend_adapter.py` | `add_or_update_port()` mutated `PortConfig` in-place without verifying referenced VLANs exist or rolling back on `ValidationError`. | Added VLAN existence validation and rollback on `VLANWeaverError`. |
| **F-04** | High | `frontend/core/application_controller.py`, `frontend/main_window.py` | Mutating controller actions were not guarded against an active `_WorkerThread`; `MainWindow` did not wait for workers on close; `worker.deleteLater` was missing. | Added `_reject_if_busy()` guards, `worker.deleteLater`, and `MainWindow.closeEvent()` -> `controller.shutdown()`. |
| **F-06** | Low | `frontend/views/simulator_view.py` | `SimulatorView.display_result(None)` kept the previous green/red outcome banner stylesheet after `reset_simulation()`. | Reset `_outcome_lbl` stylesheet to neutral `BG_SECONDARY` when `result is None`. |

*(Note: F-05 — `save_network_file` saving draft configs — was audited and confirmed intentional for work-in-progress topologies.)*

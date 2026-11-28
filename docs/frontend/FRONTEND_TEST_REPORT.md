# VLANWeaver — Frontend & Integration Test Report

**Phase:** 12 — Testing and Verification  
**Environment:** Windows | Python 3.14.5 | pytest 9.2.0 | PyQt6 6.12.1 | Scapy 2.8.0  
**Command:** `python -m pytest -q`

---

## 1. Summary

| Suite | Scope | Total | Passed | Failed | Skipped |
|---|---|---|---|---|---|
| Existing Backend (`tests/test_*.py`) | VLAN, Ethernet, Switching, Ports, Topology, Packet, Simulation, PCAP, Facade, E2E | 161 | 161 | 0 | 0 |
| Frontend Integration (`tests/frontend/test_backend_adapter.py`) | Demo load, VLAN/Device/Port/Link CRUD, validation errors, L2 packet processing, MAC tables, PCAP export & verify | 5 | 5 | 0 | 0 |
| Frontend UI (`tests/frontend/test_frontend_ui.py`) | MainWindow startup, 8-view navigation, empty state, error banner, device selection/inspector, trace playback, Simulator/MAC/Inspector views | 4 | 4 | 0 | 0 |
| **Total** | **All automated tests** | **170** | **170** | **0** | **0** |

---

## 2. Notes & Limitations

- All 161 existing backend tests were preserved without modification or relaxation.
- Headless UI tests run with `QT_QPA_PLATFORM=offscreen` (`tests/frontend/conftest.py`).
- Visual desktop rendering was separately verified at `1440×900` using native Windows QPA (`FRONTEND_VISUAL_REVIEW.md`).

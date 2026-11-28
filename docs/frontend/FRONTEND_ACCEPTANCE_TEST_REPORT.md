# VLANWeaver — Frontend Acceptance Test Report

**Date:** 2026-11-29  
**Environment:** Windows | Python 3.14.5 | pytest 9.2.0 | PyQt6 6.12.1 | Scapy 2.8.0  
**Command:** `python -m pytest -q`

---

## Test Results After Forensic Remediation

| Suite | File(s) | Total | Passed | Failed | Skipped |
|---|---|---|---|---|---|
| Existing Backend Regression | `tests/test_*.py` | 161 | 161 | 0 | 0 |
| BackendAdapter Integration | `tests/frontend/test_backend_adapter.py` | 5 | 5 | 0 | 0 |
| Frontend UI & Navigation | `tests/frontend/test_frontend_ui.py` | 4 | 4 | 0 | 0 |
| Forensic Regression Suite | `tests/frontend/test_forensic_regression.py` | 6 | 6 | 0 | 0 |
| **Total** | **All suites** | **176** | **176** | **0** | **0** |

---

## Verification Notes

- Zero existing backend tests were modified, weakened, or skipped.
- All 6 forensic regression tests (`F-01`, `F-02`, `F-03`, `F-04`, `F-06`, and invalid PCAP destination handling) pass against the real `VLANWeaverBackend` and `MainWindow`.

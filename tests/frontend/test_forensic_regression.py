"""Forensic acceptance & regression tests for frontend defects F-01 through F-06."""

from __future__ import annotations

import json
import os
import tempfile
import pytest

from vlanweaver.exceptions import ValidationError, PCAPError
from frontend.core.backend_adapter import BackendAdapter
from frontend.main_window import MainWindow


class TestForensicRegression:
    def test_f01_topology_edit_clears_stale_active_result(self, qapp):
        win = MainWindow(load_demo_on_start=True)
        win.controller.start_simulation()
        res = win.controller.adapter.process_packet("PC1", "Port1", "00:00:00:00:00:02")
        win.controller._on_packet_done(res, auto_play=False)
        assert win.controller.state.active_result is not None

        # Adding a VLAN should clear stale active_result and playback
        assert win.controller.add_vlan(50, "Guest") is True
        assert win.controller.state.active_result is None
        assert win.controller.state.playback_step == -1
        win.close()

    def test_f02_invalid_json_load_preserves_previous_config(self):
        adapter = BackendAdapter()
        adapter.load_campus_demo()
        prev_count = len(adapter.config.devices)

        bad_data = {
            "version": "1.0",
            "vlans": [{"vid": 10, "name": "Sales"}],
            "devices": [{"device_id": "SW1", "device_type": "switch", "mac_address": "BAD_MAC", "ports": []}],
            "links": [],
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
            json.dump(bad_data, tf)
            path = tf.name
        try:
            with pytest.raises(ValidationError):
                adapter.load_network_file(path)
            assert len(adapter.config.devices) == prev_count
        finally:
            if os.path.exists(path):
                os.unlink(path)

    def test_f03_port_update_rejects_undefined_vlan_and_preserves_old(self):
        adapter = BackendAdapter()
        adapter.load_campus_demo()
        with pytest.raises(ValidationError):
            adapter.add_or_update_port("SW1", "Port1", "access", 999, None)
        assert adapter.get_port_config("SW1", "Port1").access_vlan == 10

    def test_f04_busy_guard_prevents_concurrent_mutation_and_shutdown_safe(self, qapp):
        win = MainWindow(load_demo_on_start=True)

        class FakeWorker:
            def isRunning(self):
                return True

            def wait(self, _ms=0):
                return True

        win.controller._active_worker = FakeWorker()
        assert win.controller.is_busy() is True
        assert win.controller.add_vlan(60, "Blocked") is False
        assert win._error_banner.isHidden() is False
        win.controller._active_worker = None
        win.close()

    def test_f06_reset_clears_simulator_outcome_banner_style(self, qapp):
        win = MainWindow(load_demo_on_start=True)
        win.controller.start_simulation()
        res = win.controller.adapter.process_packet("PC1", "Port1", "00:00:00:00:00:02")
        win.controller._on_packet_done(res, auto_play=False)
        assert "DELIVERED" in win.views["simulator"]._outcome_lbl.text()

        win.controller.reset_simulation()
        win.views["simulator"].refresh()
        assert win.views["simulator"]._outcome_lbl.text() == "No packet executed yet."
        win.close()

    def test_pcap_invalid_destination_raises_pcap_error(self):
        adapter = BackendAdapter()
        adapter.load_campus_demo()
        with pytest.raises(PCAPError):
            adapter.export_pcap("invalid_extension.txt")
        with pytest.raises(PCAPError):
            adapter.export_pcap(os.path.join("nonexistent_dir_xyz", "out.pcap"))

"""Frontend UI & MainWindow integration tests."""

from __future__ import annotations

from vlanweaver.models import BROADCAST_MAC
from frontend.main_window import MainWindow


class TestFrontendUI:
    def test_startup_and_navigation(self, qapp):
        win = MainWindow(load_demo_on_start=True)
        assert win.views["topology"]._node_items
        assert len(win.views["topology"]._node_items) == 10
        assert len(win.views["topology"]._link_items) == 9

        for key in ("overview", "topology", "vlans", "switches", "simulator", "mac_table", "inspector", "pcap"):
            win.navigate_to(key)
            assert win.stack.currentWidget() is win.views[key]
        win.close()

    def test_empty_state_and_error_banner(self, qapp):
        win = MainWindow(load_demo_on_start=False)
        assert len(win.views["topology"]._node_items) == 0
        assert win.views["topology"]._empty_overlay.isHidden() is False

        # Trigger invalid VLAN via controller -> error banner shown
        ok = win.controller.add_vlan(4095, "Bad")
        assert ok is False
        assert win._error_banner.isHidden() is False
        win.close()

    def test_device_selection_and_inspector(self, qapp):
        win = MainWindow(load_demo_on_start=True)
        win.controller.state.select_device("SW1")
        assert win.views["topology"]._inspector._header.text() == "SW1"
        assert win.views["topology"]._inspector._ports_list.count() == 5
        win.close()

    def test_simulation_views_and_trace_playback(self, qapp):
        win = MainWindow(load_demo_on_start=True)
        assert win.controller.start_simulation() is True

        # Process packet directly through adapter and notify controller
        res = win.controller.adapter.process_packet("PC1", "Port1", "00:00:00:00:00:05")
        win.controller._on_packet_done(res, auto_play=False)

        assert win.controller.state.playback_step == 0
        win.controller.step_forward()
        assert win.controller.state.playback_step == 1
        win.controller.step_backward()
        assert win.controller.state.playback_step == 0

        # Check Simulator, MAC Table, and Packet Inspector populated
        assert win.views["simulator"]._trace_table.rowCount() == len(res.processing_trace)
        assert win.views["mac_table"]._table.rowCount() >= 1
        assert win.views["inspector"]._pkt_list.count() == 1
        assert win.views["inspector"]._fields_table.rowCount() >= 5

        # Cross-VLAN drop check
        res_drop = win.controller.adapter.process_packet("PC1", "Port1", "00:00:00:00:00:03")
        win.controller._on_packet_done(res_drop, auto_play=False)
        assert "DROPPED" in win.views["simulator"]._outcome_lbl.text()

        # Broadcast check
        res_bcast = win.controller.adapter.process_packet("PC1", "Port1", BROADCAST_MAC)
        assert res_bcast.delivered is True
        win.close()

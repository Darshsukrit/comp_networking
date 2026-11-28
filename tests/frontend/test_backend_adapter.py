"""Integration tests for BackendAdapter against real VLANWeaverBackend."""

from __future__ import annotations

import os
import tempfile
import pytest

from vlanweaver.exceptions import ValidationError, SimulationError
from vlanweaver.models import BROADCAST_MAC
from frontend.core.backend_adapter import BackendAdapter


class TestBackendAdapterIntegration:
    def test_campus_demo_loads_and_validates(self):
        adapter = BackendAdapter()
        cfg = adapter.load_campus_demo()
        assert len(cfg.vlans) == 4
        assert len(cfg.devices) == 10
        assert len(cfg.links) == 9
        state = adapter.get_simulation_state()
        assert state["state"] == "READY"

    def test_vlan_crud_and_validation(self):
        adapter = BackendAdapter()
        adapter.add_vlan(10, "Sales")
        assert len(adapter.config.vlans) == 1
        adapter.update_vlan(10, "SalesDept")
        assert adapter.config.vlans[0].name == "SalesDept"

        with pytest.raises(ValidationError):
            adapter.add_vlan(4095, "Reserved")
        with pytest.raises(ValidationError):
            adapter.add_vlan(10, "Duplicate")

        adapter.remove_vlan(10)
        assert len(adapter.config.vlans) == 0

    def test_device_port_link_crud_and_errors(self):
        adapter = BackendAdapter()
        adapter.add_vlan(10, "Sales")
        adapter.add_device("SW1", "switch", "AA:BB:CC:00:00:01")
        adapter.add_device("PC1", "end_device", "00:00:00:00:00:01")

        with pytest.raises(ValidationError):
            adapter.add_device("PC2", "end_device", "BAD_MAC")
        with pytest.raises(ValidationError):
            adapter.add_device("PC2", "end_device", "00:00:00:00:00:01")

        adapter.add_or_update_port("SW1", "Port1", "access", 10, None)
        adapter.add_or_update_port("PC1", "Port1", "access", 10, None)
        lid = adapter.add_link("SW1", "Port1", "PC1", "Port1")
        assert lid == "Link1"
        assert adapter.get_simulation_state()["state"] == "READY"

        adapter.remove_link(lid)
        assert len(adapter.config.links) == 0
        adapter.remove_device("PC1")
        assert len(adapter.config.devices) == 1

    def test_packet_processing_all_l2_behaviors(self):
        adapter = BackendAdapter()
        adapter.load_campus_demo()

        # Cannot process before start
        with pytest.raises(SimulationError):
            adapter.process_packet("PC1", "Port1", "00:00:00:00:00:02")

        adapter.start_simulation()
        assert adapter.get_simulation_state()["state"] == "RUNNING"

        # Same-VLAN unicast
        r1 = adapter.process_packet("PC1", "Port1", "00:00:00:00:00:02")
        assert r1.delivered is True
        assert r1.trunk_crossings == 0

        # Cross-switch trunk unicast
        r2 = adapter.process_packet("PC1", "Port1", "00:00:00:00:00:05")
        assert r2.delivered is True
        assert r2.trunk_crossings == 1

        # Cross-VLAN drop (L2 isolation)
        r3 = adapter.process_packet("PC1", "Port1", "00:00:00:00:00:03")
        assert r3.delivered is False
        assert r3.dropped is True

        # Broadcast in VLAN 10
        r4 = adapter.process_packet("PC1", "Port1", BROADCAST_MAC)
        assert r4.delivered is True

        # MAC table populated
        tables = adapter.get_all_mac_tables()
        assert "00:00:00:00:00:01@10" in tables["SW1"]

    def test_pcap_export_and_verify(self):
        adapter = BackendAdapter()
        adapter.load_campus_demo()
        adapter.start_simulation()
        adapter.process_packet("PC1", "Port1", "00:00:00:00:00:05")

        with tempfile.NamedTemporaryFile(suffix=".pcap", delete=False) as tf:
            pcap_path = tf.name
        try:
            report = adapter.export_pcap(pcap_path)
            assert report["export"]["packet_count"] >= 1
            assert report["verification"]["structure_valid"] is True
            assert len(report["scapy_summary"]) >= 1
        finally:
            if os.path.exists(pcap_path):
                os.unlink(pcap_path)

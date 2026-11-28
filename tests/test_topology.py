"""Unit tests for topology engine (topology.py)."""

import pytest

from vlanweaver.topology import TopologyEngine
from vlanweaver.exceptions import TopologyError, ValidationError


class TestTopologyEngine:
    def setup_method(self):
        self.engine = TopologyEngine()

    def test_create_device(self):
        dev = self.engine.create_device("PC1", "end_device",
                                        "00:00:00:00:00:01")
        assert dev.device_id == "PC1"
        assert dev.device_type == "end_device"
        assert str(dev.mac_address) == "00:00:00:00:00:01"

    def test_create_switch(self):
        dev = self.engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        assert dev.device_type == "switch"

    def test_create_device_invalid_mac(self):
        with pytest.raises(ValidationError):
            self.engine.create_device("PC1", "end_device", "not-a-mac")

    def test_remove_device(self):
        self.engine.create_device("PC1", "end_device",
                                  "00:00:00:00:00:01")
        self.engine.remove_device("PC1")
        with pytest.raises(TopologyError):
            self.engine.topology.get_device("PC1")

    def test_configure_port(self):
        self.engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        port = self.engine.configure_port("SW1", "Port1", "access", 10)
        assert port.port_id == "Port1"
        assert port.access_vlan == 10
        assert port.is_access()

    def test_create_link(self):
        self.engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        self.engine.create_device("PC1", "end_device",
                                  "00:00:00:00:00:01")
        self.engine.configure_port("SW1", "Port1", "access", 10)
        self.engine.configure_port("PC1", "Port1", "access", 10)
        link = self.engine.create_link("Link1", "SW1", "Port1",
                                       "PC1", "Port1", "access")
        assert link.link_id == "Link1"

    def test_create_link_duplicate(self):
        self.engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        self.engine.create_device("PC1", "end_device",
                                  "00:00:00:00:00:01")
        self.engine.configure_port("SW1", "Port1", "access", 10)
        self.engine.configure_port("PC1", "Port1", "access", 10)
        self.engine.create_link("Link1", "SW1", "Port1",
                                "PC1", "Port1", "access")
        with pytest.raises(TopologyError):
            self.engine.create_link("Link1", "SW1", "Port1",
                                    "PC1", "Port1", "access")

    def test_create_vlan(self):
        vlan = self.engine.create_vlan(10, "VLAN10")
        assert vlan.vid == 10
        assert vlan.name == "VLAN10"

    def test_add_port_to_vlan(self):
        self.engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        self.engine.configure_port("SW1", "Port1", "access", 10)
        self.engine.create_vlan(10, "VLAN10")
        self.engine.add_port_to_vlan("SW1", "Port1", 10)
        vlan = self.engine.topology.get_vlan(10)
        assert "SW1:Port1" in vlan.member_ports

    def test_inspect_topology(self):
        self.engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        self.engine.create_vlan(10, "VLAN10")
        inspection = self.engine.inspect_topology()
        assert "SW1" in inspection["devices"]
        assert inspection["devices"]["SW1"]["type"] == "switch"
        assert 10 in inspection["vlans"]

    def test_get_switches(self):
        self.engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        self.engine.create_device("PC1", "end_device",
                                  "00:00:00:00:00:01")
        switches = self.engine.get_switches()
        assert "SW1" in switches

    def test_get_end_devices(self):
        self.engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        self.engine.create_device("PC1", "end_device",
                                  "00:00:00:00:00:01")
        end_devices = self.engine.get_end_devices()
        assert "PC1" in end_devices

    def test_remove_switch_non_switch(self):
        self.engine.create_device("PC1", "end_device",
                                  "00:00:00:00:00:01")
        with pytest.raises(TopologyError):
            self.engine.remove_switch("PC1")


class TestTopologyValidation:
    def setup_method(self):
        self.engine = TopologyEngine()

    def test_validate_before_simulation_ok(self):
        self.engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        self.engine.create_device("PC1", "end_device",
                                  "00:00:00:00:00:01")
        self.engine.configure_port("SW1", "Port1", "access", 10)
        self.engine.configure_port("PC1", "Port1", "access", 10)
        self.engine.create_link("Link1", "SW1", "Port1", "PC1", "Port1",
                                "access")
        self.engine.validate_before_simulation()  # Should not raise

    def test_validate_trunk_non_trunk_ports(self):
        self.engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        self.engine.create_switch("SW2", "AA:BB:CC:00:00:02")
        self.engine.configure_port("SW1", "Port1", "access", 10)  # not trunk
        self.engine.configure_port("SW2", "Port1", "access", 10)  # not trunk
        self.engine.create_link("Link1", "SW1", "Port1", "SW2", "Port1",
                                "trunk")  # trunk link on access ports
        issues = self.engine.validate_link_state()
        assert len(issues) > 0
        assert "Trunk link" in issues[0]

"""Unit tests for the backend facade (facade.py)."""

import pytest

from vlanweaver.facade import VLANWeaverBackend
from vlanweaver.models import EthernetFrame


class TestVLANWeaverBackend:
    def setup_method(self):
        self.backend = VLANWeaverBackend()

    def test_create_network(self):
        config = self.backend.create_network()
        assert config is not None
        assert config.vlans == []
        assert config.devices == []

    def test_add_vlan(self):
        config = self.backend.create_network()
        self.backend.add_vlan(config, 10, "VLAN10")
        assert len(config.vlans) == 1
        assert config.vlans[0].vid == 10
        assert config.vlans[0].name == "VLAN10"

    def test_add_device(self):
        config = self.backend.create_network()
        self.backend.add_device(config, "SW1", "switch", "AA:BB:CC:00:00:01")
        assert len(config.devices) == 1
        assert config.devices[0].device_id == "SW1"

    def test_add_port(self):
        config = self.backend.create_network()
        self.backend.add_device(config, "SW1", "switch", "AA:BB:CC:00:00:01")
        self.backend.add_port(config, "SW1", "Port1", "access", 10)
        dev = config.devices[0]
        assert len(dev.ports) == 1
        assert dev.ports[0].port_id == "Port1"
        assert dev.ports[0].access_vlan == 10

    def test_add_link(self):
        config = self.backend.create_network()
        self.backend.add_device(config, "SW1", "switch", "AA:BB:CC:00:00:01")
        self.backend.add_device(config, "PC1", "end_device",
                                "00:00:00:00:00:01")
        self.backend.add_port(config, "SW1", "Port1", "access", 10)
        self.backend.add_port(config, "PC1", "Port1", "access", 10)
        self.backend.add_link(config, "Link1", "SW1", "Port1", "PC1", "Port1",
                              "access")
        assert len(config.links) == 1

    def test_validate_network_ok(self):
        config = self.backend.create_network()
        self.backend.add_vlan(config, 10, "VLAN10")
        self.backend.add_device(config, "SW1", "switch", "AA:BB:CC:00:00:01")
        self.backend.add_device(config, "PC1", "end_device",
                                "00:00:00:00:00:01")
        self.backend.add_port(config, "SW1", "Port1", "access", 10)
        self.backend.add_port(config, "PC1", "Port1", "access", 10)
        self.backend.add_link(config, "Link1", "SW1", "Port1", "PC1", "Port1",
                              "access")
        # Should not raise
        self.backend.validate_network(config)

    def test_generate_packet(self):
        frame = self.backend.generate_packet(
            src_mac="00:00:00:00:00:01",
            dst_mac="00:00:00:00:00:02",
        )
        assert isinstance(frame, EthernetFrame)
        assert str(frame.src_mac) == "00:00:00:00:00:01"

    def test_initialize_simulation(self):
        sid = self.backend.initialize_simulation("sim-1")
        assert sid == "sim-1"

    def test_get_simulation_state(self):
        state = self.backend.get_simulation_state()
        assert "state" in state
        assert "packets_processed" in state

    def test_inspect_topology_empty(self):
        topo = self.backend.inspect_topology()
        assert "devices" in topo
        assert "links" in topo
        assert "vlans" in topo

    def test_get_last_result_none(self):
        assert self.backend.get_last_result() is None

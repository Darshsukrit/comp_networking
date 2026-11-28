"""Unit tests for packet processing engine (packet.py)."""

import pytest

from vlanweaver.packet import PacketProcessingEngine, PacketGenerationEngine
from vlanweaver.topology import TopologyEngine
from vlanweaver.switching import ForwardingEngine
from vlanweaver.ports import PortConfigurationManager
from vlanweaver.history import HistoryEngine
from vlanweaver.models import EthernetFrame, MACAddress, BROADCAST_MAC


class TestPacketGenerationEngine:
    def test_generate_packet_defaults(self):
        frame = PacketGenerationEngine.generate_packet()
        assert str(frame.src_mac) == "00:00:00:00:00:01"
        assert str(frame.dst_mac) == "00:00:00:00:00:02"
        assert frame.ethertype == 0x0800

    def test_generate_packet_custom(self):
        frame = PacketGenerationEngine.generate_packet(
            src_mac="AA:BB:CC:DD:EE:FF",
            dst_mac="11:22:33:44:55:66",
            ethertype=0x0806,
            payload=b"arp",
        )
        assert str(frame.src_mac) == "AA:BB:CC:DD:EE:FF"
        assert str(frame.dst_mac) == "11:22:33:44:55:66"
        assert frame.ethertype == 0x0806
        assert frame.payload == b"arp"

    def test_generate_packet_invalid_mac(self):
        with pytest.raises(Exception):
            PacketGenerationEngine.generate_packet(
                src_mac="not-a-mac",
            )


class TestPacketProcessingEngine:
    def setup_method(self):
        self.topo_engine = TopologyEngine()
        self.fwd_engine = ForwardingEngine(self.topo_engine)
        self.port_mgr = PortConfigurationManager()
        self.history = HistoryEngine()
        self.processor = PacketProcessingEngine(
            self.topo_engine, self.fwd_engine, self.port_mgr, self.history,
        )

    def _build_simple_topology(self):
        """Build a simple topology: SW1 connected to PC1 and PC2."""
        self.topo_engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        self.topo_engine.create_device("PC1", "end_device",
                                       "00:00:00:00:00:01")
        self.topo_engine.create_device("PC2", "end_device",
                                       "00:00:00:00:00:02")
        self.topo_engine.configure_port("SW1", "Port1", "access", 10)
        self.topo_engine.configure_port("SW1", "Port2", "access", 10)
        self.topo_engine.configure_port("PC1", "Port1", "access", 10)
        self.topo_engine.configure_port("PC2", "Port1", "access", 10)
        self.topo_engine.create_link("Link1", "SW1", "Port1", "PC1", "Port1",
                                     "access")
        self.topo_engine.create_link("Link2", "SW1", "Port2", "PC2", "Port1",
                                     "access")

    def test_process_packet_same_switch_unicast(self):
        self._build_simple_topology()
        frame = EthernetFrame(
            dst_mac="00:00:00:00:00:02",
            src_mac="00:00:00:00:00:01",
            ethertype=0x0800,
            payload=b"test",
        )
        result = self.processor.process(frame, "PC1", "Port1",
                                        simulation_id="test1")
        assert result.delivered is True
        assert result.dropped is False
        assert result.destination_device == "PC2"
        assert result.assigned_vlan == 10

    def test_process_packet_unknown_destination(self):
        """PC1 sends to a MAC that doesn't exist - should flood and not deliver."""
        self._build_simple_topology()
        frame = EthernetFrame(
            dst_mac="00:00:00:00:00:99",
            src_mac="00:00:00:00:00:01",
            ethertype=0x0800,
            payload=b"test",
        )
        result = self.processor.process(frame, "PC1", "Port1",
                                        simulation_id="test2")
        # Unknown unicast floods but no device has that MAC, so not delivered
        assert result.delivered is False
        assert result.dropped is True
        assert "not reached" in result.drop_reason or "not delivered" in result.drop_reason

    def test_process_packet_broadcast(self):
        self._build_simple_topology()
        frame = EthernetFrame(
            dst_mac=str(BROADCAST_MAC),
            src_mac="00:00:00:00:00:01",
            ethertype=0x0800,
            payload=b"broadcast",
        )
        result = self.processor.process(frame, "PC1", "Port1",
                                        simulation_id="test3")
        assert result.delivered is True
        assert result.dropped is False
        assert result.destination_device == "PC2"

    def test_process_packet_source_device_not_found(self):
        frame = EthernetFrame(
            dst_mac="00:00:00:00:00:02",
            src_mac="00:00:00:00:00:01",
            ethertype=0x0800,
            payload=b"test",
        )
        result = self.processor.process(frame, "NONEXISTENT", "Port1",
                                        simulation_id="test4")
        assert result.dropped is True
        assert "Source device not found" in result.drop_reason

    def test_process_packet_source_port_not_found(self):
        self._build_simple_topology()
        frame = EthernetFrame(
            dst_mac="00:00:00:00:00:02",
            src_mac="00:00:00:00:00:01",
            ethertype=0x0800,
            payload=b"test",
        )
        result = self.processor.process(frame, "PC1", "NONEXISTENT",
                                        simulation_id="test5")
        assert result.dropped is True
        assert "Source port not found" in result.drop_reason

    def test_process_packet_returns_packet_result(self):
        self._build_simple_topology()
        frame = EthernetFrame(
            dst_mac="00:00:00:00:00:02",
            src_mac="00:00:00:00:00:01",
            ethertype=0x0800,
            payload=b"test",
        )
        result = self.processor.process(frame, "PC1", "Port1",
                                        simulation_id="test6")
        assert result.packet_id is not None
        assert result.source_device == "PC1"
        assert result.src_mac == MACAddress("00:00:00:00:00:01")
        assert result.dst_mac == MACAddress("00:00:00:00:00:02")
        assert len(result.processing_trace) > 0

    def test_processing_trace_stages(self):
        self._build_simple_topology()
        frame = EthernetFrame(
            dst_mac="00:00:00:00:00:02",
            src_mac="00:00:00:00:00:01",
            ethertype=0x0800,
            payload=b"test",
        )
        result = self.processor.process(frame, "PC1", "Port1",
                                        simulation_id="test7")
        stages = [trace["stage"] for trace in result.processing_trace]
        assert "source_device" in stages
        assert "ingress_validation" in stages
        assert "vlan_classification" in stages
        assert "forwarding_decision" in stages or "destination_delivery" in stages

    def test_mac_learning_on_switch_not_end_device(self):
        """Verify MAC learning happens on SW1, not PC1."""
        self._build_simple_topology()
        frame = EthernetFrame(
            dst_mac="00:00:00:00:00:02",
            src_mac="00:00:00:00:00:01",
            ethertype=0x0800,
            payload=b"test",
        )
        result = self.processor.process(frame, "PC1", "Port1",
                                        simulation_id="test8")
        # SW1 should have learned PC1's MAC on Port1 VLAN 10
        mac_table = self.fwd_engine.get_mac_table("SW1")
        assert "00:00:00:00:00:01@10" in mac_table
        assert mac_table["00:00:00:00:00:01@10"]["port"] == "Port1"

    def test_packet_id_auto_generated(self):
        self._build_simple_topology()
        frame = EthernetFrame(
            dst_mac="00:00:00:00:00:02",
            src_mac="00:00:00:00:00:01",
            ethertype=0x0800,
            payload=b"test",
        )
        result = self.processor.process(frame, "PC1", "Port1",
                                        simulation_id="test9")
        assert result.packet_id is not None
        assert len(result.packet_id) > 0

    def test_custom_packet_id(self):
        self._build_simple_topology()
        frame = EthernetFrame(
            dst_mac="00:00:00:00:00:02",
            src_mac="00:00:00:00:00:01",
            ethertype=0x0800,
            payload=b"test",
        )
        result = self.processor.process(frame, "PC1", "Port1",
                                        packet_id="custom-id-123",
                                        simulation_id="test10")
        assert result.packet_id == "custom-id-123"

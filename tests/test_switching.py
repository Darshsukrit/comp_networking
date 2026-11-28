"""Unit tests for MAC learning table and forwarding engine (switching.py)."""

import pytest

from vlanweaver.switching import MACLearningTable, ForwardingEngine, MACEntry
from vlanweaver.models import ForwardingDecision
from vlanweaver.topology import TopologyEngine


class TestMACLearningTable:
    def test_learn_and_lookup(self):
        table = MACLearningTable("SW1")
        table.learn("00:00:00:00:00:01", 10, "Port1")
        port = table.lookup("00:00:00:00:00:01", 10)
        assert port == "Port1"

    def test_vlan_scoped_lookup(self):
        table = MACLearningTable("SW1")
        table.learn("00:00:00:00:00:01", 10, "Port1")
        # Same MAC on different VLAN should not be found
        port = table.lookup("00:00:00:00:00:01", 20)
        assert port is None

    def test_unknown_mac(self):
        table = MACLearningTable("SW1")
        port = table.lookup("00:00:00:00:00:99", 10)
        assert port is None

    def test_mac_movement(self):
        table = MACLearningTable("SW1")
        table.learn("00:00:00:00:00:01", 10, "Port1")
        table.learn("00:00:00:00:00:01", 10, "Port2")
        port = table.lookup("00:00:00:00:00:01", 10)
        assert port == "Port2"  # Moved to Port2

    def test_get_table(self):
        table = MACLearningTable("SW1")
        table.learn("00:00:00:00:00:01", 10, "Port1")
        table.learn("00:00:00:00:00:02", 20, "Port2")
        tbl = table.get_table()
        assert "00:00:00:00:00:01@10" in tbl
        assert "00:00:00:00:00:02@20" in tbl
        assert tbl["00:00:00:00:00:01@10"]["port"] == "Port1"
        assert tbl["00:00:00:00:00:01@10"]["switch"] == "SW1"

    def test_clear(self):
        table = MACLearningTable("SW1")
        table.learn("00:00:00:00:00:01", 10, "Port1")
        table.clear()
        assert table.size() == 0
        assert table.lookup("00:00:00:00:00:01", 10) is None


class TestForwardingEngine:
    def setup_method(self):
        self.topo_engine = TopologyEngine()
        self.fwd_engine = ForwardingEngine(self.topo_engine)

    def test_learn_source_mac(self):
        self.fwd_engine.learn_source_mac("SW1", "00:00:00:00:00:01", 10, "Port1")
        port = self.fwd_engine.lookup_destination("SW1", "00:00:00:00:00:01", 10)
        assert port == "Port1"

    def test_lookup_unknown_returns_none(self):
        port = self.fwd_engine.lookup_destination("SW1", "00:00:00:00:00:99", 10)
        assert port is None

    def test_vlan_scoped_lookup(self):
        self.fwd_engine.learn_source_mac("SW1", "00:00:00:00:00:01", 10, "Port1")
        port = self.fwd_engine.lookup_destination("SW1", "00:00:00:00:00:01", 20)
        assert port is None

    def test_forwarding_decision_known_unicast(self):
        # Need a topology with a switch and ports
        self.topo_engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        self.topo_engine.configure_port("SW1", "Port1", "access", 10)
        self.topo_engine.configure_port("SW1", "Port2", "access", 10)
        self.fwd_engine.learn_source_mac("SW1", "00:00:00:00:00:02", 10, "Port2")

        decision = self.fwd_engine.make_forwarding_decision(
            "SW1", "Port1", "00:00:00:00:00:02", 10,
            is_broadcast=False, is_multicast=False,
        )
        assert decision.action == "forward"
        assert decision.target_port == "Port2"

    def test_forwarding_decision_unknown_unicast_flood(self):
        self.topo_engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        self.topo_engine.configure_port("SW1", "Port1", "access", 10)
        self.topo_engine.configure_port("SW1", "Port2", "access", 10)

        decision = self.fwd_engine.make_forwarding_decision(
            "SW1", "Port1", "00:00:00:00:00:99", 10,
            is_broadcast=False, is_multicast=False,
        )
        assert decision.action == "flood"
        assert decision.target_port is None

    def test_forwarding_decision_broadcast_flood(self):
        self.topo_engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        self.topo_engine.configure_port("SW1", "Port1", "access", 10)
        self.topo_engine.configure_port("SW1", "Port2", "access", 10)
        from vlanweaver.models import BROADCAST_MAC

        decision = self.fwd_engine.make_forwarding_decision(
            "SW1", "Port1", str(BROADCAST_MAC), 10,
            is_broadcast=True, is_multicast=False,
        )
        assert decision.action == "flood"

    def test_forwarding_decision_drop_on_ingress_port(self):
        self.topo_engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        self.topo_engine.configure_port("SW1", "Port1", "access", 10)
        self.fwd_engine.learn_source_mac("SW1", "00:00:00:00:00:02", 10, "Port1")

        decision = self.fwd_engine.make_forwarding_decision(
            "SW1", "Port1", "00:00:00:00:00:02", 10,
            is_broadcast=False, is_multicast=False,
        )
        assert decision.action == "drop"
        assert "ingress port" in decision.reason

    def test_get_mac_table(self):
        self.fwd_engine.learn_source_mac("SW1", "00:00:00:00:00:01", 10, "Port1")
        tbl = self.fwd_engine.get_mac_table("SW1")
        assert "00:00:00:00:00:01@10" in tbl

    def test_clear_all_mac_tables(self):
        self.fwd_engine.learn_source_mac("SW1", "00:00:00:00:00:01", 10, "Port1")
        self.fwd_engine.clear_all_mac_tables()
        assert self.fwd_engine.get_mac_table("SW1") == {}

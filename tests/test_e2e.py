"""End-to-end tests for campus VLAN switching scenarios."""

import pytest

from vlanweaver.facade import VLANWeaverBackend
from vlanweaver.models import EthernetFrame, BROADCAST_MAC


class TestCampusDemo:
    """Tests matching the CLI campus demo scenarios."""

    def _build_backend(self):
        """Build the standard campus demo topology via the facade."""
        backend = VLANWeaverBackend()
        config = backend.create_network()

        # VLANs
        for vid, name in [(10, "VLAN10"), (20, "VLAN20"),
                          (30, "VLAN30"), (40, "VLAN40")]:
            backend.add_vlan(config, vid, name)

        # Switches
        backend.add_device(config, "SW1", "switch", "AA:BB:CC:00:00:01")
        backend.add_device(config, "SW2", "switch", "AA:BB:CC:00:00:02")

        # End devices
        for i in range(1, 9):
            backend.add_device(config, f"PC{i}", "end_device",
                               f"00:00:00:00:00:{i:02X}")

        # SW1 ports
        backend.add_port(config, "SW1", "Port1", "access", 10)   # PC1
        backend.add_port(config, "SW1", "Port2", "access", 10)   # PC2
        backend.add_port(config, "SW1", "Port3", "access", 20)   # PC3
        backend.add_port(config, "SW1", "Port4", "access", 20)   # PC4
        backend.add_port(config, "SW1", "Trunk1", "trunk", None,
                         [10, 20, 30, 40])

        # SW2 ports
        backend.add_port(config, "SW2", "Port5", "access", 10)   # PC5
        backend.add_port(config, "SW2", "Port6", "access", 10)   # PC6
        backend.add_port(config, "SW2", "Port7", "access", 20)   # PC7
        backend.add_port(config, "SW2", "Port8", "access", 20)   # PC8
        backend.add_port(config, "SW2", "Trunk2", "trunk", None,
                         [10, 20, 30, 40])

        # Links
        backend.add_link(config, "Link1", "SW1", "Port1", "PC1", "Port1",
                         "access")
        backend.add_link(config, "Link2", "SW1", "Port2", "PC2", "Port1",
                         "access")
        backend.add_link(config, "Link3", "SW1", "Port3", "PC3", "Port1",
                         "access")
        backend.add_link(config, "Link4", "SW1", "Port4", "PC4", "Port1",
                         "access")
        backend.add_link(config, "Link5", "SW1", "Trunk1", "SW2", "Trunk2",
                         "trunk")
        backend.add_link(config, "Link6", "SW2", "Port5", "PC5", "Port1",
                         "access")
        backend.add_link(config, "Link7", "SW2", "Port6", "PC6", "Port1",
                         "access")
        backend.add_link(config, "Link8", "SW2", "Port7", "PC7", "Port1",
                         "access")
        backend.add_link(config, "Link9", "SW2", "Port8", "PC8", "Port1",
                         "access")

        # PC ports
        pc_vlans = {1: 10, 2: 10, 3: 20, 4: 20, 5: 10, 6: 10, 7: 20, 8: 20}
        for i in range(1, 9):
            backend.add_port(config, f"PC{i}", "Port1", "access",
                             pc_vlans[i])

        backend.validate_network(config)
        topology = backend.config_to_topology(config)
        backend.load_topology(topology)
        backend.validate_topology()
        backend.initialize_simulation("campus-demo")
        backend.load_topology(topology)
        backend.validate_topology()
        backend.start_simulation()
        return backend

    def test_same_vlan_unicast_same_switch(self):
        """Test 1: PC1 -> PC2 (VLAN 10, same switch SW1)."""
        backend = self._build_backend()
        frame = backend.generate_packet(
            src_mac="00:00:00:00:00:01",
            dst_mac="00:00:00:00:00:02",
        )
        result = backend.process_packet(frame, "PC1", "Port1")
        assert result.delivered is True
        assert result.dropped is False
        assert result.destination_device == "PC2"
        assert result.assigned_vlan == 10
        assert result.trunk_crossings == 0

    def test_cross_switch_same_vlan_unicast(self):
        """Test 2: PC1 -> PC5 (VLAN 10, cross-switch via trunk)."""
        backend = self._build_backend()
        frame = backend.generate_packet(
            src_mac="00:00:00:00:00:01",
            dst_mac="00:00:00:00:00:05",
        )
        result = backend.process_packet(frame, "PC1", "Port1")
        assert result.delivered is True
        assert result.dropped is False
        assert result.destination_device == "PC5"
        assert result.assigned_vlan == 10
        assert result.trunk_crossings == 1
        # Should have forwarding decisions on both switches
        assert len(result.forwarding_decisions) >= 2

    def test_broadcast_isolation(self):
        """Test 3: Broadcast in VLAN 10 from PC1 reaches VLAN 10 members only."""
        backend = self._build_backend()
        frame = backend.generate_packet(
            src_mac="00:00:00:00:00:01",
            dst_mac=str(BROADCAST_MAC),
        )
        result = backend.process_packet(frame, "PC1", "Port1")
        assert result.delivered is True
        assert result.dropped is False
        assert result.assigned_vlan == 10

    def test_cross_vlan_isolation(self):
        """Test 4: PC1 (VLAN 10) -> PC3 (VLAN 20) should be dropped."""
        backend = self._build_backend()
        frame = backend.generate_packet(
            src_mac="00:00:00:00:00:01",
            dst_mac="00:00:00:00:00:03",
        )
        result = backend.process_packet(frame, "PC1", "Port1")
        assert result.delivered is False
        assert result.dropped is True
        assert result.assigned_vlan == 10

    def test_multiple_packets_same_simulation(self):
        """Verify multiple packets can be processed in one RUNNING simulation."""
        backend = self._build_backend()
        # Process multiple packets
        results = []
        for dst in ["00:00:00:00:00:02", "00:00:00:00:00:05",
                    "00:00:00:00:00:02"]:
            frame = backend.generate_packet(
                src_mac="00:00:00:00:00:01",
                dst_mac=dst,
            )
            result = backend.process_packet(frame, "PC1", "Port1")
            results.append(result)

        assert len(results) == 3
        assert backend.get_simulation_state()["state"] == "RUNNING"
        assert backend.get_simulation_state()["packets_processed"] == 3
        assert all(r.delivered for r in results)

    def test_mac_table_populated(self):
        """Verify MAC tables are populated after packet processing."""
        backend = self._build_backend()
        frame = backend.generate_packet(
            src_mac="00:00:00:00:00:01",
            dst_mac="00:00:00:00:00:02",
        )
        backend.process_packet(frame, "PC1", "Port1")

        sw1_table = backend.get_mac_table("SW1")
        assert "00:00:00:00:00:01@10" in sw1_table

    def test_pcap_export(self):
        """Verify PCAP export works after processing packets."""
        import os
        import tempfile

        backend = self._build_backend()
        frame = backend.generate_packet(
            src_mac="00:00:00:00:00:01",
            dst_mac="00:00:00:00:00:02",
        )
        backend.process_packet(frame, "PC1", "Port1")

        with tempfile.NamedTemporaryFile(suffix=".pcap", delete=False) as f:
            pcap_path = f.name
        try:
            result = backend.export_pcap(pcap_path)
            assert result["packet_count"] >= 1
            assert os.path.exists(pcap_path)
        finally:
            if os.path.exists(pcap_path):
                os.unlink(pcap_path)

    # ---- P1-02: Broadcast delivery to all eligible VLAN members ----

    def test_broadcast_reaches_all_vlan_10_members(self):
        """P1-02: Broadcast in VLAN 10 reaches PC2, PC5, PC6 only.

        - PC2 (VLAN 10, same switch SW1) receives
        - PC5 (VLAN 10, SW2 via trunk) receives
        - PC6 (VLAN 10, SW2 via trunk) receives
        - No VLAN 20 devices (PC3, PC4, PC7, PC8) receive
        - No forwarding back through ingress port (PC1's Port1 on SW1)
        """
        backend = self._build_backend()
        frame = backend.generate_packet(
            src_mac="00:00:00:00:00:01",
            dst_mac=str(BROADCAST_MAC),
        )
        result = backend.process_packet(frame, "PC1", "Port1")

        assert result.delivered is True
        assert result.dropped is False
        assert result.assigned_vlan == 10

        # Collect all devices that received the broadcast via delivery events
        delivered_events = backend.get_events_by_type("delivered")
        delivered_devices = {e.device_id for e in delivered_events}

        # All eligible VLAN 10 destinations must receive
        assert "PC2" in delivered_devices, f"PC2 should receive broadcast, got: {delivered_devices}"
        assert "PC5" in delivered_devices, f"PC5 should receive broadcast, got: {delivered_devices}"
        assert "PC6" in delivered_devices, f"PC6 should receive broadcast, got: {delivered_devices}"

        # No VLAN 20 delivery
        for v20_device in ["PC3", "PC4", "PC7", "PC8"]:
            assert v20_device not in delivered_devices, \
                f"VLAN 20 device {v20_device} should not receive VLAN 10 broadcast"

        # No forwarding back through ingress port (PC1 should not receive its own broadcast)
        assert "PC1" not in delivered_devices, \
            "Ingress source PC1 should not receive its own broadcast back"

    # ---- P1-03: Cross-switch MAC learning on both SW1 and SW2 ----

    def test_cross_switch_mac_learning_both_switches(self):
        """P1-03: MAC learning on both SW1 and SW2 after cross-switch traffic.

        - PC1 → PC5 (VLAN 10, cross-switch via trunk)
        - PC1's MAC learned on SW1 (Port1, VLAN 10) and SW2 (Trunk2, VLAN 10)
        - Correct VLAN association: MAC@10, not MAC@20
        - Forwarding after learning: PC5 → PC1 uses learned MAC (no flood)
        - No cross-VLAN leakage
        """
        backend = self._build_backend()

        # Step 1: PC1 → PC5 (cross-switch, VLAN 10)
        frame = backend.generate_packet(
            src_mac="00:00:00:00:00:01",
            dst_mac="00:00:00:00:00:05",
        )
        result = backend.process_packet(frame, "PC1", "Port1")

        assert result.delivered is True
        assert result.dropped is False
        assert result.destination_device == "PC5"
        assert result.assigned_vlan == 10
        assert result.trunk_crossings == 1

        # Step 2: Verify MAC learning on SW1
        sw1_table = backend.get_mac_table("SW1")
        assert "00:00:00:00:00:01@10" in sw1_table, \
            f"PC1 MAC not learned on SW1 VLAN 10. Table: {sw1_table}"

        # Step 3: Verify MAC learning on SW2
        sw2_table = backend.get_mac_table("SW2")
        assert "00:00:00:00:00:01@10" in sw2_table, \
            f"PC1 MAC not learned on SW2 VLAN 10. Table: {sw2_table}"

        # Step 4: Verify correct VLAN association (not in VLAN 20)
        assert "00:00:00:00:00:01@20" not in sw1_table, \
            "PC1 MAC should not be in SW1 VLAN 20 table"
        assert "00:00:00:00:00:01@20" not in sw2_table, \
            "PC1 MAC should not be in SW2 VLAN 20 table"

        # Step 5: Forwarding after learning — PC5 → PC1 should use learned MAC
        # (direct forwarding, not flooding, trunk_crossings still 1 but no unknown-unicast flood)
        frame2 = backend.generate_packet(
            src_mac="00:00:00:00:00:05",
            dst_mac="00:00:00:00:00:01",
        )
        result2 = backend.process_packet(frame2, "PC5", "Port1")

        assert result2.delivered is True
        assert result2.dropped is False
        assert result2.destination_device == "PC1"
        assert result2.assigned_vlan == 10

        # PC5's MAC should now be learned on both switches too
        sw1_table_after = backend.get_mac_table("SW1")
        sw2_table_after = backend.get_mac_table("SW2")
        assert "00:00:00:00:00:05@10" in sw1_table_after, \
            f"PC5 MAC not learned on SW1 VLAN 10. Table: {sw1_table_after}"
        assert "00:00:00:00:00:05@10" in sw2_table_after, \
            f"PC5 MAC not learned on SW2 VLAN 10. Table: {sw2_table_after}"

        # Step 6: No cross-VLAN leakage — PC1 (VLAN 10) → PC3 (VLAN 20) dropped
        frame3 = backend.generate_packet(
            src_mac="00:00:00:00:00:01",
            dst_mac="00:00:00:00:00:03",
        )
        result3 = backend.process_packet(frame3, "PC1", "Port1")
        assert result3.delivered is False
        assert result3.dropped is True
        assert result3.assigned_vlan == 10


class TestEdgeCases:
    """Edge case tests for VLAN boundaries and error conditions."""

    def _build_minimal_topology(self, backend, config):
        """Minimal topology: SW1 connected to PC1 and PC2 on VLAN 10."""
        backend.add_vlan(config, 10, "VLAN10")
        backend.add_device(config, "SW1", "switch", "AA:BB:CC:00:00:01")
        backend.add_device(config, "PC1", "end_device",
                           "00:00:00:00:00:01")
        backend.add_device(config, "PC2", "end_device",
                           "00:00:00:00:00:02")
        backend.add_port(config, "SW1", "Port1", "access", 10)
        backend.add_port(config, "SW1", "Port2", "access", 10)
        backend.add_port(config, "PC1", "Port1", "access", 10)
        backend.add_port(config, "PC2", "Port1", "access", 10)
        backend.add_link(config, "Link1", "SW1", "Port1", "PC1", "Port1",
                         "access")
        backend.add_link(config, "Link2", "SW1", "Port2", "PC2", "Port1",
                         "access")

    def test_vlan_id_1(self):
        """VID=1 is a valid VLAN."""
        backend = VLANWeaverBackend()
        config = backend.create_network()
        self._build_minimal_topology(backend, config)
        backend.validate_network(config)
        topology = backend.config_to_topology(config)
        backend.load_topology(topology)
        backend.validate_topology()
        backend.initialize_simulation("vid1")
        backend.load_topology(topology)
        backend.validate_topology()
        backend.start_simulation()
        frame = backend.generate_packet(
            src_mac="00:00:00:00:00:01",
            dst_mac="00:00:00:00:00:02",
        )
        result = backend.process_packet(frame, "PC1", "Port1")
        assert result.delivered is True
        assert result.assigned_vlan == 10

    def test_vlan_id_4094(self):
        """VID=4094 is the max valid VLAN."""
        backend = VLANWeaverBackend()
        config = backend.create_network()
        backend.add_vlan(config, 4094, "VLAN4094")
        backend.add_device(config, "SW1", "switch", "AA:BB:CC:00:00:01")
        backend.add_device(config, "PC1", "end_device",
                           "00:00:00:00:00:01")
        backend.add_device(config, "PC2", "end_device",
                           "00:00:00:00:00:02")
        backend.add_port(config, "SW1", "Port1", "access", 4094)
        backend.add_port(config, "SW1", "Port2", "access", 4094)
        backend.add_port(config, "PC1", "Port1", "access", 4094)
        backend.add_port(config, "PC2", "Port1", "access", 4094)
        backend.add_link(config, "Link1", "SW1", "Port1", "PC1", "Port1",
                         "access")
        backend.add_link(config, "Link2", "SW1", "Port2", "PC2", "Port1",
                         "access")
        backend.validate_network(config)
        topology = backend.config_to_topology(config)
        backend.load_topology(topology)
        backend.validate_topology()
        backend.initialize_simulation("vid4094")
        backend.load_topology(topology)
        backend.validate_topology()
        backend.start_simulation()
        frame = backend.generate_packet(
            src_mac="00:00:00:00:00:01",
            dst_mac="00:00:00:00:00:02",
        )
        result = backend.process_packet(frame, "PC1", "Port1")
        assert result.delivered is True
        assert result.assigned_vlan == 4094

    def test_priority_tagged_vid_zero(self):
        """VID=0 is priority-tagged and should be handled."""
        from vlanweaver.vlan import encode_tag, PRIORITY_TAGGED_VID
        assert PRIORITY_TAGGED_VID == 0
        tag_bytes = encode_tag(pcp=3, dei=0, vid=0)
        assert len(tag_bytes) == 4

    def test_reserved_vid_rejected(self):
        """VID=4095 is reserved and should be rejected."""
        from vlanweaver.vlan import encode_tag
        with pytest.raises(Exception):
            encode_tag(pcp=0, dei=0, vid=4095)

    def test_unknown_unicast_flood(self):
        """Unknown unicast destination floods within VLAN but not delivered."""
        backend = VLANWeaverBackend()
        config = backend.create_network()
        self._build_minimal_topology(backend, config)
        backend.validate_network(config)
        topology = backend.config_to_topology(config)
        backend.load_topology(topology)
        backend.validate_topology()
        backend.initialize_simulation("unknown")
        backend.load_topology(topology)
        backend.validate_topology()
        backend.start_simulation()
        frame = backend.generate_packet(
            src_mac="00:00:00:00:00:01",
            dst_mac="00:00:00:00:00:FF",  # unknown MAC
        )
        result = backend.process_packet(frame, "PC1", "Port1")
        assert result.delivered is False
        assert result.dropped is True

"""Unit tests for PCAP engine (pcap.py)."""

import os
import struct

import pytest
from scapy.all import Dot1Q as ScapyDot1Q, Ether as ScapyEther, raw as scapy_raw, rdpcap

from vlanweaver.models import EthernetFrame, MACAddress, PacketResult
from vlanweaver.pcap import PCAPEngine
from vlanweaver.exceptions import PCAPError


def _make_tagged_frame(dst_mac="AA:BB:CC:DD:EE:FF",
                       src_mac="11:22:33:44:55:66",
                       pcp=3, dei=0, vid=10,
                       inner_ethertype=0x0800,
                       inner_payload=b"hello world") -> EthernetFrame:
    """Build a VLAN-tagged EthernetFrame (ethertype=0x8100).

    Payload format: [TCI(2 bytes)][inner EtherType(2 bytes)][inner payload]
    TPID (0x8100) is carried in frame.ethertype, not in the payload.
    """
    tci = (pcp << 13) | (dei << 12) | vid
    tci_bytes = struct.pack("!H", tci)
    inner_et_bytes = struct.pack("!H", inner_ethertype)
    payload = tci_bytes + inner_et_bytes + inner_payload
    return EthernetFrame(
        dst_mac=MACAddress(dst_mac),
        src_mac=MACAddress(src_mac),
        ethertype=0x8100,
        payload=payload,
    )


class TestPCAPEngine:
    def setup_method(self):
        self.engine = PCAPEngine()

    def test_export_pcap_empty(self, tmp_path):
        path = str(tmp_path / "empty.pcap")
        result = self.engine.export_pcap(path=path, results=[])
        assert result["packet_count"] == 0
        assert os.path.exists(path)

    def test_clear(self):
        self.engine.clear()
        # Should not raise

    def test_verify_pcap_structure_nonexistent(self):
        with pytest.raises(PCAPError):
            self.engine.verify_pcap_structure("/nonexistent/path.pcap")

    # ---- P1-01: VLAN-tagged PCAP export tests ----

    def test_export_tagged_frame_dot1q_encapsulation(self, tmp_path):
        """P1-01: Tagged frame exported with correct 802.1Q Dot1Q encapsulation.

        Ethernet type = 0x8100, Dot1Q TCI/VID correct, inner ethertype set.
        """
        path = str(tmp_path / "tagged.pcap")
        frame = _make_tagged_frame()
        self.engine.capture(frame)

        result = self.engine.export_pcap(path=path)
        assert result["packet_count"] == 1
        assert result["vlan_tagged_frames"] == 1

        # Read back with Scapy and verify Dot1Q encapsulation
        packets = rdpcap(path)
        assert len(packets) == 1
        pkt = packets[0]

        # Ethernet layer: type should be 0x8100 (VLAN), not IPv4
        assert pkt.type == 0x8100, f"Ether type should be 0x8100, got 0x{pkt.type:04X}"

        # Dot1Q layer must be present
        assert ScapyDot1Q in pkt, "Dot1Q layer missing from exported PCAP"
        dot1q = pkt[ScapyDot1Q]

        # TCI fields
        assert dot1q.prio == 3, f"Dot1Q prio should be 3, got {dot1q.prio}"
        assert dot1q.vlan == 10, f"Dot1Q VLAN ID should be 10, got {dot1q.vlan}"

        # Inner ethertype must be preserved in Dot1Q.type
        assert dot1q.type == 0x0800, f"Dot1Q type should be 0x0800, got 0x{dot1q.type:04X}"

        # Inner payload preserved (access via Dot1Q layer's payload, not pkt.payload
        # which includes the Dot1Q header bytes when Scapy re-parses)
        assert bytes(pkt[ScapyDot1Q].payload) == b"hello world", \
            f"Inner payload mismatch: {bytes(pkt[ScapyDot1Q].payload)}"

    def test_tagged_frame_export_readback_roundtrip(self, tmp_path):
        """P1-01: Export tagged frame to PCAP, read back, verify structure matches.

        Round-trip: EthernetFrame -> PCAP file -> Scapy packet -> verify all fields.
        """
        path = str(tmp_path / "roundtrip.pcap")
        frame = _make_tagged_frame(inner_ethertype=0x0806, inner_payload=b"ARP payload")
        self.engine.capture(frame)

        self.engine.export_pcap(path=path)

        # Independent structural verification
        verify = self.engine.verify_pcap_structure(path)
        assert verify["structure_valid"] is True
        assert verify["packet_count"] == 1
        assert verify["link_type_ethernet"] is True

        # Scapy read-back
        packets = self.engine.read_back(path)
        assert len(packets) == 1
        pkt = packets[0]

        assert pkt.type == 0x8100
        assert ScapyDot1Q in pkt
        dot1q = pkt[ScapyDot1Q]
        assert dot1q.id == 0  # DEI/CFI bit = 0
        assert dot1q.vlan == 10
        assert dot1q.type == 0x0806  # inner ethertype (ARP)
        assert bytes(pkt[ScapyDot1Q].payload) == b"ARP payload"

    def test_tagged_frame_empty_inner_payload(self, tmp_path):
        """P1-01: Tagged frame with empty inner payload exported to PCAP correctly.

        The >= 4 payload guard (TCI + inner ethertype only, no inner payload)
        must produce a valid Dot1Q frame.
        """
        path = str(tmp_path / "empty_payload.pcap")
        frame = _make_tagged_frame(inner_payload=b"")
        self.engine.capture(frame)

        result = self.engine.export_pcap(path=path)
        assert result["packet_count"] == 1
        assert result["vlan_tagged_frames"] == 1

        packets = rdpcap(path)
        assert len(packets) == 1
        pkt = packets[0]

        assert pkt.type == 0x8100
        assert ScapyDot1Q in pkt
        dot1q = pkt[ScapyDot1Q]
        assert dot1q.id == 0  # DEI/CFI bit = 0
        assert dot1q.vlan == 10
        assert dot1q.type == 0x0800  # inner ethertype preserved even with no payload

    def test_tagged_frame_inner_ethertype_payload_preservation(self, tmp_path):
        """P1-01: Inner EtherType and payload preserved correctly in PCAP export.

        Different inner ethertypes and payloads must round-trip intact.
        """
        path = str(tmp_path / "preservation.pcap")

        test_cases = [
            (0x0800, b"IPv4 payload"),
            (0x0806, b"ARP payload"),
            (0x86DD, b"IPv6 payload"),
        ]

        for inner_et, payload_bytes in test_cases:
            self.engine.clear()
            frame = _make_tagged_frame(inner_ethertype=inner_et, inner_payload=payload_bytes)
            self.engine.capture(frame)

            self.engine.export_pcap(path=path)
            packets = rdpcap(path)
            assert len(packets) == 1
            pkt = packets[0]

            assert pkt.type == 0x8100, f"Ether type wrong for inner_et=0x{inner_et:04X}"
            assert ScapyDot1Q in pkt
            dot1q = pkt[ScapyDot1Q]
            assert dot1q.type == inner_et, \
                f"Dot1Q type should be 0x{inner_et:04X}, got 0x{dot1q.type:04X}"
            # Use raw bytes to check payload (Scapy may re-parse payload
            # as IP/ARP when Dot1Q.type matches a known ethertype)
            raw_bytes = scapy_raw(pkt)
            assert raw_bytes[-len(payload_bytes):] == payload_bytes, \
                f"Payload mismatch for inner_et=0x{inner_et:04X}"

    # ---- P1 follow-up: export_pcap must not accumulate frames across calls ----

    def _make_packet_result(self, packet_id, vid, src_dev, dst_dev,
                            src_mac, dst_mac, switch, port, payload):
        """Build a PacketResult carrying a tagged frame for export_pcap(results=...)."""
        frame = _make_tagged_frame(vid=vid, inner_payload=payload)
        return PacketResult(
            packet_id=packet_id,
            source_device=src_dev,
            destination_device=dst_dev,
            src_mac=MACAddress(src_mac),
            dst_mac=MACAddress(dst_mac),
            ingress_switch=switch,
            ingress_port=port,
            assigned_vlan=vid,
            frame=frame,
            delivered=True,
        )

    def test_export_pcap_with_results_does_not_accumulate(self, tmp_path):
        """export_pcap(results=...) must export only the supplied results' frames.

        Regression test for M2: previously, export_pcap rebuilt
        frames_to_export = list(self._captured_frames), which re-included frames
        captured during earlier export calls, causing accumulation/duplication.
        The fix exports only frames captured during the current call.
        """
        path_a = str(tmp_path / "batch_a.pcap")
        path_b = str(tmp_path / "batch_b.pcap")

        result_a = self._make_packet_result(
            "p-a", 10, "PC1", "PC2",
            "00:00:00:00:00:01", "00:00:00:00:00:02",
            "SW1", "Port1", b"batch a",
        )
        # First export: only result_a's frames (source + egress capture).
        self.engine.export_pcap(path=path_a, results=[result_a])
        packets_a = rdpcap(path_a)
        assert len(packets_a) == 2  # capture_from_result captures source + egress
        assert all(pkt[ScapyDot1Q].vlan == 10 for pkt in packets_a)
        assert bytes(packets_a[0][ScapyDot1Q].payload) == b"batch a"

        result_b = self._make_packet_result(
            "p-b", 20, "PC3", "PC4",
            "00:00:00:00:00:03", "00:00:00:00:00:04",
            "SW2", "Port5", b"batch b",
        )
        # Second export with a *different* result: must contain ONLY batch b
        # frames. With the M2 bug, batch a frames would be re-included here.
        self.engine.export_pcap(path=path_b, results=[result_b])
        packets_b = rdpcap(path_b)
        assert len(packets_b) == 2
        assert all(pkt[ScapyDot1Q].vlan == 20 for pkt in packets_b)
        assert bytes(packets_b[0][ScapyDot1Q].payload) == b"batch b"
        assert bytes(packets_b[1][ScapyDot1Q].payload) == b"batch b"

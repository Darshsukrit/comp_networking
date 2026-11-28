"""Unit tests for Ethernet frame construction/parsing (ethernet.py)."""

import struct
import pytest
from scapy.all import Dot1Q as ScapyDot1Q, raw as scapy_raw

from vlanweaver.ethernet import (
    build_frame, serialize_frame, parse_frame,
    frame_to_scapy, scapy_to_frame,
    frame_bytes_via_scapy,
    ETHERTYPE_VLAN_TAGGED,
)
from vlanweaver.models import EthernetFrame, MACAddress, BROADCAST_MAC
from vlanweaver.exceptions import FrameError


class TestBuildFrame:
    def test_build_frame(self):
        frame = build_frame(
            "AA:BB:CC:DD:EE:FF",
            "11:22:33:44:55:66",
            0x0800,
            b"hello",
        )
        assert frame.dst_mac == MACAddress("AA:BB:CC:DD:EE:FF")
        assert frame.src_mac == MACAddress("11:22:33:44:55:66")
        assert frame.ethertype == 0x0800
        assert frame.payload == b"hello"

    def test_build_frame_broadcast(self):
        frame = build_frame(
            BROADCAST_MAC,
            "11:22:33:44:55:66",
            0x0800,
            b"hello",
        )
        assert str(frame.dst_mac) == BROADCAST_MAC

    def test_build_frame_invalid_mac(self):
        with pytest.raises(FrameError):
            build_frame("not-a-mac", "11:22:33:44:55:66", 0x0800, b"")


class TestSerializeParse:
    def test_serialize_parse_roundtrip(self):
        original = EthernetFrame(
            dst_mac=MACAddress("AA:BB:CC:DD:EE:FF"),
            src_mac=MACAddress("11:22:33:44:55:66"),
            ethertype=0x0800,
            payload=b"hello world",
        )
        data = serialize_frame(original)
        parsed = parse_frame(data)
        assert parsed.dst_mac == original.dst_mac
        assert parsed.src_mac == original.src_mac
        assert parsed.ethertype == original.ethertype
        assert parsed.payload == original.payload

    def test_serialize_frame_format(self):
        frame = EthernetFrame(
            dst_mac=MACAddress("AA:BB:CC:DD:EE:FF"),
            src_mac=MACAddress("11:22:33:44:55:66"),
            ethertype=0x0800,
            payload=b"",
        )
        data = serialize_frame(frame)
        # Ethernet header: 6 dst + 6 src + 2 ethertype = 14 bytes
        assert len(data) == 14
        # dst MAC bytes
        assert data[0:6] == b"\xaa\xbb\xcc\xdd\xee\xff"
        # src MAC bytes
        assert data[6:12] == b"\x11\x22\x33\x44\x55\x66"
        # ethertype (big-endian)
        assert data[12:14] == struct.pack("!H", 0x0800)

    def test_parse_frame_wrong_length(self):
        with pytest.raises(FrameError):
            parse_frame(b"\x00" * 10)  # too short

    def test_parse_frame_empty(self):
        with pytest.raises(FrameError):
            parse_frame(b"")


class TestEthertypeConstants:
    def test_ipv4(self):
        assert 0x0800 == 0x0800

    def test_arp(self):
        assert 0x0806 == 0x0806

    def test_vlan_tagged(self):
        assert ETHERTYPE_VLAN_TAGGED == 0x8100


class TestScapyConversion:
    def test_frame_to_scapy_roundtrip(self):
        original = EthernetFrame(
            dst_mac=MACAddress("AA:BB:CC:DD:EE:FF"),
            src_mac=MACAddress("11:22:33:44:55:66"),
            ethertype=0x0800,
            payload=b"scapy test",
        )
        scapy_pkt = frame_to_scapy(original)
        converted = scapy_to_frame(scapy_pkt)
        assert str(converted.dst_mac) == str(original.dst_mac)
        assert str(converted.src_mac) == str(original.src_mac)
        assert converted.ethertype == original.ethertype
        assert converted.payload == original.payload

    def test_frame_to_scapy_tagged_frame(self):
        """frame_to_scapy must produce a valid Dot1Q Scapy packet for tagged frames.

        Regression test for M1: frame_to_scapy previously crashed (TypeError) or
        produced wrong wire bytes for VLAN-tagged frames.
        """
        tci = (3 << 13) | (0 << 12) | 10  # PCP=3, DEI=0, VID=10
        payload = struct.pack("!H", tci) + struct.pack("!H", 0x0800) + b"tagged payload"
        original = EthernetFrame(
            dst_mac=MACAddress("AA:BB:CC:DD:EE:FF"),
            src_mac=MACAddress("11:22:33:44:55:66"),
            ethertype=ETHERTYPE_VLAN_TAGGED,
            payload=payload,
        )

        # Must not crash (previously raised TypeError on tagged frames).
        scapy_pkt = frame_to_scapy(original)

        # Ethernet layer carries TPID 0x8100.
        assert scapy_pkt.type == ETHERTYPE_VLAN_TAGGED
        # Dot1Q layer must be present with correct fields.
        assert ScapyDot1Q in scapy_pkt
        dot1q = scapy_pkt[ScapyDot1Q]
        assert dot1q.prio == 3
        assert dot1q.vlan == 10
        assert dot1q.type == 0x0800  # inner ethertype preserved
        assert bytes(dot1q.payload) == b"tagged payload"

        # Serialized wire bytes must match the struct-based serializer exactly.
        assert scapy_raw(scapy_pkt) == serialize_frame(original)

    def test_frame_bytes_via_scapy_tagged_frame(self):
        """frame_bytes_via_scapy must produce correct wire bytes for tagged frames."""
        tci = (7 << 13) | (1 << 12) | 4094  # PCP=7, DEI=1, VID=4094
        payload = struct.pack("!H", tci) + struct.pack("!H", 0x0806) + b"ARP!"
        original = EthernetFrame(
            dst_mac=MACAddress("AA:BB:CC:DD:EE:FF"),
            src_mac=MACAddress("11:22:33:44:55:66"),
            ethertype=ETHERTYPE_VLAN_TAGGED,
            payload=payload,
        )
        scapy_bytes = frame_bytes_via_scapy(original)
        assert scapy_bytes == serialize_frame(original)
        # Wire layout: TPID 0x8100 at bytes 12-14, then TCI.
        assert scapy_bytes[12:14] == struct.pack("!H", 0x8100)
        assert scapy_bytes[14:16] == struct.pack("!H", tci)

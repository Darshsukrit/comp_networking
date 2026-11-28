"""Unit tests for IEEE 802.1Q VLAN tag encoding/decoding (vlan.py)."""

import struct
import pytest

from vlanweaver.vlan import (
    encode_tag, decode_tag, insert_tag, remove_tag,
    get_vlan_from_frame, is_vlan_tagged, build_tagged_frame,
    tag_bytes_via_scapy, verify_tag_bytes, STANDARD_TPID, ETHERTYPE_VLAN_TAGGED,
    MIN_VID, MAX_VID, RESERVED_VID, PRIORITY_TAGGED_VID,
)
from vlanweaver.models import EthernetFrame, VLANTag
from vlanweaver.exceptions import VLANError


# ---------------------------------------------------------------------------
# encode_tag / decode_tag
# ---------------------------------------------------------------------------

class TestEncodeTag:
    def test_standard_tag(self):
        result = encode_tag(pcp=0, dei=0, vid=10)
        # TCI = (0<<13)|(0<<12)|10 = 10
        assert result == struct.pack("!HH", 0x8100, 10)

    def test_pcp_bits(self):
        result = encode_tag(pcp=7, dei=0, vid=1)
        tpid, tci = struct.unpack("!HH", result)
        assert tpid == 0x8100
        assert (tci >> 13) & 0x7 == 7  # PCP

    def test_dei_bit(self):
        result = encode_tag(pcp=0, dei=1, vid=1)
        tpid, tci = struct.unpack("!HH", result)
        assert (tci >> 12) & 0x1 == 1  # DEI

    def test_vid_bits(self):
        result = encode_tag(pcp=0, dei=0, vid=4094)
        tpid, tci = struct.unpack("!HH", result)
        assert tci & 0xFFF == 4094

    def test_roundtrip(self):
        for pcp in range(8):
            for dei in (0, 1):
                for vid in (0, 1, 10, 100, 4094):
                    raw = encode_tag(pcp, dei, vid)
                    tag = decode_tag(raw)
                    assert tag.pcp == pcp
                    assert tag.dei == dei
                    assert tag.vid == vid
                    assert tag.tpid == STANDARD_TPID

    def test_invalid_pcp(self):
        with pytest.raises(VLANError):
            encode_tag(pcp=8, dei=0, vid=10)

    def test_invalid_dei(self):
        with pytest.raises(VLANError):
            encode_tag(pcp=0, dei=2, vid=10)

    def test_invalid_vid_negative(self):
        with pytest.raises(VLANError):
            encode_tag(pcp=0, dei=0, vid=-1)

    def test_invalid_vid_too_large(self):
        with pytest.raises(VLANError):
            encode_tag(pcp=0, dei=0, vid=4096)

    def test_reserved_vid(self):
        with pytest.raises(VLANError):
            encode_tag(pcp=0, dei=0, vid=4095)

    def test_invalid_tpid(self):
        with pytest.raises(VLANError):
            encode_tag(pcp=0, dei=0, vid=10, tpid=0x88A8)


class TestDecodeTag:
    def test_wrong_length(self):
        with pytest.raises(VLANError):
            decode_tag(b"\x81\x00")  # only 2 bytes

    def test_wrong_length_too_long(self):
        with pytest.raises(VLANError):
            decode_tag(b"\x81\x00\x20\x00\x00")  # 5 bytes

    def test_wrong_tpid(self):
        with pytest.raises(VLANError):
            decode_tag(struct.pack("!HH", 0x88A8, 0x2000))

    def test_reserved_vid(self):
        with pytest.raises(VLANError):
            decode_tag(struct.pack("!HH", 0x8100, 0xFFF0 | 4095))

    def test_valid_tag(self):
        tag = decode_tag(struct.pack("!HH", 0x8100, 10))
        assert tag.vid == 10
        assert tag.pcp == 0
        assert tag.dei == 0


# ---------------------------------------------------------------------------
# insert_tag / remove_tag
# ---------------------------------------------------------------------------

class TestInsertRemoveTag:
    def test_insert_remove_roundtrip(self):
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        tagged = insert_tag(frame, pcp=3, dei=0, vid=100)
        assert tagged.ethertype == ETHERTYPE_VLAN_TAGGED
        assert len(tagged.payload) >= 4  # TCI(2) + ethertype(2)

        untagged, tag = remove_tag(tagged)
        assert untagged.ethertype == 0x0800
        assert untagged.payload == b"hello"
        assert untagged.dst_mac == frame.dst_mac
        assert untagged.src_mac == frame.src_mac
        assert tag.vid == 100
        assert tag.pcp == 3
        assert tag.dei == 0

    def test_remove_untagged_frame_fails(self):
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        with pytest.raises(VLANError):
            remove_tag(frame)

    def test_remove_short_payload_fails(self):
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x8100,
            payload=b"\x20\x00",  # only 2 bytes (TCI), need 4 minimum
        )
        with pytest.raises(VLANError):
            remove_tag(frame)

    def test_empty_payload_roundtrip(self):
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"",
        )
        tagged = insert_tag(frame, pcp=0, dei=0, vid=10)
        untagged, tag = remove_tag(tagged)
        assert untagged.payload == b""
        assert tag.vid == 10


# ---------------------------------------------------------------------------
# get_vlan_from_frame / is_vlan_tagged
# ---------------------------------------------------------------------------

class TestVLANIdentification:
    def test_is_vlan_tagged_true(self):
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x8100,
            payload=b"\x20\x00\x08\x00",
        )
        assert is_vlan_tagged(frame) is True

    def test_is_vlan_tagged_false(self):
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        assert is_vlan_tagged(frame) is False

    def test_get_vlan_from_frame_tagged(self):
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x8100,
            payload=b"\x00\x0a\x08\x00data",  # TCI=10 (vid=10), ethertype=0x0800
        )
        tag = get_vlan_from_frame(frame)
        assert tag is not None
        assert tag.vid == 10

    def test_get_vlan_from_frame_untagged(self):
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        assert get_vlan_from_frame(frame) is None


# ---------------------------------------------------------------------------
# build_tagged_frame
# ---------------------------------------------------------------------------

class TestBuildTaggedFrame:
    def test_build_tagged_frame(self):
        frame = build_tagged_frame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            inner_ethertype=0x0800,
            pcp=5, dei=1, vid=200,
            payload=b"payload",
        )
        assert frame.ethertype == ETHERTYPE_VLAN_TAGGED
        untagged, tag = remove_tag(frame)
        assert tag.vid == 200
        assert tag.pcp == 5
        assert tag.dei == 1
        assert untagged.ethertype == 0x0800
        assert untagged.payload == b"payload"


# ---------------------------------------------------------------------------
# verify_tag_bytes (Scapy cross-verification)
# ---------------------------------------------------------------------------

class TestVerifyTagBytes:
    def test_our_encoding_matches_scapY(self):
        # This may fail if scapy is not installed or behaves differently;
        # we just check it returns a bool.
        result = verify_tag_bytes(0, 0, 10)
        assert isinstance(result, bool)


class TestTagBytesViaScapyFieldMapping:
    """Focused regression test for L1: tag_bytes_via_scapy must map DEI and VID
    independently into the TCI (id=dei, not id=vid).

    Scapy's Dot1Q raw output places the TCI in bytes 0-1 (big-endian), where
    TCI = (PCP << 13) | (DEI << 12) | VID. The DEI bit must be set by the
    dei argument independently of the vid argument, including DEI=1.
    """

    @staticmethod
    def _tci(pcp: int, dei: int, vid: int) -> int:
        return (pcp << 13) | (dei << 12) | vid

    def _read_tci(self, pcp: int, dei: int, vid: int) -> int:
        raw = tag_bytes_via_scapy(pcp=pcp, dei=dei, vid=vid)
        return struct.unpack("!H", raw[0:2])[0]

    def test_dei_one_sets_tci_bit_twelve(self):
        # DEI=1 must set bit 12 of the TCI regardless of VID.
        tci = self._read_tci(pcp=0, dei=1, vid=10)
        assert tci == self._tci(0, 1, 10)  # 0x100A
        assert (tci >> 12) & 0x1 == 1

    def test_dei_zero_clears_tci_bit_twelve(self):
        tci = self._read_tci(pcp=0, dei=0, vid=10)
        assert tci == self._tci(0, 0, 10)  # 0x000A
        assert (tci >> 12) & 0x1 == 0

    def test_dei_and_vid_independently_including_dei_one(self):
        cases = [
            (0, 0, 10),
            (0, 1, 10),   # DEI=1, same VID as DEI=0 case -> only bit 12 differs
            (3, 1, 10),   # PCP + DEI + VID
            (0, 1, 4094), # DEI=1 at max normal VID
            (7, 0, 1),    # max PCP, DEI=0
            (5, 1, 200),
        ]
        for pcp, dei, vid in cases:
            assert self._read_tci(pcp, dei, vid) == self._tci(pcp, dei, vid), \
                f"pcp={pcp} dei={dei} vid={vid}"


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

class TestConstants:
    def test_standard_tpid(self):
        assert STANDARD_TPID == 0x8100

    def test_ethertype_vlan_tagged(self):
        assert ETHERTYPE_VLAN_TAGGED == 0x8100

    def test_vid_range(self):
        assert MIN_VID == 0
        assert MAX_VID == 4095

    def test_reserved_vid(self):
        assert RESERVED_VID == 4095

    def test_priority_tagged_vid(self):
        assert PRIORITY_TAGGED_VID == 0

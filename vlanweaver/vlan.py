"""IEEE 802.1Q VLAN Engine.

Implements the 4-byte VLAN tag (TPID, PCP, DEI, VID) with encoding, decoding,
insertion, and removal. All binary representation is verified byte-by-byte.

Tag structure:
    TPID: 16 bits (standard 0x8100)
    TCI:  16 bits = (PCP << 13) | (DEI << 12) | VID
        PCP: 3 bits (0-7)
        DEI: 1 bit (0 or 1)
        VID: 12 bits (0-4094 for normal VLANs; 0 = priority-tagged;
         4095 = reserved, not a normal VLAN)

Scapy is used for cross-verification only; the actual encoding/decoding
logic is implemented with struct and remains under our control.
"""

from __future__ import annotations

import struct
from typing import Optional

from scapy.all import Dot1Q as ScapyDot1Q, raw as scapy_raw

from .exceptions import VLANError
from .models import VLANTag, EthernetFrame


STANDARD_TPID = 0x8100
MIN_VID = 0
MAX_VID = 4095
RESERVED_VID = 4095
PRIORITY_TAGGED_VID = 0
ETHERTYPE_VLAN_TAGGED = 0x8100


# ---------------------------------------------------------------------------
# Tag encoding / decoding
# ---------------------------------------------------------------------------

def encode_tag(pcp: int, dei: int, vid: int, tpid: int = STANDARD_TPID) -> bytes:
    """Encode a 4-byte 802.1Q VLAN tag.

    Args:
        pcp: Priority Code Point (0-7).
        dei: Drop Eligible Indicator (0 or 1).
        vid: VLAN Identifier (0-4094; 0=priority-tagged, 4095=reserved).
        tpid: Tag Protocol Identifier (default 0x8100).

    Returns:
        4-byte tag: [TPID_hi, TPID_lo, TCI_hi, TCI_lo]

    Raises:
        VLANError: If any field is out of range or TPID is not 0x8100.
    """
    _validate_tag_fields(pcp, dei, vid, tpid)
    tci = (pcp << 13) | (dei << 12) | vid
    return struct.pack("!HH", tpid, tci)


def decode_tag(data: bytes) -> VLANTag:
    """Decode a 4-byte 802.1Q VLAN tag from raw bytes.

    Args:
        data: Exactly 4 bytes representing the tag.

    Returns:
        A validated VLANTag.

    Raises:
        VLANError: If data is not 4 bytes, TPID is not 0x8100, or fields invalid.
    """
    if len(data) != 4:
        raise VLANError(f"VLAN tag must be exactly 4 bytes, got {len(data)}")
    tpid, tci = struct.unpack("!HH", data)
    pcp = (tci >> 13) & 0x7
    dei = (tci >> 12) & 0x1
    vid = tci & 0xFFF
    return VLANTag(tpid=tpid, pcp=pcp, dei=dei, vid=vid)


def _validate_tag_fields(pcp: int, dei: int, vid: int, tpid: int) -> None:
    if tpid != STANDARD_TPID:
        raise VLANError(f"Unsupported TPID: 0x{tpid:04X} (only 0x8100 supported)")
    if not (0 <= pcp <= 7):
        raise VLANError(f"Invalid PCP: {pcp} (must be 0-7)")
    if dei not in (0, 1):
        raise VLANError(f"Invalid DEI: {dei} (must be 0 or 1)")
    if not (0 <= vid <= MAX_VID):
        raise VLANError(f"Invalid VID: {vid} (must be 0-{MAX_VID})")
    if vid == RESERVED_VID:
        raise VLANError(f"Reserved VID {RESERVED_VID} cannot be used as a normal VLAN")


# ---------------------------------------------------------------------------
# Tag insertion and removal on Ethernet frames
# ---------------------------------------------------------------------------

def insert_tag(frame: EthernetFrame, pcp: int, dei: int, vid: int,
               tpid: int = STANDARD_TPID) -> EthernetFrame:
    """Insert a VLAN tag into an EthernetFrame.

    The tag is inserted between the source MAC and the EtherType.
    The original EtherType is moved to after the tag (it becomes the
    EtherType inside the tagged frame, typically 0x0800 IPv4).

    The frame's ethertype field is set to 0x8100 (VLAN-tagged) and the
    original ethertype is prepended to the payload.

    Args:
        frame: The EthernetFrame to tag.
        pcp, dei, vid: VLAN tag fields.
        tpid: TPID (default 0x8100).

    Returns:
        A new EthernetFrame with the VLAN tag inserted.

    Raises:
        VLANError: If tag fields are invalid.
    """
    _validate_tag_fields(pcp, dei, vid, tpid)

    tag_bytes = encode_tag(pcp, dei, vid, tpid)
    original_ethertype = frame.ethertype

    # New frame payload: [TCI(2 bytes)][original EtherType(2 bytes)][original payload]
    # The TPID is carried in the frame's ethertype field (0x8100); only the TCI
    # needs to be stored in the payload.
    tci_bytes = tag_bytes[2:4]
    new_payload = tci_bytes + struct.pack("!H", original_ethertype) + frame.payload

    return EthernetFrame(
        dst_mac=frame.dst_mac,
        src_mac=frame.src_mac,
        ethertype=ETHERTYPE_VLAN_TAGGED,
        payload=new_payload,
    )


def remove_tag(frame: EthernetFrame) -> tuple[EthernetFrame, Optional[VLANTag]]:
    """Remove a VLAN tag from an EthernetFrame.

    Expects the frame's ethertype to be 0x8100 and the payload to start
    with a 4-byte VLAN tag followed by the original EtherType (2 bytes)
    and the actual payload.

    Args:
        frame: The tagged EthernetFrame.

    Returns:
        A tuple of (untagged_frame, vlan_tag).

    Raises:
        VLANError: If the frame is not VLAN-tagged or the tag is malformed.
    """
    if frame.ethertype != ETHERTYPE_VLAN_TAGGED:
        raise VLANError(
            f"Frame is not VLAN-tagged (ethertype=0x{frame.ethertype:04X})"
        )
    if len(frame.payload) < 4:
        raise VLANError(
            f"Tagged frame payload too short: {len(frame.payload)} bytes "
            f"(need at least 4: 2 TCI + 2 ethertype)"
        )

    # Payload format: [TCI(2 bytes)][original EtherType(2 bytes)][inner payload]
    # TPID is in the frame's ethertype field (0x8100).
    tci_bytes = frame.payload[0:2]
    tci = struct.unpack("!H", tci_bytes)[0]
    pcp = (tci >> 13) & 0x7
    dei = (tci >> 12) & 0x1
    vid = tci & 0xFFF
    vlan_tag = VLANTag(tpid=ETHERTYPE_VLAN_TAGGED, pcp=pcp, dei=dei, vid=vid)
    original_ethertype = struct.unpack("!H", frame.payload[2:4])[0]
    inner_payload = frame.payload[4:]

    untagged = EthernetFrame(
        dst_mac=frame.dst_mac,
        src_mac=frame.src_mac,
        ethertype=original_ethertype,
        payload=inner_payload,
    )
    return untagged, vlan_tag


# ---------------------------------------------------------------------------
# VLAN identification on frames
# ---------------------------------------------------------------------------

def get_vlan_from_frame(frame: EthernetFrame) -> Optional[VLANTag]:
    """Extract the VLAN tag from a VLAN-tagged EthernetFrame.

    Returns None if the frame is not VLAN-tagged.

    Payload format: [TCI(2 bytes)][original EtherType(2 bytes)][inner payload]
    TPID is carried in the frame's ethertype field (0x8100).
    """
    if frame.ethertype != ETHERTYPE_VLAN_TAGGED:
        return None
    if len(frame.payload) < 4:
        return None
    try:
        # Payload starts with 2-byte TCI
        tci = struct.unpack("!H", frame.payload[0:2])[0]
        pcp = (tci >> 13) & 0x7
        dei = (tci >> 12) & 0x1
        vid = tci & 0xFFF
        return VLANTag(tpid=ETHERTYPE_VLAN_TAGGED, pcp=pcp, dei=dei, vid=vid)
    except (struct.error, VLANError):
        return None


def is_vlan_tagged(frame: EthernetFrame) -> bool:
    """Return True if the frame carries an 802.1Q VLAN tag."""
    return frame.ethertype == ETHERTYPE_VLAN_TAGGED


# ---------------------------------------------------------------------------
# Tagged frame construction (access port egress)
# ---------------------------------------------------------------------------

def build_tagged_frame(
    dst_mac: str,
    src_mac: str,
    inner_ethertype: int,
    pcp: int,
    dei: int,
    vid: int,
    payload: bytes = b"",
    tpid: int = STANDARD_TPID,
) -> EthernetFrame:
    """Build a complete VLAN-tagged EthernetFrame from components.

    This creates a frame where the outer EtherType is 0x8100 and the tag
    is carried in the payload, followed by the original EtherType and
    inner payload — matching the format produced by insert_tag().

    Args:
        dst_mac: Destination MAC address string.
        src_mac: Source MAC address string.
        inner_ethertype: The EtherType carried after the tag (e.g. 0x0800).
        pcp, dei, vid: VLAN tag fields.
        payload: Inner payload bytes.
        tpid: TPID (default 0x8100).

    Returns:
        A VLAN-tagged EthernetFrame.
    """
    from .ethernet import build_frame

    inner_frame = build_frame(dst_mac, src_mac, inner_ethertype, payload)
    return insert_tag(inner_frame, pcp, dei, vid, tpid)


# ---------------------------------------------------------------------------
# Scapy cross-verification
# ---------------------------------------------------------------------------

def tag_bytes_via_scapy(pcp: int, dei: int, vid: int, tpid: int = STANDARD_TPID) -> bytes:
    """Encode a VLAN tag using Scapy for cross-verification."""
    # Scapy Dot1Q doesn't expose DEI directly in all versions; we set TCI manually
    tci = (pcp << 13) | (dei << 12) | vid
    dot1q_pkt = ScapyDot1Q(prio=pcp, dei=dei, vlan=vid)
    raw = scapy_raw(dot1q_pkt)
    # Scapy Dot1Q raw output is 4 bytes: TPID(2) + TCI(2)
    return raw[0:4]


def verify_tag_bytes(pcp: int, dei: int, vid: int) -> bool:
    """Cross-verify that our struct-based encoding matches Scapy's output."""
    our_bytes = encode_tag(pcp, dei, vid)
    scapy_bytes = tag_bytes_via_scapy(pcp, dei, vid)
    return our_bytes == scapy_bytes


__all__ = [
    "STANDARD_TPID",
    "MIN_VID",
    "MAX_VID",
    "RESERVED_VID",
    "PRIORITY_TAGGED_VID",
    "ETHERTYPE_VLAN_TAGGED",
    "encode_tag",
    "decode_tag",
    "insert_tag",
    "remove_tag",
    "get_vlan_from_frame",
    "is_vlan_tagged",
    "build_tagged_frame",
    "tag_bytes_via_scapy",
    "verify_tag_bytes",
]
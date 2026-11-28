"""Ethernet Frame Engine.

Implements raw Ethernet frame construction, parsing, serialization, and
binary representation using Scapy where appropriate and struct for explicit
binary packing/unpacking.

The simulator's forwarding and switching logic remains under our control —
Scapy is used only as a serialization aid, not as the forwarding engine.

FCS handling: This simulator does not generate or preserve a hardware FCS.
Ethernet frames are software-simulated representations. The trailing 4-byte
Frame Check Sequence is omitted. This is documented in the architecture.
"""

from __future__ import annotations

import struct
from typing import Optional

from scapy.all import Ether as ScapyEther, Dot1Q as ScapyDot1Q, raw as scapy_raw

from .exceptions import FrameError
from .models import (
    MACAddress,
    EthernetFrame,
    ETHERTYPE_VLAN_TAGGED,
)


# ---------------------------------------------------------------------------
# MAC address validation
# ---------------------------------------------------------------------------

def validate_mac(mac_str: str) -> MACAddress:
    """Validate and return a MACAddress from a string.

    Raises:
        FrameError: If the string is not a valid MAC address.
    """
    if not MACAddress.is_valid(mac_str):
        raise FrameError(f"Invalid MAC address: {mac_str}")
    return MACAddress(mac_str)


# ---------------------------------------------------------------------------
# EtherType validation
# ---------------------------------------------------------------------------

def validate_ethertype(value: int) -> int:
    """Validate an EtherType value.

    Raises:
        FrameError: If the value is outside 0x0000-0xFFFF.
    """
    if not isinstance(value, int) or not (0 <= value <= 0xFFFF):
        raise FrameError(f"Invalid EtherType: 0x{value:04X} (must be 0x0000-0xFFFF)")
    return value


# ---------------------------------------------------------------------------
# Frame construction
# ---------------------------------------------------------------------------

def build_frame(
    dst_mac: str,
    src_mac: str,
    ethertype: int,
    payload: bytes = b"",
) -> EthernetFrame:
    """Build an EthernetFrame from components.

    Args:
        dst_mac: Destination MAC address string.
        src_mac: Source MAC address string.
        ethertype: EtherType integer.
        payload: Frame payload bytes.

    Returns:
        A validated EthernetFrame.

    Raises:
        FrameError: If any component is invalid.
    """
    validate_mac(dst_mac)
    validate_mac(src_mac)
    validate_ethertype(ethertype)

    return EthernetFrame(
        dst_mac=MACAddress(dst_mac),
        src_mac=MACAddress(src_mac),
        ethertype=ethertype,
        payload=payload,
    )


# ---------------------------------------------------------------------------
# Serialization (struct-based binary packing)
# ---------------------------------------------------------------------------

def serialize_frame(frame: EthernetFrame) -> bytes:
    """Serialize an EthernetFrame to raw bytes using struct packing.

    Ethernet header (14 bytes):
        dst MAC: 6 bytes
        src MAC: 6 bytes
        EtherType: 2 bytes (big-endian)

    Followed by the payload.

    Does NOT include FCS.
    """
    dst_bytes = bytes(frame.dst_mac)
    src_bytes = bytes(frame.src_mac)
    # Pack EtherType as big-endian unsigned short using struct
    etype_bytes = struct.pack("!H", frame.ethertype)
    return dst_bytes + src_bytes + etype_bytes + frame.payload


def parse_frame(data: bytes) -> EthernetFrame:
    """Parse raw bytes into an EthernetFrame using struct unpacking.

    Args:
        data: Raw Ethernet frame bytes (minimum 14 bytes for header).

    Returns:
        A parsed EthernetFrame.

    Raises:
        FrameError: If data is shorter than 14 bytes.
    """
    if len(data) < 14:
        raise FrameError(
            f"Ethernet frame too short: {len(data)} bytes (minimum 14 for header)"
        )

    dst_mac = MACAddress(":".join(f"{b:02X}" for b in data[0:6]))
    src_mac = MACAddress(":".join(f"{b:02X}" for b in data[6:12]))
    # Unpack EtherType as big-endian unsigned short using struct
    ethertype = struct.unpack("!H", data[12:14])[0]
    payload = data[14:]

    return EthernetFrame(
        dst_mac=dst_mac,
        src_mac=src_mac,
        ethertype=ethertype,
        payload=payload,
    )


# ---------------------------------------------------------------------------
# Frame inspection
# ---------------------------------------------------------------------------

def inspect_frame(frame: EthernetFrame) -> dict:
    """Return a human-readable inspection dictionary for a frame."""
    return {
        "dst_mac": str(frame.dst_mac),
        "src_mac": str(frame.src_mac),
        "ethertype": f"0x{frame.ethertype:04X}",
        "ethertype_name": _ethertype_name(frame.ethertype),
        "payload_length": len(frame.payload),
        "total_length": frame.length,
        "has_vlan_tag": frame.ethertype == ETHERTYPE_VLAN_TAGGED,
        "bytes": frame.serialize().hex(" "),
    }


def _ethertype_name(ethertype: int) -> str:
    names = {
        0x0800: "IPv4",
        0x0806: "ARP",
        0x8100: "802.1Q VLAN-tagged",
        0x86DD: "IPv6",
    }
    return names.get(ethertype, "Unknown")


# ---------------------------------------------------------------------------
# Scapy interoperability
# ---------------------------------------------------------------------------

def frame_to_scapy(frame: EthernetFrame) -> ScapyEther:
    """Convert an EthernetFrame to a Scapy packet.

    Untagged frames are converted to plain Scapy Ether packets.
    VLAN-tagged frames (ethertype 0x8100) are reconstructed as Scapy
    Dot1Q packets so serialization produces correct 802.1Q wire bytes:
    Ether(dst, src, type=0x8100) / Dot1Q(prio, id, vlan, type=inner_ethertype) / inner_payload.

    The tag payload format is [TCI(2 bytes)][original EtherType(2 bytes)][inner payload];
    TPID (0x8100) is carried in frame.ethertype, not in the payload.

    Used for PCAP export via Scapy's wrpcap/rdpcap and as a serialization
    cross-check (frame_bytes_via_scapy).
    """
    if frame.ethertype == ETHERTYPE_VLAN_TAGGED and len(frame.payload) >= 4:
        # VLAN-tagged frame: payload is [TCI(2)][inner EtherType(2)][inner payload]
        tci = struct.unpack("!H", frame.payload[0:2])[0]
        pcp = (tci >> 13) & 0x7
        dei = (tci >> 12) & 0x1
        vid = tci & 0xFFF
        inner_ethertype = struct.unpack("!H", frame.payload[2:4])[0]
        inner_payload = frame.payload[4:]

        scapy_frame = (
            ScapyEther(dst=str(frame.dst_mac), src=str(frame.src_mac))
            / ScapyDot1Q(prio=pcp, dei=dei, vlan=vid, type=inner_ethertype)
        )
        if inner_payload:
            scapy_frame = scapy_frame / inner_payload
        return scapy_frame

    scapy_frame = ScapyEther(
        dst=str(frame.dst_mac),
        src=str(frame.src_mac),
        type=frame.ethertype,
    )
    if frame.payload:
        scapy_frame.payload = frame.payload
    return scapy_frame


def scapy_to_frame(scapy_pkt: ScapyEther) -> EthernetFrame:
    """Convert a Scapy Ether packet to an EthernetFrame."""
    return EthernetFrame(
        dst_mac=MACAddress(scapy_pkt.dst),
        src_mac=MACAddress(scapy_pkt.src),
        ethertype=int(scapy_pkt.type),
        payload=bytes(scapy_pkt.payload) if scapy_pkt.payload else b"",
    )


def frame_bytes_via_scapy(frame: EthernetFrame) -> bytes:
    """Serialize an EthernetFrame using Scapy's raw() function.

    Provides a cross-check against the struct-based serializer.
    """
    scapy_pkt = frame_to_scapy(frame)
    return scapy_raw(scapy_pkt)


__all__ = [
    "validate_mac",
    "validate_ethertype",
    "build_frame",
    "serialize_frame",
    "parse_frame",
    "inspect_frame",
    "frame_to_scapy",
    "scapy_to_frame",
    "frame_bytes_via_scapy",
    "ETHERTYPE_VLAN_TAGGED",
]
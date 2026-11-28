"""Core data models for the VLANWeaver backend.

All data models are plain Python classes with type hints. They are used
throughout the backend for configuration, topology, frames, VLAN tags,
ports, devices, links, and packet processing results.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .exceptions import TopologyError, ValidationError, VLANError


# ---------------------------------------------------------------------------
# MAC Address
# ---------------------------------------------------------------------------

BROADCAST_MAC = "FF:FF:FF:FF:FF:FF"


@dataclass(frozen=True)
class MACAddress:
    """A 6-byte Ethernet MAC address.

    Format: ``AA:BB:CC:DD:EE:FF`` (uppercase hex, colon-separated).
    """

    address: str

    def __post_init__(self) -> None:
        if not self.is_valid(self.address):
            raise ValidationError(f"Invalid MAC address: {self.address}")

    @staticmethod
    def is_valid(value: str) -> bool:
        """Return True if *value* is a valid MAC address string."""
        if not isinstance(value, str):
            return False
        parts = value.split(":")
        if len(parts) != 6:
            return False
        try:
            for part in parts:
                if len(part) != 2:
                    return False
                int(part, 16)
            return True
        except ValueError:
            return False

    @classmethod
    def broadcast(cls) -> "MACAddress":
        """Return the broadcast MAC address."""
        return cls(BROADCAST_MAC)

    def __str__(self) -> str:
        return self.address

    def __bytes__(self) -> bytes:
        return bytes(int(part, 16) for part in self.address.split(":"))


@dataclass(frozen=True)
class VLANTag:
    """IEEE 802.1Q 4-byte VLAN tag.

    Tag structure (4 bytes total):
        TPID: 16 bits (0x8100)
        TCI:  16 bits = (PCP << 13) | (DEI << 12) | VID
            PCP: 3 bits (0-7)
            DEI: 1 bit (0 or 1)
            VID: 12 bits (0-4094; 0=priority-tagged, 4095=reserved)
    """

    tpid: int = 0x8100
    pcp: int = 0
    dei: int = 0
    vid: int = 0

    def __post_init__(self) -> None:
        self._validate()

    def _validate(self) -> None:
        if not (0 <= self.tpid <= 0xFFFF):
            raise VLANError(f"Invalid TPID: 0x{self.tpid:04X} (must be 0x0000-0xFFFF)")
        if self.tpid != 0x8100:
            raise VLANError(f"Unsupported TPID: 0x{self.tpid:04X} (only 0x8100 supported)")
        if not (0 <= self.pcp <= 7):
            raise VLANError(f"Invalid PCP: {self.pcp} (must be 0-7)")
        if self.dei not in (0, 1):
            raise VLANError(f"Invalid DEI: {self.dei} (must be 0 or 1)")
        if not (0 <= self.vid <= 4095):
            raise VLANError(f"Invalid VID: {self.vid} (must be 0-4095)")
        if self.vid == 4095:
            raise VLANError(f"Reserved VID 4095 cannot be used as a normal VLAN")

    @property
    def tci(self) -> int:
        """TCI = (PCP << 13) | (DEI << 12) | VID"""
        return (self.pcp << 13) | (self.dei << 12) | self.vid

    @property
    def is_priority_tagged(self) -> bool:
        """True when VID is 0 (priority-tagged frame, no VLAN membership)."""
        return self.vid == 0

    @property
    def is_reserved(self) -> bool:
        """True when VID is 4095 (reserved, not a normal VLAN)."""
        return self.vid == 4095

    def encode(self) -> bytes:
        """Serialize the 4-byte 802.1Q tag."""
        tci = self.tci
        return bytes([
            (self.tpid >> 8) & 0xFF,
            self.tpid & 0xFF,
            (tci >> 8) & 0xFF,
            tci & 0xFF,
        ])

    @classmethod
    def decode(cls, data: bytes) -> "VLANTag":
        """Decode a 4-byte 802.1Q tag from raw bytes.

        Raises:
            VLANError: If data is not exactly 4 bytes or TPID is not 0x8100.
        """
        if len(data) != 4:
            raise VLANError(f"VLAN tag must be exactly 4 bytes, got {len(data)}")
        tpid = (data[0] << 8) | data[1]
        tci = (data[2] << 8) | data[3]
        pcp = (tci >> 13) & 0x7
        dei = (tci >> 12) & 0x1
        vid = tci & 0xFFF
        return cls(tpid=tpid, pcp=pcp, dei=dei, vid=vid)

    def __str__(self) -> str:
        return f"VLANTag(TPID=0x{self.tpid:04X}, PCP={self.pcp}, DEI={self.dei}, VID={self.vid})"

    def __bytes__(self) -> bytes:
        return self.encode()


# ---------------------------------------------------------------------------
# Ethernet Frame
# ---------------------------------------------------------------------------

ETHERTYPE_VLAN_TAGGED = 0x8100


@dataclass
class EthernetFrame:
    """A raw Ethernet frame.

    Fields:
        dst_mac: Destination MAC address
        src_mac: Source MAC address
        ethertype: EtherType (0x8100 = VLAN-tagged, 0x0800 = IPv4, etc.)
        payload: Frame payload bytes
    """

    dst_mac: MACAddress
    src_mac: MACAddress
    ethertype: int
    payload: bytes = b""

    def __post_init__(self) -> None:
        if not (0 <= self.ethertype <= 0xFFFF):
            raise FrameError(f"Invalid EtherType: 0x{self.ethertype:04X}")

    def serialize(self) -> bytes:
        """Serialize the frame to raw bytes (without FCS).

        FCS handling: The simulator does not generate or preserve a hardware
        FCS. Ethernet frames in this simulator are software representations;
        the trailing 4-byte FCS is omitted. This is documented in the
        architecture and PCAP capture-point semantics.
        """
        dst_bytes = bytes(self.dst_mac)
        src_bytes = bytes(self.src_mac)
        etype_bytes = bytes([(self.ethertype >> 8) & 0xFF, self.ethertype & 0xFF])
        return dst_bytes + src_bytes + etype_bytes + self.payload

    @classmethod
    def parse(cls, data: bytes) -> "EthernetFrame":
        """Parse raw bytes into an EthernetFrame.

        Raises:
            FrameError: If data is shorter than 14 bytes (Ethernet header).
        """
        if len(data) < 14:
            raise FrameError(
                f"Ethernet frame too short: {len(data)} bytes (minimum 14)"
            )
        dst_mac = MACAddress(":".join(f"{b:02X}" for b in data[0:6]))
        src_mac = MACAddress(":".join(f"{b:02X}" for b in data[6:12]))
        ethertype = (data[12] << 8) | data[13]
        payload = data[14:]
        return cls(dst_mac=dst_mac, src_mac=src_mac, ethertype=ethertype, payload=payload)

    @property
    def bytes(self) -> bytes:
        return self.serialize()

    @property
    def length(self) -> int:
        return 14 + len(self.payload)

    def __str__(self) -> str:
        return (
            f"EthernetFrame(dst={self.dst_mac}, src={self.src_mac}, "
            f"ethertype=0x{self.ethertype:04X}, payload={len(self.payload)}B)"
        )

    def __bytes__(self) -> bytes:
        return self.serialize()


# ---------------------------------------------------------------------------
# VLAN
# ---------------------------------------------------------------------------

@dataclass
class VLAN:
    """A VLAN broadcast domain."""

    vid: int
    name: str
    member_ports: set = field(default_factory=set)

    def __post_init__(self) -> None:
        if not (1 <= self.vid <= 4094):
            raise VLANError(f"Invalid VLAN VID: {self.vid} (must be 1-4094)")
        if self.vid == 4095:
            raise VLANError("Reserved VID 4095 cannot be used as a VLAN")
        if self.vid == 0:
            raise VLANError("VID 0 is priority-tagged, not a normal VLAN")

    def add_member(self, port_id: str) -> None:
        self.member_ports.add(port_id)

    def remove_member(self, port_id: str) -> None:
        self.member_ports.discard(port_id)

    def has_member(self, port_id: str) -> bool:
        return port_id in self.member_ports


# ---------------------------------------------------------------------------
# Port
# ---------------------------------------------------------------------------

@dataclass
class Port:
    """An Ethernet port on a virtual switch or end device."""

    port_id: str
    device_id: str
    port_type: str = "access"          # "access" or "trunk"
    access_vlan: Optional[int] = None  # VID for access ports
    allowed_vlans: set = field(default_factory=set)  # VIDs for trunk ports
    native_vlan: Optional[int] = None  # Not implemented by default

    def __post_init__(self) -> None:
        if self.port_type not in ("access", "trunk"):
            raise PortError(f"Invalid port type: {self.port_type} (must be 'access' or 'trunk')")
        if self.port_type == "access" and self.access_vlan is not None:
            if not (1 <= self.access_vlan <= 4094):
                raise VLANError(f"Invalid access VLAN: {self.access_vlan}")
        if self.port_type == "trunk":
            for vid in self.allowed_vlans:
                if not (1 <= vid <= 4094):
                    raise VLANError(f"Invalid allowed VLAN on trunk: {vid}")

    def is_access(self) -> bool:
        return self.port_type == "access"

    def is_trunk(self) -> bool:
        return self.port_type == "trunk"

    def allows_vlan(self, vid: int) -> bool:
        """Return True if this port can carry traffic for VLAN *vid*."""
        if self.is_access():
            return self.access_vlan == vid
        if self.is_trunk():
            return vid in self.allowed_vlans
        return False


# ---------------------------------------------------------------------------
# Device / Switch / End Device
# ---------------------------------------------------------------------------

@dataclass
class Device:
    """A virtual network device (switch or end device)."""

    device_id: str
    device_type: str  # "switch" or "end_device"
    mac_address: MACAddress
    ports: dict = field(default_factory=dict)   # port_id -> Port
    vlans: dict = field(default_factory=dict)   # vid -> VLAN (switches only)

    def add_port(self, port: Port) -> None:
        self.ports[port.port_id] = port

    def get_port(self, port_id: str) -> Port:
        if port_id not in self.ports:
            raise TopologyError(f"Port {port_id} not found on device {self.device_id}")
        return self.ports[port_id]

    def add_vlan(self, vlan: VLAN) -> None:
        self.vlans[vlan.vid] = vlan

    def get_vlan(self, vid: int) -> VLAN:
        if vid not in self.vlans:
            raise VLANError(f"VLAN {vid} not found on device {self.device_id}")
        return self.vlans[vid]

    def has_vlan(self, vid: int) -> bool:
        return vid in self.vlans


# ---------------------------------------------------------------------------
# Link
# ---------------------------------------------------------------------------

@dataclass
class Link:
    """A logical link between two ports on two devices."""

    link_id: str
    endpoint_a: tuple  # (device_id, port_id)
    endpoint_b: tuple  # (device_id, port_id)
    link_type: str = "access"  # "access" or "trunk"

    def other_endpoint(self, device_id: str, port_id: str) -> tuple:
        if (self.endpoint_a[0], self.endpoint_a[1]) == (device_id, port_id):
            return self.endpoint_b
        if (self.endpoint_b[0], self.endpoint_b[1]) == (device_id, port_id):
            return self.endpoint_a
        raise TopologyError(
            f"Link {self.link_id} does not connect to {device_id}:{port_id}"
        )


# ---------------------------------------------------------------------------
# Topology
# ---------------------------------------------------------------------------

@dataclass
class Topology:
    """The virtual campus topology: devices, links, and VLANs."""

    devices: dict = field(default_factory=dict)   # device_id -> Device
    links: dict = field(default_factory=dict)     # link_id -> Link
    vlans: dict = field(default_factory=dict)     # vid -> VLAN

    def add_device(self, device: Device) -> None:
        if device.device_id in self.devices:
            raise TopologyError(f"Device {device.device_id} already exists")
        self.devices[device.device_id] = device

    def get_device(self, device_id: str) -> Device:
        if device_id not in self.devices:
            raise TopologyError(f"Device {device_id} not found")
        return self.devices[device_id]

    def add_link(self, link: Link) -> None:
        if link.link_id in self.links:
            raise TopologyError(f"Link {link.link_id} already exists")
        self.links[link.link_id] = link

    def get_link(self, link_id: str) -> Link:
        if link_id not in self.links:
            raise TopologyError(f"Link {link_id} not found")
        return self.links[link_id]

    def add_vlan(self, vlan: VLAN) -> None:
        if vlan.vid in self.vlans:
            raise VLANError(f"VLAN {vlan.vid} already exists")
        self.vlans[vlan.vid] = vlan

    def get_vlan(self, vid: int) -> VLAN:
        if vid not in self.vlans:
            raise VLANError(f"VLAN {vid} not found")
        return self.vlans[vid]

    def get_ports_for_vlan(self, vid: int) -> list:
        """Return all (device_id, port_id) tuples that are members of VLAN *vid*."""
        result = []
        for device_id, device in self.devices.items():
            for port_id, port in device.ports.items():
                if port.allows_vlan(vid):
                    result.append((device_id, port_id))
        return result

    def get_switches(self) -> dict:
        return {d: dev for d, dev in self.devices.items() if dev.device_type == "switch"}

    def get_end_devices(self) -> dict:
        return {d: dev for d, dev in self.devices.items() if dev.device_type == "end_device"}


# ---------------------------------------------------------------------------
# Packet Result
# ---------------------------------------------------------------------------

@dataclass
class ForwardingDecision:
    """A single forwarding decision made during packet processing."""

    stage: str
    switch_id: str
    port_id: str
    vlan: Optional[int]
    action: str  # "forward", "flood", "drop", "tag", "untag", "deliver"
    reason: str
    target_port: Optional[str] = None
    target_device: Optional[str] = None


@dataclass
class PacketResult:
    """The complete result of processing one packet through the simulation."""

    packet_id: str
    source_device: str
    destination_device: Optional[str]
    src_mac: MACAddress
    dst_mac: MACAddress
    ingress_switch: str
    ingress_port: str
    assigned_vlan: Optional[int]
    frame: EthernetFrame
    forwarding_decisions: list = field(default_factory=list)
    egress_ports: list = field(default_factory=list)
    trunk_crossings: int = 0
    tagging_operations: list = field(default_factory=list)
    dropped: bool = False
    delivered: bool = False
    drop_reason: Optional[str] = None
    processing_trace: list = field(default_factory=list)

    def add_trace(self, stage: str, switch_id: str, port_id: str,
                  vlan: Optional[int], action: str, detail: str) -> None:
        self.processing_trace.append({
            "stage": stage,
            "switch": switch_id,
            "port": port_id,
            "vlan": vlan,
            "action": action,
            "detail": detail,
        })

    def add_forwarding_decision(self, decision: ForwardingDecision) -> None:
        self.forwarding_decisions.append(decision)

    def __str__(self) -> str:
        status = "DROPPED" if self.dropped else ("DELIVERED" if self.delivered else "PROCESSED")
        return (
            f"PacketResult(id={self.packet_id}, src={self.src_mac}, dst={self.dst_mac}, "
            f"vlan={self.assigned_vlan}, {status})"
        )


__all__ = [
    "BROADCAST_MAC",
    "MACAddress",
    "VLANTag",
    "ETHERTYPE_VLAN_TAGGED",
    "EthernetFrame",
    "VLAN",
    "Port",
    "Device",
    "Link",
    "Topology",
    "ForwardingDecision",
    "PacketResult",
    "ValidationError",
]
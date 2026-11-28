"""Backend Adapter — single boundary between PyQt6 frontend and VLANWeaverBackend.

All networking logic, validation, switching, tagging, and PCAP operations
delegate directly to vlanweaver.facade.VLANWeaverBackend.
"""

from __future__ import annotations

import struct
from typing import Any, Optional

from vlanweaver.facade import VLANWeaverBackend
from vlanweaver.config import (
    NetworkConfig,
    VLANConfig,
    DeviceConfig,
    PortConfig,
    LinkConfig,
)
from vlanweaver.models import EthernetFrame, PacketResult, MACAddress, BROADCAST_MAC
from vlanweaver.ethernet import inspect_frame as raw_inspect_frame
from vlanweaver.vlan import get_vlan_from_frame
from vlanweaver.exceptions import VLANWeaverError, ValidationError


class BackendAdapter:
    """Thread-confined adapter wrapping VLANWeaverBackend."""

    def __init__(self) -> None:
        self.backend = VLANWeaverBackend()
        self.config: NetworkConfig = self.backend.create_network()
        self.backend.initialize_simulation("vlanweaver-sim")

    # ------------------------------------------------------------------
    # Presets & File Persistence
    # ------------------------------------------------------------------

    def new_empty_network(self) -> NetworkConfig:
        self.config = self.backend.create_network()
        self.backend.initialize_simulation("vlanweaver-sim")
        return self.config

    def load_campus_demo(self) -> NetworkConfig:
        """Build and load the standard campus demo topology via the facade."""
        cfg = self.backend.create_network()

        for vid, name in [(10, "Sales"), (20, "Engineering"), (30, "Finance"), (40, "Management")]:
            self.backend.add_vlan(cfg, vid, name)

        self.backend.add_device(cfg, "SW1", "switch", "AA:BB:CC:00:00:01")
        self.backend.add_device(cfg, "SW2", "switch", "AA:BB:CC:00:00:02")

        for i in range(1, 9):
            self.backend.add_device(cfg, f"PC{i}", "end_device", f"00:00:00:00:00:{i:02X}")

        self.backend.add_port(cfg, "SW1", "Port1", "access", 10)
        self.backend.add_port(cfg, "SW1", "Port2", "access", 10)
        self.backend.add_port(cfg, "SW1", "Port3", "access", 20)
        self.backend.add_port(cfg, "SW1", "Port4", "access", 20)
        self.backend.add_port(cfg, "SW1", "Trunk1", "trunk", None, [10, 20, 30, 40])

        self.backend.add_port(cfg, "SW2", "Port5", "access", 10)
        self.backend.add_port(cfg, "SW2", "Port6", "access", 10)
        self.backend.add_port(cfg, "SW2", "Port7", "access", 20)
        self.backend.add_port(cfg, "SW2", "Port8", "access", 20)
        self.backend.add_port(cfg, "SW2", "Trunk2", "trunk", None, [10, 20, 30, 40])

        pc_vlans = {1: 10, 2: 10, 3: 20, 4: 20, 5: 10, 6: 10, 7: 20, 8: 20}
        for i in range(1, 9):
            self.backend.add_port(cfg, f"PC{i}", "Port1", "access", pc_vlans[i])

        self.backend.add_link(cfg, "Link1", "SW1", "Port1", "PC1", "Port1", "access")
        self.backend.add_link(cfg, "Link2", "SW1", "Port2", "PC2", "Port1", "access")
        self.backend.add_link(cfg, "Link3", "SW1", "Port3", "PC3", "Port1", "access")
        self.backend.add_link(cfg, "Link4", "SW1", "Port4", "PC4", "Port1", "access")
        self.backend.add_link(cfg, "Link5", "SW1", "Trunk1", "SW2", "Trunk2", "trunk")
        self.backend.add_link(cfg, "Link6", "SW2", "Port5", "PC5", "Port1", "access")
        self.backend.add_link(cfg, "Link7", "SW2", "Port6", "PC6", "Port1", "access")
        self.backend.add_link(cfg, "Link8", "SW2", "Port7", "PC7", "Port1", "access")
        self.backend.add_link(cfg, "Link9", "SW2", "Port8", "PC8", "Port1", "access")

        self.config = cfg
        self.sync_to_simulation()
        return self.config

    def save_network_file(self, path: str) -> None:
        self.backend.save_network(self.config, path)

    def load_network_file(self, path: str) -> NetworkConfig:
        loaded = self.backend.load_network(path)
        self.backend.validate_network(loaded)
        self.config = loaded
        self.try_sync_to_simulation()
        return self.config

    # ------------------------------------------------------------------
    # Configuration CRUD (updates NetworkConfig & syncs when valid)
    # ------------------------------------------------------------------

    def add_vlan(self, vid: int, name: str) -> None:
        if not (1 <= vid <= 4094):
            raise ValidationError(f"VLAN ID must be between 1 and 4094 (got {vid})")
        if not name.strip():
            raise ValidationError("VLAN name must not be empty")
        if any(v.vid == vid for v in self.config.vlans):
            raise ValidationError(f"VLAN {vid} already exists")
        self.backend.add_vlan(self.config, vid, name.strip())
        self.try_sync_to_simulation()

    def update_vlan(self, vid: int, name: str) -> None:
        if not name.strip():
            raise ValidationError("VLAN name must not be empty")
        for v in self.config.vlans:
            if v.vid == vid:
                v.name = name.strip()
                self.try_sync_to_simulation()
                return
        raise ValidationError(f"VLAN {vid} not found")

    def remove_vlan(self, vid: int) -> None:
        before = len(self.config.vlans)
        self.config.vlans = [v for v in self.config.vlans if v.vid != vid]
        if len(self.config.vlans) == before:
            raise ValidationError(f"VLAN {vid} not found")
        # Clean references on ports
        for dev in self.config.devices:
            for port in dev.ports:
                if port.access_vlan == vid:
                    port.access_vlan = None
                if vid in port.allowed_vlans:
                    port.allowed_vlans = [x for x in port.allowed_vlans if x != vid]
        self.try_sync_to_simulation()

    def add_device(self, device_id: str, device_type: str, mac_address: str) -> None:
        did = device_id.strip()
        if not did:
            raise ValidationError("Device ID must not be empty")
        if device_type not in ("switch", "end_device"):
            raise ValidationError(f"Unsupported device type: {device_type}")
        if not MACAddress.is_valid(mac_address):
            raise ValidationError(f"Invalid MAC address: {mac_address} (expected AA:BB:CC:DD:EE:FF)")
        if any(d.device_id == did for d in self.config.devices):
            raise ValidationError(f"Device '{did}' already exists")
        if any(d.mac_address.upper() == mac_address.upper() for d in self.config.devices):
            raise ValidationError(f"MAC address {mac_address} is already assigned to another device")
        self.backend.add_device(self.config, did, device_type, mac_address.upper())
        self.try_sync_to_simulation()

    def remove_device(self, device_id: str) -> None:
        before = len(self.config.devices)
        self.config.devices = [d for d in self.config.devices if d.device_id != device_id]
        if len(self.config.devices) == before:
            raise ValidationError(f"Device '{device_id}' not found")
        self.config.links = [
            l for l in self.config.links
            if l.endpoint_a_device != device_id and l.endpoint_b_device != device_id
        ]
        self.try_sync_to_simulation()

    def add_or_update_port(
        self,
        device_id: str,
        port_id: str,
        port_type: str,
        access_vlan: Optional[int] = None,
        allowed_vlans: Optional[list[int]] = None,
    ) -> None:
        pid = port_id.strip()
        if not pid:
            raise ValidationError("Port ID must not be empty")
        if port_type not in ("access", "trunk"):
            raise ValidationError(f"Invalid port type: {port_type}")
        if port_type == "access":
            if access_vlan is None:
                raise ValidationError("Access port requires an Access VLAN")
            if not any(v.vid == access_vlan for v in self.config.vlans):
                raise ValidationError(f"Access VLAN {access_vlan} is not defined in this network")
        if port_type == "trunk":
            if not allowed_vlans:
                raise ValidationError("Trunk port requires at least one allowed VLAN")
            defined_vids = {v.vid for v in self.config.vlans}
            missing = [v for v in allowed_vlans if v not in defined_vids]
            if missing:
                raise ValidationError(f"Undefined VLAN(s) in trunk allowed list: {missing}")

        dev = self.get_device_config(device_id)
        if dev is None:
            raise ValidationError(f"Device '{device_id}' not found")

        for p in dev.ports:
            if p.port_id == pid:
                old_type, old_access, old_allowed = p.port_type, p.access_vlan, list(p.allowed_vlans)
                p.port_type = port_type
                p.access_vlan = access_vlan if port_type == "access" else None
                p.allowed_vlans = sorted(set(allowed_vlans or [])) if port_type == "trunk" else []
                try:
                    self.backend.validate_network(self.config)
                except VLANWeaverError:
                    p.port_type, p.access_vlan, p.allowed_vlans = old_type, old_access, old_allowed
                    raise
                self.try_sync_to_simulation()
                return

        self.backend.add_port(
            self.config,
            device_id,
            pid,
            port_type=port_type,
            access_vlan=access_vlan if port_type == "access" else None,
            allowed_vlans=sorted(set(allowed_vlans or [])) if port_type == "trunk" else [],
        )
        self.try_sync_to_simulation()

    def remove_port(self, device_id: str, port_id: str) -> None:
        dev = self.get_device_config(device_id)
        if dev is None:
            raise ValidationError(f"Device '{device_id}' not found")
        before = len(dev.ports)
        dev.ports = [p for p in dev.ports if p.port_id != port_id]
        if len(dev.ports) == before:
            raise ValidationError(f"Port '{port_id}' not found on {device_id}")
        self.config.links = [
            l for l in self.config.links
            if not (
                (l.endpoint_a_device == device_id and l.endpoint_a_port == port_id)
                or (l.endpoint_b_device == device_id and l.endpoint_b_port == port_id)
            )
        ]
        self.try_sync_to_simulation()

    def add_link(
        self,
        dev_a: str,
        port_a: str,
        dev_b: str,
        port_b: str,
        link_type: Optional[str] = None,
        link_id: Optional[str] = None,
    ) -> str:
        if dev_a == dev_b:
            raise ValidationError("Cannot connect a device to itself")
        pa = self.get_port_config(dev_a, port_a)
        pb = self.get_port_config(dev_b, port_b)
        if pa is None or pb is None:
            raise ValidationError("Both endpoint ports must exist before creating a link")

        for existing in self.config.links:
            ends = {
                (existing.endpoint_a_device, existing.endpoint_a_port),
                (existing.endpoint_b_device, existing.endpoint_b_port),
            }
            if (dev_a, port_a) in ends or (dev_b, port_b) in ends:
                raise ValidationError("One of the selected ports is already connected to a link")

        inferred_type = link_type or ("trunk" if (pa.port_type == "trunk" and pb.port_type == "trunk") else "access")
        if inferred_type == "trunk" and not (pa.port_type == "trunk" and pb.port_type == "trunk"):
            raise ValidationError("A trunk link requires both endpoint ports to be in trunk mode")

        lid = link_id or self._next_link_id()
        self.backend.add_link(self.config, lid, dev_a, port_a, dev_b, port_b, inferred_type)
        self.try_sync_to_simulation()
        return lid

    def remove_link(self, link_id: str) -> None:
        before = len(self.config.links)
        self.config.links = [l for l in self.config.links if l.link_id != link_id]
        if len(self.config.links) == before:
            raise ValidationError(f"Link '{link_id}' not found")
        self.try_sync_to_simulation()

    # ------------------------------------------------------------------
    # Sync & Simulation Lifecycle
    # ------------------------------------------------------------------

    def validate_config_only(self) -> None:
        self.backend.validate_network(self.config)

    def sync_to_simulation(self) -> None:
        """Validate config, convert to Topology, load into orchestrator, validate topology."""
        self.backend.validate_network(self.config)
        self.backend.initialize_simulation("vlanweaver-sim")
        topology = self.backend.config_to_topology(self.config)
        self.backend.load_topology(topology)
        self.backend.validate_topology()

    def try_sync_to_simulation(self) -> Optional[str]:
        """Attempt to sync config to simulation; returns error message if draft is incomplete."""
        try:
            self.sync_to_simulation()
            return None
        except VLANWeaverError as exc:
            # Keep orchestrator in CREATED state until draft is valid
            self.backend.initialize_simulation("vlanweaver-sim")
            return str(exc)

    def start_simulation(self) -> None:
        state = self.backend.get_simulation_state()["state"]
        if state in ("CREATED", "CONFIGURED"):
            self.sync_to_simulation()
        self.backend.start_simulation()

    def stop_simulation(self) -> None:
        self.backend.stop_simulation()

    def reset_simulation(self) -> None:
        self.backend.reset_simulation()
        # Re-sync valid topology so it's READY again if config is valid
        self.try_sync_to_simulation()

    def get_simulation_state(self) -> dict[str, Any]:
        return self.backend.get_simulation_state()

    # ------------------------------------------------------------------
    # Packet Processing & Inspection
    # ------------------------------------------------------------------

    def process_packet(
        self,
        source_device: str,
        source_port: str,
        dst_mac: str,
        ethertype: int = 0x0800,
        payload: bytes = b"VLANWeaver-Test",
    ) -> PacketResult:
        dev = self.get_device_config(source_device)
        if dev is None:
            raise ValidationError(f"Source device '{source_device}' not found")
        frame = self.backend.generate_packet(
            src_mac=dev.mac_address,
            dst_mac=dst_mac.upper(),
            ethertype=ethertype,
            payload=payload,
        )
        return self.backend.process_packet(
            frame=frame,
            source_device=source_device,
            source_port=source_port,
            dst_mac=dst_mac.upper(),
        )

    def get_all_mac_tables(self) -> dict[str, dict]:
        tables: dict[str, dict] = {}
        for dev in self.config.devices:
            if dev.device_type == "switch":
                try:
                    tables[dev.device_id] = self.backend.get_mac_table(dev.device_id)
                except VLANWeaverError:
                    tables[dev.device_id] = {}
        return tables

    def get_packet_history(self) -> list:
        return self.backend.get_packet_history()

    def get_event_history(self) -> list:
        return self.backend.get_event_history()

    def get_last_result(self) -> Optional[PacketResult]:
        return self.backend.get_last_result()

    @staticmethod
    def inspect_frame_details(frame: EthernetFrame) -> dict[str, Any]:
        info = raw_inspect_frame(frame)
        tag = get_vlan_from_frame(frame)
        if tag is not None and len(frame.payload) >= 4:
            inner_ethertype = struct.unpack("!H", frame.payload[2:4])[0]
            inner_payload = frame.payload[4:]
            info["tag"] = {
                "tpid": f"0x{tag.tpid:04X}",
                "tci": f"0x{tag.tci:04X}",
                "pcp": tag.pcp,
                "dei": tag.dei,
                "vid": tag.vid,
            }
            info["inner_ethertype"] = f"0x{inner_ethertype:04X}"
            info["inner_payload_hex"] = inner_payload.hex(" ")
            info["inner_payload_ascii"] = "".join(
                chr(b) if 32 <= b <= 126 else "." for b in inner_payload
            )
        else:
            info["tag"] = None
            info["inner_ethertype"] = info["ethertype"]
            info["inner_payload_hex"] = frame.payload.hex(" ")
            info["inner_payload_ascii"] = "".join(
                chr(b) if 32 <= b <= 126 else "." for b in frame.payload
            )
        return info

    # ------------------------------------------------------------------
    # PCAP Export & Verification
    # ------------------------------------------------------------------

    def export_pcap(
        self,
        path: str,
        include_tagged: bool = True,
        include_untagged: bool = True,
    ) -> dict[str, Any]:
        report = self.backend.export_pcap(
            path=path,
            include_tagged=include_tagged,
            include_untagged=include_untagged,
        )
        verification = self.backend.verify_pcap(path)
        scapy_packets = self.backend.read_pcap(path)
        return {
            "export": report,
            "verification": verification,
            "scapy_summary": [pkt.summary() for pkt in scapy_packets],
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def get_device_config(self, device_id: str) -> Optional[DeviceConfig]:
        for d in self.config.devices:
            if d.device_id == device_id:
                return d
        return None

    def get_port_config(self, device_id: str, port_id: str) -> Optional[PortConfig]:
        dev = self.get_device_config(device_id)
        if dev is None:
            return None
        for p in dev.ports:
            if p.port_id == port_id:
                return p
        return None

    def suggest_next_mac(self, device_type: str) -> str:
        used = {d.mac_address.upper() for d in self.config.devices}
        prefix = "AA:BB:CC:00:00" if device_type == "switch" else "00:00:00:00:00"
        for i in range(1, 255):
            candidate = f"{prefix}:{i:02X}"
            if candidate not in used:
                return candidate
        return "02:00:00:00:00:01"

    def _next_link_id(self) -> str:
        used = {l.link_id for l in self.config.links}
        idx = 1
        while f"Link{idx}" in used:
            idx += 1
        return f"Link{idx}"

"""Network Configuration Manager.

Supports campus network configuration with VLAN definitions, switch and
end-device definitions, port definitions, link definitions, access/trunk
port assignments, allowed VLAN configuration, MAC addresses, IP addressing
(where supported), and optional gateway configuration.

Configuration persistence: JSON export/import with schema validation and
versioned configuration format. Persistent configuration is distinct from
transient runtime state — saving/reloading never preserves MAC learning
state or packet history unless explicitly requested.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field, asdict
from typing import Optional

from .exceptions import ValidationError, VLANError, TopologyError, PortError
from .models import VLAN, Port, Device, Link, Topology, MACAddress

CONFIG_VERSION = "1.0"


# ---------------------------------------------------------------------------
# Configuration data structures
# ---------------------------------------------------------------------------


@dataclass
class PortConfig:
    port_id: str
    device_id: str
    port_type: str = "access"
    access_vlan: Optional[int] = None
    allowed_vlans: list = field(default_factory=list)


@dataclass
class DeviceConfig:
    device_id: str
    device_type: str  # "switch" or "end_device"
    mac_address: str
    ports: list = field(default_factory=list)   # list of PortConfig
    vlans: list = field(default_factory=list)   # list of VLAN config dicts


@dataclass
class LinkConfig:
    link_id: str
    endpoint_a_device: str
    endpoint_a_port: str
    endpoint_b_device: str
    endpoint_b_port: str
    link_type: str = "access"


@dataclass
class VLANConfig:
    vid: int
    name: str


@dataclass
class NetworkConfig:
    version: str = CONFIG_VERSION
    vlans: list = field(default_factory=list)       # list of VLANConfig
    devices: list = field(default_factory=list)     # list of DeviceConfig
    links: list = field(default_factory=list)       # list of LinkConfig


# ---------------------------------------------------------------------------
# Configuration validation
# ---------------------------------------------------------------------------

class ConfigValidator:
    """Validates a NetworkConfig and produces useful, explicit errors."""

    def __init__(self, config: NetworkConfig) -> None:
        self.config = config
        self.errors: list[str] = []

    def _error(self, message: str) -> None:
        self.errors.append(message)

    def validate(self) -> None:
        """Run all validation checks. Raises ValidationError on failure."""
        self.errors = []
        self._validate_version()
        self._validate_vlans()
        self._validate_devices()
        self._validate_links()
        self._validate_port_references()
        self._validate_access_ports()
        self._validate_trunk_ports()
        self._validate_vlan_references()
        self._validate_mac_addresses()
        if self.errors:
            raise ValidationError("Configuration validation failed:\n" + "\n".join(
                f"  - {e}" for e in self.errors
            ))

    def _validate_version(self) -> None:
        if self.config.version != CONFIG_VERSION:
            self._error(f"Unsupported config version: {self.config.version} (expected {CONFIG_VERSION})")

    def _validate_vlans(self) -> None:
        seen_vids = set()
        for vlan_cfg in self.config.vlans:
            vid = vlan_cfg.vid
            if not (1 <= vid <= 4094):
                self._error(f"Invalid VLAN VID: {vid} (must be 1-4094)")
            if vid in seen_vids:
                self._error(f"Duplicate VLAN VID: {vid}")
            seen_vids.add(vid)
            if not vlan_cfg.name or not isinstance(vlan_cfg.name, str):
                self._error(f"VLAN {vid} has invalid or missing name")

    def _validate_devices(self) -> None:
        seen_ids = set()
        for dev_cfg in self.config.devices:
            did = dev_cfg.device_id
            if did in seen_ids:
                self._error(f"Duplicate device identifier: {did}")
            seen_ids.add(did)
            if dev_cfg.device_type not in ("switch", "end_device"):
                self._error(f"Invalid device type for {did}: {dev_cfg.device_type}")
            if not MACAddress.is_valid(dev_cfg.mac_address):
                self._error(f"Invalid MAC address for device {did}: {dev_cfg.mac_address}")
            # Duplicate ports within a device
            seen_ports = set()
            for port_cfg in dev_cfg.ports:
                if port_cfg.port_id in seen_ports:
                    self._error(f"Duplicate port {port_cfg.port_id} on device {did}")
                seen_ports.add(port_cfg.port_id)
                if port_cfg.port_type not in ("access", "trunk"):
                    self._error(f"Invalid port type {port_cfg.port_type} on {did}:{port_cfg.port_id}")
                if port_cfg.port_type == "access" and port_cfg.access_vlan is not None:
                    if not (1 <= port_cfg.access_vlan <= 4094):
                        self._error(f"Invalid access VLAN {port_cfg.access_vlan} on {did}:{port_cfg.port_id}")
                if port_cfg.port_type == "trunk":
                    for vid in port_cfg.allowed_vlans:
                        if not (1 <= vid <= 4094):
                            self._error(f"Invalid allowed VLAN {vid} on trunk {did}:{port_cfg.port_id}")

    def _validate_links(self) -> None:
        seen_link_ids = set()
        device_ids = {d.device_id for d in self.config.devices}
        for link_cfg in self.config.links:
            if link_cfg.link_id in seen_link_ids:
                self._error(f"Duplicate link definition: {link_cfg.link_id}")
            seen_link_ids.add(link_cfg.link_id)
            if link_cfg.link_type not in ("access", "trunk"):
                self._error(f"Invalid link type {link_cfg.link_type} for link {link_cfg.link_id}")
            if link_cfg.endpoint_a_device not in device_ids:
                self._error(f"Link {link_cfg.link_id}: invalid endpoint A device {link_cfg.endpoint_a_device}")
            if link_cfg.endpoint_b_device not in device_ids:
                self._error(f"Link {link_cfg.link_id}: invalid endpoint B device {link_cfg.endpoint_b_device}")
            if link_cfg.endpoint_a_device == link_cfg.endpoint_b_device:
                self._error(f"Link {link_cfg.link_id}: both endpoints on same device {link_cfg.endpoint_a_device}")

    def _validate_port_references(self) -> None:
        device_ports = {
            d.device_id: {p.port_id for p in d.ports}
            for d in self.config.devices
        }
        for link_cfg in self.config.links:
            for endpoint_label, dev_id, port_id in [
                ("A", link_cfg.endpoint_a_device, link_cfg.endpoint_a_port),
                ("B", link_cfg.endpoint_b_device, link_cfg.endpoint_b_port),
            ]:
                if dev_id not in device_ports:
                    continue  # already reported
                if port_id not in device_ports[dev_id]:
                    self._error(
                        f"Link {link_cfg.link_id}: endpoint {endpoint_label} port "
                        f"{dev_id}:{port_id} does not exist"
                    )

    def _validate_access_ports(self) -> None:
        for dev_cfg in self.config.devices:
            for port_cfg in dev_cfg.ports:
                if port_cfg.port_type == "access":
                    if port_cfg.access_vlan is None:
                        self._error(
                            f"Access port {dev_cfg.device_id}:{port_cfg.port_id} has no access VLAN assigned"
                        )
                    else:
                        vlan_ids = {v.vid for v in self.config.vlans}
                        if port_cfg.access_vlan not in vlan_ids:
                            self._error(
                                f"Access port {dev_cfg.device_id}:{port_cfg.port_id} "
                                f"references undefined VLAN {port_cfg.access_vlan}"
                            )

    def _validate_trunk_ports(self) -> None:
        for dev_cfg in self.config.devices:
            for port_cfg in dev_cfg.ports:
                if port_cfg.port_type == "trunk":
                    if not port_cfg.allowed_vlans:
                        self._error(
                            f"Trunk port {dev_cfg.device_id}:{port_cfg.port_id} has empty allowed VLAN list"
                        )
                    vlan_ids = {v.vid for v in self.config.vlans}
                    for vid in port_cfg.allowed_vlans:
                        if vid not in vlan_ids:
                            self._error(
                                f"Trunk port {dev_cfg.device_id}:{port_cfg.port_id} "
                                f"allows undefined VLAN {vid}"
                            )

    def _validate_vlan_references(self) -> None:
        vlan_ids = {v.vid for v in self.config.vlans}
        for dev_cfg in self.config.devices:
            for vlan_cfg in dev_cfg.vlans:
                vid = vlan_cfg.get("vid") if isinstance(vlan_cfg, dict) else getattr(vlan_cfg, "vid", None)
                if vid is not None and vid not in vlan_ids:
                    self._error(
                        f"Device {dev_cfg.device_id} references undefined VLAN {vid}"
                    )

    def _validate_mac_addresses(self) -> None:
        seen_macs = set()
        for dev_cfg in self.config.devices:
            mac = dev_cfg.mac_address
            if mac in seen_macs:
                self._error(f"Duplicate MAC address {mac} across devices")
            seen_macs.add(mac)


# ---------------------------------------------------------------------------
# Configuration persistence (JSON)
# ---------------------------------------------------------------------------

class ConfigPersistence:
    """JSON import/export for NetworkConfig with schema validation."""

    @staticmethod
    def export(config: NetworkConfig) -> dict:
        """Serialize a NetworkConfig to a plain dict suitable for JSON."""
        return {
            "version": config.version,
            "vlans": [
                {"vid": v.vid, "name": v.name} for v in config.vlans
            ],
            "devices": [
                {
                    "device_id": d.device_id,
                    "device_type": d.device_type,
                    "mac_address": d.mac_address,
                    "ports": [
                        {
                            "port_id": p.port_id,
                            "port_type": p.port_type,
                            "access_vlan": p.access_vlan,
                            "allowed_vlans": list(p.allowed_vlans),
                        } for p in d.ports
                    ],
                    "vlans": [
                        {"vid": v.vid, "name": v.name} for v in getattr(d, "vlans_config", [])
                    ] if hasattr(d, "vlans_config") else [],
                } for d in config.devices
            ],
            "links": [
                {
                    "link_id": l.link_id,
                    "endpoint_a_device": l.endpoint_a_device,
                    "endpoint_a_port": l.endpoint_a_port,
                    "endpoint_b_device": l.endpoint_b_device,
                    "endpoint_b_port": l.endpoint_b_port,
                    "link_type": l.link_type,
                } for l in config.links
            ],
        }

    @staticmethod
    def import_from(data: dict) -> NetworkConfig:
        """Deserialize a NetworkConfig from a plain dict (parsed JSON)."""
        version = data.get("version", CONFIG_VERSION)
        vlans = [
            VLANConfig(vid=v["vid"], name=v["name"]) for v in data.get("vlans", [])
        ]
        devices = []
        for d in data.get("devices", []):
            ports = [
                PortConfig(
                    port_id=p["port_id"],
                    device_id=d["device_id"],
                    port_type=p.get("port_type", "access"),
                    access_vlan=p.get("access_vlan"),
                    allowed_vlans=p.get("allowed_vlans", []),
                ) for p in d.get("ports", [])
            ]
            devices.append(DeviceConfig(
                device_id=d["device_id"],
                device_type=d["device_type"],
                mac_address=d["mac_address"],
                ports=ports,
                vlans=d.get("vlans", []),
            ))
        links = [
            LinkConfig(
                link_id=l["link_id"],
                endpoint_a_device=l["endpoint_a_device"],
                endpoint_a_port=l["endpoint_a_port"],
                endpoint_b_device=l["endpoint_b_device"],
                endpoint_b_port=l["endpoint_b_port"],
                link_type=l.get("link_type", "access"),
            ) for l in data.get("links", [])
        ]
        return NetworkConfig(
            version=version,
            vlans=vlans,
            devices=devices,
            links=links,
        )

    @staticmethod
    def save_to_file(config: NetworkConfig, path: str) -> None:
        """Save a NetworkConfig to a JSON file."""
        data = ConfigPersistence.export(config)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    @staticmethod
    def load_from_file(path: str) -> NetworkConfig:
        """Load a NetworkConfig from a JSON file."""
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return ConfigPersistence.import_from(data)


# ---------------------------------------------------------------------------
# Network Configuration Manager (public API)
# ---------------------------------------------------------------------------

class NetworkConfigurationManager:
    """Manages network configuration: creation, validation, import, export.

    Distinguishes persistent network configuration from transient runtime
    state. Save/reload never preserves MAC learning state or packet history.
    """

    def __init__(self) -> None:
        self.config: Optional[NetworkConfig] = None

    def create_empty(self) -> NetworkConfig:
        """Create a new empty NetworkConfig."""
        self.config = NetworkConfig()
        return self.config

    def add_vlan(self, vid: int, name: str) -> None:
        """Add a VLAN definition to the current config."""
        if self.config is None:
            self.create_empty()
        self.config.vlans.append(VLANConfig(vid=vid, name=name))

    def add_device(self, device_id: str, device_type: str, mac_address: str) -> None:
        """Add a device definition to the current config."""
        if self.config is None:
            self.create_empty()
        self.config.devices.append(DeviceConfig(
            device_id=device_id,
            device_type=device_type,
            mac_address=mac_address,
        ))

    def add_port_to_device(self, device_id: str, port_id: str, port_type: str = "access",
                           access_vlan: Optional[int] = None,
                           allowed_vlans: Optional[list] = None) -> None:
        """Add a port definition to a device in the current config."""
        if self.config is None:
            self.create_empty()
        for dev in self.config.devices:
            if dev.device_id == device_id:
                dev.ports.append(PortConfig(
                    port_id=port_id,
                    device_id=device_id,
                    port_type=port_type,
                    access_vlan=access_vlan,
                    allowed_vlans=allowed_vlans or [],
                ))
                return
        raise ValidationError(f"Device {device_id} not found in configuration")

    def add_link(self, link_id: str, endpoint_a_device: str, endpoint_a_port: str,
                 endpoint_b_device: str, endpoint_b_port: str,
                 link_type: str = "access") -> None:
        """Add a link definition to the current config."""
        if self.config is None:
            self.create_empty()
        self.config.links.append(LinkConfig(
            link_id=link_id,
            endpoint_a_device=endpoint_a_device,
            endpoint_a_port=endpoint_a_port,
            endpoint_b_device=endpoint_b_device,
            endpoint_b_port=endpoint_b_port,
            link_type=link_type,
        ))

    def validate(self) -> None:
        """Validate the current configuration. Raises ValidationError on failure."""
        if self.config is None:
            raise ValidationError("No configuration loaded")
        ConfigValidator(self.config).validate()

    def save(self, path: str) -> None:
        """Save the current configuration to a JSON file."""
        if self.config is None:
            raise ValidationError("No configuration to save")
        ConfigPersistence.save_to_file(self.config, path)

    def load(self, path: str) -> NetworkConfig:
        """Load a configuration from a JSON file and validate it."""
        self.config = ConfigPersistence.load_from_file(path)
        self.validate()
        return self.config

    def clear(self) -> None:
        """Clear the current configuration (does not affect runtime state)."""
        self.config = None

    def to_topology(self) -> Topology:
        """Convert the current validated configuration to a Topology object.

        This is the bridge from persistent configuration to runtime topology.
        """
        if self.config is None:
            raise ValidationError("No configuration loaded")
        self.validate()

        topology = Topology()

        # Add VLANs
        for vlan_cfg in self.config.vlans:
            vlan = VLAN(vid=vlan_cfg.vid, name=vlan_cfg.name)
            topology.add_vlan(vlan)

        # Add devices
        for dev_cfg in self.config.devices:
            mac = MACAddress(dev_cfg.mac_address)
            device = Device(
                device_id=dev_cfg.device_id,
                device_type=dev_cfg.device_type,
                mac_address=mac,
            )
            # Add VLANs to switches
            if dev_cfg.device_type == "switch":
                for vlan_cfg in self.config.vlans:
                    device.add_vlan(VLAN(vid=vlan_cfg.vid, name=vlan_cfg.name))
            # Add ports
            for port_cfg in dev_cfg.ports:
                port = Port(
                    port_id=port_cfg.port_id,
                    device_id=dev_cfg.device_id,
                    port_type=port_cfg.port_type,
                    access_vlan=port_cfg.access_vlan,
                    allowed_vlans=set(port_cfg.allowed_vlans),
                )
                device.add_port(port)
            topology.add_device(device)

        # Add links
        for link_cfg in self.config.links:
            link = Link(
                link_id=link_cfg.link_id,
                endpoint_a=(link_cfg.endpoint_a_device, link_cfg.endpoint_a_port),
                endpoint_b=(link_cfg.endpoint_b_device, link_cfg.endpoint_b_port),
                link_type=link_cfg.link_type,
            )
            topology.add_link(link)

        return topology


__all__ = [
    "CONFIG_VERSION",
    "PortConfig",
    "DeviceConfig",
    "LinkConfig",
    "VLANConfig",
    "NetworkConfig",
    "ConfigValidator",
    "ConfigPersistence",
    "NetworkConfigurationManager",
]
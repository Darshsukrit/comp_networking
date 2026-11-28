"""Virtual Topology Engine.

Manages the logical virtual campus topology: devices, switches, end devices,
ports, links, and VLANs. The topology model is used by the actual forwarding
engine — a graph that does not influence packet forwarding is insufficient.

Supports device creation/removal, switch creation/removal, port configuration,
link creation/removal, topology inspection, connectivity validation, and
link-state validation. Topology validation is performed before simulation
execution.
"""

from __future__ import annotations

from typing import Optional

from .exceptions import TopologyError, VLANError, PortError, ValidationError
from .models import Topology, Device, Port, VLAN, Link, MACAddress


class TopologyEngine:
    """Virtual Topology Engine — manages the logical network topology."""

    def __init__(self) -> None:
        self.topology = Topology()

    # -- Device management --

    def create_device(self, device_id: str, device_type: str,
                      mac_address: str) -> Device:
        """Create a virtual network device (switch or end device)."""
        if not MACAddress.is_valid(mac_address):
            raise ValidationError(f"Invalid MAC address: {mac_address}")
        device = Device(
            device_id=device_id,
            device_type=device_type,
            mac_address=MACAddress(mac_address),
        )
        self.topology.add_device(device)
        return device

    def remove_device(self, device_id: str) -> None:
        """Remove a device and all its ports and links."""
        if device_id not in self.topology.devices:
            raise TopologyError(f"Device {device_id} not found")
        # Remove all links connected to this device
        links_to_remove = [
            lid for lid, link in self.topology.links.items()
            if link.endpoint_a[0] == device_id or link.endpoint_b[0] == device_id
        ]
        for lid in links_to_remove:
            del self.topology.links[lid]
        del self.topology.devices[device_id]

    def create_switch(self, switch_id: str, mac_address: str) -> Device:
        """Create a virtual Ethernet switch."""
        return self.create_device(switch_id, "switch", mac_address)

    def remove_switch(self, switch_id: str) -> None:
        """Remove a virtual switch."""
        dev = self.topology.get_device(switch_id)
        if dev.device_type != "switch":
            raise TopologyError(f"Device {switch_id} is not a switch")
        self.remove_device(switch_id)

    # -- Port configuration --

    def configure_port(self, device_id: str, port_id: str, port_type: str = "access",
                       access_vlan: Optional[int] = None,
                       allowed_vlans: Optional[list] = None) -> Port:
        """Configure a port on a device."""
        device = self.topology.get_device(device_id)
        port = Port(
            port_id=port_id,
            device_id=device_id,
            port_type=port_type,
            access_vlan=access_vlan,
            allowed_vlans=set(allowed_vlans or []),
        )
        device.add_port(port)
        return port

    def get_port(self, device_id: str, port_id: str) -> Port:
        """Get a port from a device."""
        return self.topology.get_device(device_id).get_port(port_id)

    # -- Link management --

    def create_link(self, link_id: str, device_a: str, port_a: str,
                    device_b: str, port_b: str, link_type: str = "access") -> Link:
        """Create a link between two ports."""
        # Validate both endpoints exist
        self.topology.get_device(device_a)
        self.topology.get_device(device_b)

        # Validate ports exist on devices
        dev_a = self.topology.get_device(device_a)
        dev_b = self.topology.get_device(device_b)
        dev_a.get_port(port_a)  # raises if not found
        dev_b.get_port(port_b)  # raises if not found

        # Check for duplicate link
        if link_id in self.topology.links:
            raise TopologyError(f"Link {link_id} already exists")

        link = Link(
            link_id=link_id,
            endpoint_a=(device_a, port_a),
            endpoint_b=(device_b, port_b),
            link_type=link_type,
        )
        self.topology.add_link(link)
        return link

    def remove_link(self, link_id: str) -> None:
        """Remove a link."""
        self.topology.get_link(link_id)  # raises if not found
        del self.topology.links[link_id]

    # -- VLAN management --

    def create_vlan(self, vid: int, name: str) -> VLAN:
        """Create a VLAN in the topology."""
        vlan = VLAN(vid=vid, name=name)
        self.topology.add_vlan(vlan)
        return vlan

    def remove_vlan(self, vid: int) -> None:
        """Remove a VLAN from the topology."""
        self.topology.get_vlan(vid)  # raises if not found
        del self.topology.vlans[vid]

    def add_port_to_vlan(self, device_id: str, port_id: str, vid: int) -> None:
        """Add a port as a member of a VLAN."""
        vlan = self.topology.get_vlan(vid)
        vlan.add_member(f"{device_id}:{port_id}")

    def remove_port_from_vlan(self, device_id: str, port_id: str, vid: int) -> None:
        """Remove a port from a VLAN."""
        vlan = self.topology.get_vlan(vid)
        vlan.remove_member(f"{device_id}:{port_id}")

    # -- Topology inspection --

    def inspect_topology(self) -> dict:
        """Return a full inspection of the topology."""
        return {
            "devices": {
                did: {
                    "type": dev.device_type,
                    "mac": str(dev.mac_address),
                    "ports": {
                        pid: {
                            "type": port.port_type,
                            "access_vlan": port.access_vlan,
                            "allowed_vlans": sorted(port.allowed_vlans),
                        } for pid, port in dev.ports.items()
                    },
                    "vlans": sorted(dev.vlans.keys()),
                } for did, dev in self.topology.devices.items()
            },
            "links": {
                lid: {
                    "endpoint_a": link.endpoint_a,
                    "endpoint_b": link.endpoint_b,
                    "type": link.link_type,
                } for lid, link in self.topology.links.items()
            },
            "vlans": {
                vid: {
                    "name": vlan.name,
                    "member_ports": sorted(vlan.member_ports),
                } for vid, vlan in self.topology.vlans.items()
            },
        }

    def get_device(self, device_id: str) -> Device:
        return self.topology.get_device(device_id)

    def get_switches(self) -> dict:
        return self.topology.get_switches()

    def get_end_devices(self) -> dict:
        return self.topology.get_end_devices()

    # -- Connectivity validation --

    def validate_connectivity(self) -> list[str]:
        """Validate topology connectivity. Returns list of issues (empty if OK)."""
        issues = []

        # Check that every device with ports has at least one link (except isolated end devices)
        for dev_id, dev in self.topology.devices.items():
            connected_ports = set()
            for link in self.topology.links.values():
                if link.endpoint_a[0] == dev_id:
                    connected_ports.add(link.endpoint_a[1])
                if link.endpoint_b[0] == dev_id:
                    connected_ports.add(link.endpoint_b[1])
            unconnected = set(dev.ports.keys()) - connected_ports
            if unconnected:
                issues.append(
                    f"Device {dev_id} has unconnected ports: {sorted(unconnected)}"
                )

        # Check that links connect valid ports
        for lid, link in self.topology.links.items():
            for dev_id, port_id in [link.endpoint_a, link.endpoint_b]:
                try:
                    port = self.topology.get_device(dev_id).get_port(port_id)
                except TopologyError:
                    issues.append(f"Link {lid}: invalid endpoint {dev_id}:{port_id}")

        return issues

    def validate_link_state(self) -> list[str]:
        """Validate link state. Returns list of issues (empty if OK)."""
        issues = []
        for lid, link in self.topology.links.items():
            dev_a_id, port_a_id = link.endpoint_a
            dev_b_id, port_b_id = link.endpoint_b
            try:
                port_a = self.topology.get_device(dev_a_id).get_port(port_a_id)
                port_b = self.topology.get_device(dev_b_id).get_port(port_b_id)
            except TopologyError as e:
                issues.append(f"Link {lid}: {e}")
                continue

            # Access links should connect access ports; trunk links should connect trunk ports
            if link.link_type == "trunk":
                if not port_a.is_trunk() or not port_b.is_trunk():
                    issues.append(
                        f"Trunk link {lid} connects non-trunk ports "
                        f"{dev_a_id}:{port_a_id} / {dev_b_id}:{port_b_id}"
                    )
        return issues

    def validate_before_simulation(self) -> None:
        """Run full topology validation before simulation execution.

        Raises:
            TopologyError: If any validation check fails.
        """
        connectivity_issues = self.validate_connectivity()
        link_state_issues = self.validate_link_state()
        all_issues = connectivity_issues + link_state_issues
        if all_issues:
            raise TopologyError(
                "Topology validation failed:\n" + "\n".join(
                    f"  - {i}" for i in all_issues
                )
            )


__all__ = [
    "TopologyEngine",
]
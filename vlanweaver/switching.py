"""MAC Learning Table and Switching and Forwarding Engine.

Each virtual switch maintains its own VLAN-aware forwarding database (FDB).
MAC learning accounts for VLAN identity — a MAC learned on VLAN 10 is not
forwarded from VLAN 20.

Implements:
- MAC learning (source MAC + VLAN -> port)
- VLAN-aware forwarding database
- MAC lookup
- Unicast forwarding
- Unknown-unicast flooding (within VLAN only)
- Broadcast flooding (within VLAN only)
- MAC movement
- MAC table inspection
- Forwarding decision traces
- Infinite loop prevention (port-based: never forward back out ingress port)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .exceptions import SwitchingError
from .models import MACAddress, EthernetFrame, ForwardingDecision, PacketResult


@dataclass
class MACEntry:
    """A single MAC forwarding database entry."""

    mac_address: str
    vlan_id: int
    port_id: str
    switch_id: str
    learned_at: int = 0  # simulation sequence number


class MACLearningTable:
    """VLAN-aware MAC learning table for a single switch.

    Key: (MAC address, VLAN ID) -> port ID
    """

    def __init__(self, switch_id: str) -> None:
        self.switch_id = switch_id
        self._table: dict[tuple[str, int], MACEntry] = {}
        self._sequence = 0

    def learn(self, mac_address: str, vlan_id: int, port_id: str) -> None:
        """Learn a source MAC address on a VLAN-port binding.

        If the MAC is already learned on a different port (MAC movement),
        the entry is updated. If learned on the same port, the sequence
        number is refreshed.
        """
        self._sequence += 1
        key = (mac_address, vlan_id)
        self._table[key] = MACEntry(
            mac_address=mac_address,
            vlan_id=vlan_id,
            port_id=port_id,
            switch_id=self.switch_id,
            learned_at=self._sequence,
        )

    def lookup(self, mac_address: str, vlan_id: int) -> Optional[str]:
        """Look up the port for a MAC address on a VLAN.

        Returns the port ID if found, None otherwise.
        The lookup is VLAN-scoped: a MAC on VLAN 10 is not found when
        searching VLAN 20.
        """
        entry = self._table.get((mac_address, vlan_id))
        return entry.port_id if entry else None

    def get_entry(self, mac_address: str, vlan_id: int) -> Optional[MACEntry]:
        """Get the full MAC entry for inspection."""
        return self._table.get((mac_address, vlan_id))

    def get_table(self) -> dict:
        """Return the full forwarding table for inspection."""
        return {
            f"{mac}@{vlan}": {
                "port": entry.port_id,
                "switch": entry.switch_id,
                "learned_at": entry.learned_at,
            }
            for (mac, vlan), entry in self._table.items()
        }

    def clear(self) -> None:
        """Clear all learned entries (used on simulation reset)."""
        self._table.clear()
        self._sequence = 0

    def size(self) -> int:
        return len(self._table)


class ForwardingEngine:
    """Switching and Forwarding Engine.

    Makes forwarding decisions based on actual topology and port
    configuration. Does not use fabricated forwarding decisions.
    """

    def __init__(self, topology_engine) -> None:
        self.topology_engine = topology_engine
        self._mac_tables: dict[str, MACLearningTable] = {}

    def _get_mac_table(self, switch_id: str) -> MACLearningTable:
        if switch_id not in self._mac_tables:
            self._mac_tables[switch_id] = MACLearningTable(switch_id)
        return self._mac_tables[switch_id]

    def learn_source_mac(self, switch_id: str, mac_address: str,
                         vlan_id: int, port_id: str) -> None:
        """Learn the source MAC address on a switch's MAC table."""
        mac_table = self._get_mac_table(switch_id)
        mac_table.learn(mac_address, vlan_id, port_id)

    def lookup_destination(self, switch_id: str, dst_mac: str,
                           vlan_id: int) -> Optional[str]:
        """Look up the egress port for a destination MAC on a VLAN.

        Returns the port ID if the MAC is known on this VLAN, None
        for unknown-unicast (triggers flooding).
        """
        mac_table = self._get_mac_table(switch_id)
        return mac_table.lookup(dst_mac, vlan_id)

    def make_forwarding_decision(self, switch_id: str, ingress_port: str,
                                 dst_mac: str, vlan_id: int,
                                 is_broadcast: bool = False,
                                 is_multicast: bool = False) -> ForwardingDecision:
        """Make a forwarding decision for a packet on a switch.

        Args:
            switch_id: The switch making the decision.
            ingress_port: The port the frame arrived on.
            dst_mac: Destination MAC address.
            vlan_id: The VLAN the frame belongs to.
            is_broadcast: True if destination is broadcast MAC.
            is_multicast: True if destination is multicast.

        Returns:
            A ForwardingDecision with action and target port(s).
        """
        # Get all ports for this VLAN on this switch
        topology = self.topology_engine.topology
        device = topology.get_device(switch_id)

        vlan_ports = [
            pid for pid, port in device.ports.items()
            if port.allows_vlan(vlan_id)
        ]

        if is_broadcast:
            # Broadcast flooding: flood to all VLAN member ports except ingress
            flood_ports = [p for p in vlan_ports if p != ingress_port]
            return ForwardingDecision(
                stage="forwarding_decision",
                switch_id=switch_id,
                port_id=ingress_port,
                vlan=vlan_id,
                action="flood",
                reason="Broadcast MAC: flooding within VLAN",
                target_port=None,
                target_device=None,
            )

        if is_multicast:
            # Multicast: treat as flood within VLAN (documented simulator scope)
            flood_ports = [p for p in vlan_ports if p != ingress_port]
            return ForwardingDecision(
                stage="forwarding_decision",
                switch_id=switch_id,
                port_id=ingress_port,
                vlan=vlan_id,
                action="flood",
                reason="Multicast MAC: flooding within VLAN",
                target_port=None,
                target_device=None,
            )

        # Unicast: look up destination MAC
        egress_port = self.lookup_destination(switch_id, dst_mac, vlan_id)

        if egress_port is None:
            # Unknown unicast: flood within VLAN
            return ForwardingDecision(
                stage="forwarding_decision",
                switch_id=switch_id,
                port_id=ingress_port,
                vlan=vlan_id,
                action="flood",
                reason=f"Unknown unicast {dst_mac}: flooding within VLAN {vlan_id}",
                target_port=None,
                target_device=None,
            )

        if egress_port == ingress_port:
            # Don't forward back out the ingress port (loop prevention)
            return ForwardingDecision(
                stage="forwarding_decision",
                switch_id=switch_id,
                port_id=ingress_port,
                vlan=vlan_id,
                action="drop",
                reason=f"Destination {dst_mac} is on ingress port {ingress_port}: dropping to prevent loop",
                target_port=None,
                target_device=None,
            )

        return ForwardingDecision(
            stage="forwarding_decision",
            switch_id=switch_id,
            port_id=ingress_port,
            vlan=vlan_id,
            action="forward",
            reason=f"Unicast {dst_mac} learned on port {egress_port} in VLAN {vlan_id}",
            target_port=egress_port,
            target_device=switch_id,
        )

    def get_mac_table(self, switch_id: str) -> dict:
        """Return the MAC table for a switch for inspection."""
        mac_table = self._get_mac_table(switch_id)
        return mac_table.get_table()

    def clear_mac_table(self, switch_id: str) -> None:
        """Clear the MAC table for a switch."""
        if switch_id in self._mac_tables:
            self._mac_tables[switch_id].clear()

    def clear_all_mac_tables(self) -> None:
        """Clear all MAC tables (used on simulation reset)."""
        for mac_table in self._mac_tables.values():
            mac_table.clear()


__all__ = [
    "MACEntry",
    "MACLearningTable",
    "ForwardingEngine",
]
"""Event and Packet History Engine.

Tracks structured events and packet history throughout the simulation.
Observability is separate from core forwarding behavior — event logging
does not change the actual packet-processing result.

Tracked event types:
    packet_generated, packet_received, ingress_validation, vlan_assigned,
    mac_learned, forwarding_decision, trunk_transmission, tag_inserted,
    tag_removed, packet_flooded, packet_dropped, packet_delivered,
    configuration_validation_failure
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Event:
    """A single simulation event."""

    event_id: str
    simulation_id: str
    packet_id: Optional[str]
    sequence: int
    timestamp: int  # deterministic simulation sequence counter
    device_id: str
    port_id: str
    vlan_id: Optional[int]
    event_type: str
    details: str


@dataclass
class PacketHistoryEntry:
    """A snapshot of a packet's processing result for history."""

    packet_id: str
    source_device: str
    destination_device: Optional[str]
    src_mac: str
    dst_mac: str
    ingress_switch: str
    ingress_port: str
    assigned_vlan: Optional[int]
    dropped: bool
    delivered: bool
    drop_reason: Optional[str]
    trunk_crossings: int
    tagging_operations: list
    forwarding_decisions: list
    processing_trace: list


class HistoryEngine:
    """Event and packet history engine."""

    def __init__(self) -> None:
        self._events: list[Event] = []
        self._packet_history: dict[str, PacketHistoryEntry] = {}
        self._sequence_counter = 0

    def event(self, simulation_id: str, packet_id: Optional[str],
              sequence: int, stage: str, device_id: str, port_id: str,
              vlan_id: Optional[int], event_type: str, detail: str) -> str:
        """Record a simulation event. Returns the event ID."""
        self._sequence_counter += 1
        event = Event(
            event_id=f"evt_{self._sequence_counter:06d}",
            simulation_id=simulation_id,
            packet_id=packet_id,
            sequence=sequence,
            timestamp=self._sequence_counter,
            device_id=device_id,
            port_id=port_id,
            vlan_id=vlan_id,
            event_type=event_type,
            details=detail,
        )
        self._events.append(event)
        return event.event_id

    def record(self, packet_result, simulation_id: str, seq: int) -> None:
        """Record a complete PacketResult into packet history."""
        entry = PacketHistoryEntry(
            packet_id=packet_result.packet_id,
            source_device=packet_result.source_device,
            destination_device=packet_result.destination_device,
            src_mac=str(packet_result.src_mac),
            dst_mac=str(packet_result.dst_mac),
            ingress_switch=packet_result.ingress_switch,
            ingress_port=packet_result.ingress_port,
            assigned_vlan=packet_result.assigned_vlan,
            dropped=packet_result.dropped,
            delivered=packet_result.delivered,
            drop_reason=packet_result.drop_reason,
            trunk_crossings=packet_result.trunk_crossings,
            tagging_operations=list(packet_result.tagging_operations),
            forwarding_decisions=[
                {
                    "stage": d.stage,
                    "switch": d.switch_id,
                    "port": d.port_id,
                    "vlan": d.vlan,
                    "action": d.action,
                    "reason": d.reason,
                    "target_port": d.target_port,
                    "target_device": d.target_device,
                } for d in packet_result.forwarding_decisions
            ],
            processing_trace=list(packet_result.processing_trace),
        )
        self._packet_history[packet_result.packet_id] = entry

    # -- Event retrieval --

    def get_events(self, simulation_id: str) -> list[Event]:
        """Get all events for a simulation, in order."""
        return [e for e in self._events if e.simulation_id == simulation_id]

    def get_events_by_type(self, simulation_id: str,
                           event_type: str) -> list[Event]:
        """Get events of a specific type for a simulation."""
        return [
            e for e in self._events
            if e.simulation_id == simulation_id and e.event_type == event_type
        ]

    def get_events_for_packet(self, simulation_id: str,
                              packet_id: str) -> list[Event]:
        """Get all events for a specific packet in a simulation."""
        return [
            e for e in self._events
            if e.simulation_id == simulation_id and e.packet_id == packet_id
        ]

    def get_drop_events(self, simulation_id: str) -> list[Event]:
        """Get all packet drop events for a simulation."""
        return self.get_events_by_type(simulation_id, "dropped")

    # -- Packet history retrieval --

    def get_packet_history(self, simulation_id: str) -> list[PacketHistoryEntry]:
        """Get all packet history entries for a simulation."""
        return [
            entry for entry in self._packet_history.values()
        ]

    def get_packet_result(self, packet_id: str) -> Optional[PacketHistoryEntry]:
        """Get a single packet history entry by packet ID."""
        return self._packet_history.get(packet_id)

    # -- Filtering --

    def filter_events(self, simulation_id: str,
                      device_id: Optional[str] = None,
                      port_id: Optional[str] = None,
                      vlan_id: Optional[int] = None,
                      event_type: Optional[str] = None) -> list[Event]:
        """Filter events by device, port, VLAN, and/or event type."""
        results = []
        for e in self._events:
            if e.simulation_id != simulation_id:
                continue
            if device_id is not None and e.device_id != device_id:
                continue
            if port_id is not None and e.port_id != port_id:
                continue
            if vlan_id is not None and e.vlan_id != vlan_id:
                continue
            if event_type is not None and e.event_type != event_type:
                continue
            results.append(e)
        return results

    def get_delivered_packets(self, simulation_id: str) -> list[PacketHistoryEntry]:
        """Get all delivered packets for a simulation."""
        return [
            e for e in self.get_packet_history(simulation_id)
            if e.delivered
        ]

    def get_dropped_packets(self, simulation_id: str) -> list[PacketHistoryEntry]:
        """Get all dropped packets for a simulation."""
        return [
            e for e in self.get_packet_history(simulation_id)
            if e.dropped
        ]

    def get_forwarding_trace(self, packet_id: str) -> list[dict]:
        """Get the forwarding decision trace for a packet."""
        entry = self._packet_history.get(packet_id)
        if entry is None:
            return []
        return entry.forwarding_decisions

    def get_drop_reason(self, packet_id: str) -> Optional[str]:
        """Get the drop reason for a packet, if dropped."""
        entry = self._packet_history.get(packet_id)
        if entry is None:
            return None
        return entry.drop_reason

    def clear(self) -> None:
        """Clear all history (used on simulation reset)."""
        self._events.clear()
        self._packet_history.clear()
        self._sequence_counter = 0

    def event_count(self, simulation_id: str) -> int:
        """Return the number of events for a simulation."""
        return len(self.get_events(simulation_id))

    def packet_count(self) -> int:
        """Return the total number of packet history entries."""
        return len(self._packet_history)


__all__ = [
    "Event",
    "PacketHistoryEntry",
    "HistoryEngine",
]
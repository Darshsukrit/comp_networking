"""Simulation Orchestrator.

Unified simulation controller that coordinates all subsystems without
duplicating their logic.

Required operations:
    - Initialize simulation
    - Load network configuration
    - Validate topology
    - Start/stop/reset simulation
    - Generate packet
    - Process packet
    - Inspect simulation state, topology, VLANs, switches, ports, MAC tables
    - Retrieve packet history, event history
    - Export packet captures
    - Retrieve simulation results

Simulation states:
    CREATED -> CONFIGURED -> READY -> RUNNING -> STOPPED/COMPLETED/ERROR
    Reset clears transient state; persistent configuration is preserved.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .exceptions import SimulationError, ValidationError, TopologyError
from .models import Topology, PacketResult, EthernetFrame
from .topology import TopologyEngine
from .switching import ForwardingEngine
from .ports import PortConfigurationManager
from .packet import PacketGenerationEngine, PacketProcessingEngine
from .history import HistoryEngine
from .pcap import PCAPEngine


@dataclass
class SimulationState:
    """Explicit simulation state."""

    state: str = "CREATED"
    simulation_id: str = ""
    config_loaded: bool = False
    topology_validated: bool = False
    packets_processed: int = 0
    packets_delivered: int = 0
    packets_dropped: int = 0

    # Valid transitions
    VALID_TRANSITIONS = {
        "CREATED": ["CONFIGURED", "ERROR"],
        "CONFIGURED": ["READY", "ERROR"],
        "READY": ["RUNNING", "STOPPED", "ERROR"],
        "RUNNING": ["STOPPED", "COMPLETED", "ERROR"],
        "STOPPED": ["READY", "ERROR"],
        "COMPLETED": ["CREATED", "ERROR"],
        "ERROR": ["CREATED"],
    }

    def can_transition(self, new_state: str) -> bool:
        return new_state in self.VALID_TRANSITIONS.get(self.state, [])

    def transition(self, new_state: str) -> None:
        if not self.can_transition(new_state):
            raise SimulationError(
                f"Invalid state transition: {self.state} -> {new_state}"
            )
        self.state = new_state


class SimulationOrchestrator:
    """Unified simulation controller."""

    def __init__(self) -> None:
        self.topology_engine = TopologyEngine()
        self.forwarding_engine = ForwardingEngine(self.topology_engine)
        self.port_manager = PortConfigurationManager()
        self.history_engine = HistoryEngine()
        self.pcap_engine = PCAPEngine()
        self.packet_generator = PacketGenerationEngine()
        self.packet_processor = PacketProcessingEngine(
            self.topology_engine,
            self.forwarding_engine,
            self.port_manager,
            self.history_engine,
        )
        self.state = SimulationState()
        self._results: list[PacketResult] = []
        self._pcap_captures: list = []

    # -- Initialization and configuration --

    def initialize(self, simulation_id: str = "default") -> str:
        """Initialize a new simulation."""
        self.state = SimulationState(simulation_id=simulation_id, state="CREATED")
        self._results = []
        self.history_engine.clear()
        self.pcap_engine.clear()
        return self.state.simulation_id

    def load_network(self, topology: Topology) -> None:
        """Load a network configuration into the simulation."""
        if self.state.state not in ("CREATED", "CONFIGURED", "STOPPED", "COMPLETED", "ERROR"):
            raise SimulationError(
                f"Cannot load network in state {self.state.state}"
            )
        self.topology_engine.topology = topology
        self.forwarding_engine.clear_all_mac_tables()
        self.state.config_loaded = True
        self.state.transition("CONFIGURED")

    def validate_topology(self) -> None:
        """Validate the topology before simulation execution."""
        if not self.state.config_loaded:
            raise SimulationError("No network configuration loaded")
        self.topology_engine.validate_before_simulation()
        self.state.topology_validated = True
        self.state.transition("READY")

    # -- Simulation control --

    def start(self) -> None:
        """Start the simulation."""
        if self.state.state not in ("READY", "STOPPED"):
            raise SimulationError(
                f"Cannot start simulation in state {self.state.state}"
            )
        self.state.transition("RUNNING")

    def stop(self) -> None:
        """Stop the simulation."""
        if self.state.state != "RUNNING":
            raise SimulationError(
                f"Cannot stop simulation in state {self.state.state}"
            )
        self.state.transition("STOPPED")

    def reset(self) -> None:
        """Reset the simulation, clearing transient state.

        Persistent network configuration is preserved. MAC learning tables,
        packet history, and event history are cleared.
        """
        self.forwarding_engine.clear_all_mac_tables()
        self.history_engine.clear()
        self.pcap_engine.clear()
        self._results = []
        self.state = SimulationState(simulation_id=self.state.simulation_id,
                                     state="CREATED",
                                     config_loaded=self.state.config_loaded,
                                     topology_validated=False)
        return

    # -- Packet generation and processing --

    def generate_packet(self, src_mac: str = "00:00:00:00:00:01",
                        dst_mac: str = "00:00:00:00:00:02",
                        ethertype: int = 0x0800,
                        payload: bytes = b"",
                        packet_id: Optional[str] = None) -> EthernetFrame:
        """Generate an EthernetFrame for simulation."""
        from .models import EthernetFrame
        return self.packet_generator.generate_packet(
            packet_id=packet_id, src_mac=src_mac, dst_mac=dst_mac,
            ethertype=ethertype, payload=payload,
        )

    def process_packet(self, frame: EthernetFrame, source_device: str,
                       source_port: str, dst_mac: Optional[str] = None,
                       packet_id: Optional[str] = None) -> PacketResult:
        """Process a single packet through the complete switching pipeline.

        Raises:
            SimulationError: If simulation is not running.
        """
        if self.state.state != "RUNNING":
            raise SimulationError(
                f"Cannot process packet: simulation is {self.state.state}"
            )

        seq = self.state.packets_processed
        result = self.packet_processor.process(
            frame=frame,
            source_device=source_device,
            source_port=source_port,
            dst_mac=dst_mac,
            simulation_id=self.state.simulation_id,
            packet_id=packet_id,
            seq=seq,
        )

        self._results.append(result)
        self.state.packets_processed += 1
        if result.delivered:
            self.state.packets_delivered += 1
        if result.dropped:
            self.state.packets_dropped += 1

        # Stay in RUNNING state so multiple packets can be processed
        # in a single simulation run. Transition to COMPLETED only via
        # an explicit stop_simulation() or when the caller decides the
        # simulation is finished.

        return result

    # -- Inspection --

    def get_simulation_state(self) -> dict:
        """Return the current simulation state."""
        return {
            "state": self.state.state,
            "simulation_id": self.state.simulation_id,
            "config_loaded": self.state.config_loaded,
            "topology_validated": self.state.topology_validated,
            "packets_processed": self.state.packets_processed,
            "packets_delivered": self.state.packets_delivered,
            "packets_dropped": self.state.packets_dropped,
        }

    def inspect_topology(self) -> dict:
        """Return the current topology inspection."""
        return self.topology_engine.inspect_topology()

    def inspect_vlans(self) -> dict:
        """Return VLAN configuration."""
        topo = self.topology_engine.topology
        return {
            vid: {"name": vlan.name, "member_ports": sorted(vlan.member_ports)}
            for vid, vlan in topo.vlans.items()
        }

    def inspect_switches(self) -> dict:
        """Return switch information."""
        return self.topology_engine.get_switches()

    def inspect_ports(self, device_id: str) -> dict:
        """Return port information for a device."""
        dev = self.topology_engine.get_device(device_id)
        return {
            pid: {
                "type": port.port_type,
                "access_vlan": port.access_vlan,
                "allowed_vlans": sorted(port.allowed_vlans),
            } for pid, port in dev.ports.items()
        }

    def get_mac_table(self, switch_id: str) -> dict:
        """Return the MAC forwarding table for a switch."""
        return self.forwarding_engine.get_mac_table(switch_id)

    # -- History retrieval --

    def get_packet_history(self) -> list:
        """Return all packet history entries."""
        return self.history_engine.get_packet_history(self.state.simulation_id)

    def get_event_history(self) -> list:
        """Return all events for the current simulation."""
        return self.history_engine.get_events(self.state.simulation_id)

    def get_events_by_type(self, event_type: str) -> list:
        """Return events of a specific type."""
        return self.history_engine.get_events_by_type(
            self.state.simulation_id, event_type
        )

    def get_drop_reason(self, packet_id: str) -> Optional[str]:
        """Return the drop reason for a packet."""
        return self.history_engine.get_drop_reason(packet_id)

    def get_forwarding_trace(self, packet_id: str) -> list:
        """Return the forwarding decision trace for a packet."""
        return self.history_engine.get_forwarding_trace(packet_id)

    # -- PCAP export --

    def export_pcap(self, path: str,
                    include_tagged: bool = True,
                    include_untagged: bool = True) -> dict:
        """Export captured packets to a Wireshark-compatible PCAP file."""
        return self.pcap_engine.export_pcap(
            path=path,
            results=self._results,
            include_tagged=include_tagged,
            include_untagged=include_untagged,
        )

    def get_results(self) -> list:
        """Return all packet processing results."""
        return list(self._results)

    def get_result(self, packet_id: str) -> Optional[PacketResult]:
        """Return a single result by packet ID."""
        for r in self._results:
            if r.packet_id == packet_id:
                return r
        return None


__all__ = [
    "SimulationState",
    "SimulationOrchestrator",
]
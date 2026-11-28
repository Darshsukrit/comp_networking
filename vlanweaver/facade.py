"""Backend Application Facade.

Stable public Python API for the VLANWeaver backend. The future frontend
(Anti) will consume these interfaces without needing to understand the
internal networking logic.

All networking behavior belongs in the backend. The frontend must not need
to construct raw Ethernet frames, implement VLAN tagging, implement switching,
implement MAC learning, implement trunk filtering, or reimplement packet
forwarding.
"""

from __future__ import annotations

from typing import Optional

from .models import (
    EthernetFrame, MACAddress, PacketResult, ForwardingDecision,
    Topology, VLAN, Port, Device, Link,
)
from .exceptions import VLANWeaverError
from .config import (
    NetworkConfigurationManager, NetworkConfig, PortConfig,
    DeviceConfig, LinkConfig, VLANConfig,
)
from .topology import TopologyEngine
from .switching import ForwardingEngine, MACLearningTable
from .ports import PortConfigurationManager
from .packet import PacketGenerationEngine, PacketProcessingEngine
from .history import HistoryEngine
from .pcap import PCAPEngine
from .simulation import SimulationOrchestrator, SimulationState


class VLANWeaverBackend:
    """Backend application facade — the public API for frontend integration.

    Provides stable, documented interfaces for:
        - Network configuration (create, load, save, validate)
        - Topology management (devices, switches, ports, links, VLANs)
        - Packet generation and processing
        - Simulation orchestration (start, stop, reset)
        - Observability (packet history, event history, MAC tables)
        - PCAP export
    """

    def __init__(self) -> None:
        self.orchestrator = SimulationOrchestrator()
        self.config_manager = NetworkConfigurationManager()
        self._last_result: Optional[PacketResult] = None

    # =======================================================================
    # Network Configuration
    # =======================================================================

    def create_network(self) -> NetworkConfig:
        """Create a new empty network configuration."""
        return self.config_manager.create_empty()

    def add_vlan(self, config: NetworkConfig, vid: int, name: str) -> None:
        """Add a VLAN definition to a network configuration."""
        config.vlans.append(VLANConfig(vid=vid, name=name))

    def add_device(self, config: NetworkConfig, device_id: str,
                   device_type: str, mac_address: str) -> None:
        """Add a device definition to a network configuration."""
        config.devices.append(DeviceConfig(
            device_id=device_id,
            device_type=device_type,
            mac_address=mac_address,
        ))

    def add_port(self, config: NetworkConfig, device_id: str, port_id: str,
                 port_type: str = "access", access_vlan: Optional[int] = None,
                 allowed_vlans: Optional[list] = None) -> None:
        """Add a port definition to a device in a network configuration."""
        for dev in config.devices:
            if dev.device_id == device_id:
                dev.ports.append(PortConfig(
                    port_id=port_id,
                    device_id=device_id,
                    port_type=port_type,
                    access_vlan=access_vlan,
                    allowed_vlans=allowed_vlans or [],
                ))
                return
        raise VLANWeaverError(f"Device {device_id} not found in configuration")

    def add_link(self, config: NetworkConfig, link_id: str,
                 endpoint_a_device: str, endpoint_a_port: str,
                 endpoint_b_device: str, endpoint_b_port: str,
                 link_type: str = "access") -> None:
        """Add a link definition to a network configuration."""
        config.links.append(LinkConfig(
            link_id=link_id,
            endpoint_a_device=endpoint_a_device,
            endpoint_a_port=endpoint_a_port,
            endpoint_b_device=endpoint_b_device,
            endpoint_b_port=endpoint_b_port,
            link_type=link_type,
        ))

    def validate_network(self, config: NetworkConfig) -> None:
        """Validate a network configuration.

        Raises:
            ValidationError: If the configuration is invalid.
        """
        from .config import ConfigValidator
        ConfigValidator(config).validate()

    def save_network(self, config: NetworkConfig, path: str) -> None:
        """Save a network configuration to a JSON file."""
        from .config import ConfigPersistence
        ConfigPersistence.save_to_file(config, path)

    def load_network(self, path: str) -> NetworkConfig:
        """Load a network configuration from a JSON file.

        This is file-based configuration loading. Use :meth:`load_topology`
        to load an already-constructed :class:`Topology` object into the
        simulation orchestrator.
        """
        return NetworkConfigurationManager().load(path)

    def config_to_topology(self, config: NetworkConfig) -> Topology:
        """Convert a validated network configuration to a Topology."""
        mgr = NetworkConfigurationManager()
        mgr.config = config
        return mgr.to_topology()

    # =======================================================================
    # Simulation
    # =======================================================================

    def initialize_simulation(self, simulation_id: str = "default") -> str:
        """Initialize a new simulation."""
        return self.orchestrator.initialize(simulation_id)

    def load_topology(self, topology: Topology) -> None:
        """Load a topology into the simulation.

        Wraps :meth:`SimulationOrchestrator.load_network`. Use
        :meth:`load_network` to load from a JSON file path instead.
        """
        self.orchestrator.load_network(topology)

    def validate_topology(self) -> None:
        """Validate the loaded topology."""
        self.orchestrator.validate_topology()

    def start_simulation(self) -> None:
        """Start the simulation."""
        self.orchestrator.start()

    def stop_simulation(self) -> None:
        """Stop the simulation."""
        self.orchestrator.stop()

    def reset_simulation(self) -> None:
        """Reset the simulation (clears transient state, preserves config)."""
        self.orchestrator.reset()

    def get_simulation_state(self) -> dict:
        """Return the current simulation state."""
        return self.orchestrator.get_simulation_state()

    # =======================================================================
    # Packet generation and processing
    # =======================================================================

    def generate_packet(self, src_mac: str = "00:00:00:00:00:01",
                        dst_mac: str = "00:00:00:00:00:02",
                        ethertype: int = 0x0800,
                        payload: bytes = b"",
                        packet_id: Optional[str] = None) -> EthernetFrame:
        """Generate an EthernetFrame for simulation."""
        return self.orchestrator.generate_packet(
            src_mac=src_mac, dst_mac=dst_mac, ethertype=ethertype,
            payload=payload, packet_id=packet_id,
        )

    def process_packet(self, frame: EthernetFrame, source_device: str,
                       source_port: str, dst_mac: Optional[str] = None,
                       packet_id: Optional[str] = None) -> PacketResult:
        """Process a packet through the complete switching pipeline.

        Returns a PacketResult with full forwarding trace, delivery status,
        and drop reason if applicable.
        """
        result = self.orchestrator.process_packet(
            frame=frame, source_device=source_device,
            source_port=source_port, dst_mac=dst_mac,
            packet_id=packet_id,
        )
        self._last_result = result
        return result

    def get_last_result(self) -> Optional[PacketResult]:
        """Return the most recent packet processing result."""
        return self._last_result

    # =======================================================================
    # Inspection
    # =======================================================================

    def inspect_topology(self) -> dict:
        """Return the current topology inspection."""
        return self.orchestrator.inspect_topology()

    def inspect_vlans(self) -> dict:
        """Return VLAN configuration."""
        return self.orchestrator.inspect_vlans()

    def inspect_switches(self) -> dict:
        """Return switch information."""
        return self.orchestrator.inspect_switches()

    def inspect_ports(self, device_id: str) -> dict:
        """Return port information for a device."""
        return self.orchestrator.inspect_ports(device_id)

    def get_mac_table(self, switch_id: str) -> dict:
        """Return the MAC forwarding table for a switch."""
        return self.orchestrator.get_mac_table(switch_id)

    # =======================================================================
    # Observability
    # =======================================================================

    def get_packet_history(self) -> list:
        """Return all packet history entries for the current simulation."""
        return self.orchestrator.get_packet_history()

    def get_event_history(self) -> list:
        """Return all events for the current simulation."""
        return self.orchestrator.get_event_history()

    def get_events_by_type(self, event_type: str) -> list:
        """Return events of a specific type."""
        return self.orchestrator.get_events_by_type(event_type)

    def get_drop_reason(self, packet_id: str) -> Optional[str]:
        """Return the drop reason for a packet."""
        return self.orchestrator.get_drop_reason(packet_id)

    def get_forwarding_trace(self, packet_id: str) -> list:
        """Return the forwarding decision trace for a packet."""
        return self.orchestrator.get_forwarding_trace(packet_id)

    # =======================================================================
    # PCAP export
    # =======================================================================

    def export_pcap(self, path: str,
                    include_tagged: bool = True,
                    include_untagged: bool = True) -> dict:
        """Export captured packets to a Wireshark-compatible PCAP file."""
        return self.orchestrator.export_pcap(
            path=path,
            include_tagged=include_tagged,
            include_untagged=include_untagged,
        )

    def verify_pcap(self, path: str) -> dict:
        """Verify PCAP file structure independently."""
        return self.orchestrator.pcap_engine.verify_pcap_structure(path)

    def read_pcap(self, path: str) -> list:
        """Read back a PCAP file using Scapy."""
        return self.orchestrator.pcap_engine.read_back(path)


__all__ = [
    "VLANWeaverBackend",
]
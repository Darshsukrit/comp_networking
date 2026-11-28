"""VLANWeaver — IEEE 802.1Q VLAN Tagging & Inter-VLAN Trunking Packet Router.

Backend package for a software-based campus VLAN simulation.

Public API:
    VLANWeaverBackend — stable facade for frontend integration

Submodules:
    exceptions    — Custom exception hierarchy
    models        — Data models (MACAddress, EthernetFrame, VLANTag, VLAN,
                    Port, Device, Link, Topology, PacketResult)
    ethernet      — Ethernet Frame Engine
    vlan          — IEEE 802.1Q VLAN Engine
    config        — Network Configuration Manager
    topology      — Virtual Topology Engine
    ports         — Access Port Engine, Trunk Port Engine
    switching     — MAC Learning Table, Switching and Forwarding Engine
    packet        — Packet Generation Engine, Packet Processing Engine
    history       — Event and Packet History Engine
    pcap          — PCAP Capture and Export Engine
    simulation    — Simulation Orchestrator
    facade        — Backend Application Facade
    cli           — CLI Interface
"""

from .facade import VLANWeaverBackend
from .models import (
    MACAddress,
    VLANTag,
    EthernetFrame,
    VLAN,
    Port,
    Device,
    Link,
    Topology,
    PacketResult,
    ForwardingDecision,
    BROADCAST_MAC,
)
from .exceptions import (
    VLANWeaverError,
    ValidationError,
    TopologyError,
    VLANError,
    PortError,
    FrameError,
    SwitchingError,
    SimulationError,
    PCAPError,
)
from .config import (
    NetworkConfigurationManager,
    NetworkConfig,
    PortConfig,
    DeviceConfig,
    LinkConfig,
    VLANConfig,
)
from .topology import TopologyEngine
from .switching import ForwardingEngine, MACLearningTable
from .ports import AccessPortEngine, TrunkPortEngine, PortConfigurationManager
from .packet import PacketGenerationEngine, PacketProcessingEngine
from .history import HistoryEngine
from .pcap import PCAPEngine
from .simulation import SimulationOrchestrator, SimulationState

__version__ = "1.0.0"

__all__ = [
    "VLANWeaverBackend",
    "MACAddress",
    "VLANTag",
    "EthernetFrame",
    "VLAN",
    "Port",
    "Device",
    "Link",
    "Topology",
    "PacketResult",
    "ForwardingDecision",
    "BROADCAST_MAC",
    "VLANWeaverError",
    "ValidationError",
    "TopologyError",
    "VLANError",
    "PortError",
    "FrameError",
    "SwitchingError",
    "SimulationError",
    "PCAPError",
    "NetworkConfigurationManager",
    "NetworkConfig",
    "PortConfig",
    "DeviceConfig",
    "LinkConfig",
    "VLANConfig",
    "TopologyEngine",
    "ForwardingEngine",
    "MACLearningTable",
    "AccessPortEngine",
    "TrunkPortEngine",
    "PortConfigurationManager",
    "PacketGenerationEngine",
    "PacketProcessingEngine",
    "HistoryEngine",
    "PCAPEngine",
    "SimulationOrchestrator",
    "SimulationState",
    "__version__",
]
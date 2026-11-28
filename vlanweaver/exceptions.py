"""Custom exceptions for the VLANWeaver backend.

Exception hierarchy:
    VLANWeaverError (base)
        ├── ValidationError        -- configuration / input validation failure
        ├── TopologyError          -- topology-related errors
        ├── VLANError              -- VLAN-related errors
        ├── PortError              -- port-related errors
        ├── FrameError             -- Ethernet frame errors
        ├── SwitchingError         -- forwarding errors
        ├── SimulationError        -- simulation state errors
        └── PCAPError              -- PCAP export/read errors
"""


class VLANWeaverError(Exception):
    """Base exception for all VLANWeaver errors."""


class ValidationError(VLANWeaverError):
    """Raised when configuration or input validation fails."""


class TopologyError(VLANWeaverError):
    """Raised for topology-related errors (missing device, invalid link, etc.)."""


class VLANError(VLANWeaverError):
    """Raised for VLAN-related errors (invalid VID, missing VLAN, etc.)."""


class PortError(VLANWeaverError):
    """Raised for port-related errors (invalid port, wrong port type, etc.)."""


class FrameError(VLANWeaverError):
    """Raised for Ethernet frame errors (malformed frame, bad MAC, etc.)."""


class SwitchingError(VLANWeaverError):
    """Raised for forwarding errors (unknown destination, no path, etc.)."""


class SimulationError(VLANWeaverError):
    """Raised for simulation state errors (invalid transition, etc.)."""


class PCAPError(VLANWeaverError):
    """Raised for PCAP export/read errors."""


__all__ = [
    "VLANWeaverError",
    "ValidationError",
    "TopologyError",
    "VLANError",
    "PortError",
    "FrameError",
    "SwitchingError",
    "SimulationError",
    "PCAPError",
]
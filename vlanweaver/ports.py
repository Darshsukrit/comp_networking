"""Port Configuration Manager — Access Port Engine and Trunk Port Engine.

Implements access port behavior (untagged ingress classification, VLAN
membership validation, egress tag removal, explicit tagged-ingress policy)
and trunk port behavior (multiple VLAN membership, allowed VLAN lists,
tagged transmission, tagged reception, VLAN filtering, tag insertion,
tag removal, invalid traffic rejection).

Native VLAN behavior is NOT implemented by default. It is documented as
out of scope and can be added later if explicitly required.
"""

from __future__ import annotations

from typing import Optional

from .exceptions import PortError, VLANError, FrameError
from .models import Port, EthernetFrame, MACAddress
from .vlan import (
    insert_tag, remove_tag, get_vlan_from_frame, is_vlan_tagged,
    encode_tag, decode_tag, STANDARD_TPID, ETHERTYPE_VLAN_TAGGED,
    PRIORITY_TAGGED_VID, RESERVED_VID,
)


# ===========================================================================
# Access Port Engine
# ===========================================================================

class AccessPortEngine:
    """Manages access port behavior for VLAN ingress/egress."""

    @staticmethod
    def classify_ingress(port: Port, frame: EthernetFrame) -> int:
        """Classify ingress traffic on an access port.

        Access ports expect untagged frames. The frame is classified into
        the port's access VLAN.

        Args:
            port: The access port.
            frame: The received EthernetFrame.

        Returns:
            The VLAN ID the frame is classified into.

        Raises:
            PortError: If the port is not an access port.
            VLANError: If the frame is tagged (tagged ingress on access port
                is rejected by default — explicit tagged-ingress policy).
        """
        if not port.is_access():
            raise PortError(f"Port {port.port_id} is not an access port")

        if is_vlan_tagged(frame):
            # Tagged ingress on an access port is rejected by default.
            # This is the explicit tagged-ingress policy: access ports do
            # not accept 802.1Q-tagged frames.
            tag = get_vlan_from_frame(frame)
            vid_str = f"VID={tag.vid}" if tag else "unknown"
            raise VLANError(
                f"Tagged frame rejected on access port {port.port_id} "
                f"(tagged ingress not allowed, {vid_str})"
            )

        if port.access_vlan is None:
            raise PortError(
                f"Access port {port.port_id} has no access VLAN assigned"
            )

        return port.access_vlan

    @staticmethod
    def apply_egress_tagging(port: Port, frame: EthernetFrame, vid: int) -> EthernetFrame:
        """Remove any VLAN tag for egress on an access port.

        Access ports transmit untagged frames. If the frame carries a tag,
        it is removed. The source MAC, destination MAC, and inner EtherType
        are preserved.

        Args:
            port: The access port.
            frame: The EthernetFrame to prepare for egress.
            vid: The VLAN ID (for validation).

        Returns:
            An untagged EthernetFrame.

        Raises:
            PortError: If the port is not an access port or VLAN mismatch.
            VLANError: If tag removal fails.
        """
        if not port.is_access():
            raise PortError(f"Port {port.port_id} is not an access port")

        if port.access_vlan != vid:
            raise PortError(
                f"VLAN {vid} does not match access VLAN {port.access_vlan} "
                f"on port {port.port_id}"
            )

        if is_vlan_tagged(frame):
            untagged, _ = remove_tag(frame)
            return untagged

        return frame


# ===========================================================================
# Trunk Port Engine
# ===========================================================================

class TrunkPortEngine:
    """Manages trunk port behavior for VLAN ingress/egress."""

    @staticmethod
    def classify_ingress(port: Port, frame: EthernetFrame) -> int:
        """Classify ingress traffic on a trunk port.

        Trunk ports expect tagged frames. The VLAN ID is extracted from the
        802.1Q tag. If the frame is untagged, it is rejected (native VLAN
        is not implemented).

        Args:
            port: The trunk port.
            frame: The received EthernetFrame.

        Returns:
            The VLAN ID from the tag.

        Raises:
            PortError: If the port is not a trunk port.
            VLANError: If the frame is untagged or the tag is invalid.
        """
        if not port.is_trunk():
            raise PortError(f"Port {port.port_id} is not a trunk port")

        if not is_vlan_tagged(frame):
            raise VLANError(
                f"Untagged frame rejected on trunk port {port.port_id} "
                f"(native VLAN not implemented)"
            )

        tag = get_vlan_from_frame(frame)
        if tag is None:
            raise VLANError(
                f"Malformed VLAN tag on trunk port {port.port_id}"
            )

        vid = tag.vid
        if vid == PRIORITY_TAGGED_VID:
            raise VLANError(
                f"Priority-tagged frame (VID=0) rejected on trunk port "
                f"{port.port_id}"
            )
        if vid == RESERVED_VID:
            raise VLANError(
                f"Reserved VID 4095 rejected on trunk port {port.port_id}"
            )

        # VLAN filtering: check allowed VLAN list
        if vid not in port.allowed_vlans:
            raise VLANError(
                f"VLAN {vid} not in allowed VLAN list on trunk port "
                f"{port.port_id}: {sorted(port.allowed_vlans)}"
            )

        return vid

    @staticmethod
    def apply_egress_tagging(port: Port, frame: EthernetFrame, vid: int,
                             pcp: int = 0, dei: int = 0) -> EthernetFrame:
        """Apply VLAN tagging for egress on a trunk port.

        Trunk ports transmit tagged frames. If the frame is already tagged
        with the correct VLAN, it passes through. If untagged, a tag is
        inserted.

        Args:
            port: The trunk port.
            frame: The EthernetFrame to prepare for egress.
            vid: The VLAN ID to tag with.
            pcp: Priority Code Point (default 0).
            dei: Drop Eligible Indicator (default 0).

        Returns:
            A VLAN-tagged EthernetFrame.

        Raises:
            PortError: If the port is not a trunk port or VLAN not allowed.
            VLANError: If tag insertion fails.
        """
        if not port.is_trunk():
            raise PortError(f"Port {port.port_id} is not a trunk port")

        if vid not in port.allowed_vlans:
            raise PortError(
                f"VLAN {vid} not in allowed VLAN list on trunk port "
                f"{port.port_id}"
            )

        if is_vlan_tagged(frame):
            existing_tag = get_vlan_from_frame(frame)
            if existing_tag is not None and existing_tag.vid == vid:
                # Already tagged with the correct VLAN — pass through
                return frame
            # Tagged with a different VLAN — replace the tag
            # Remove old tag, then insert new one
            from .vlan import remove_tag as _remove_tag
            untagged, _ = _remove_tag(frame)
            return insert_tag(untagged, pcp, dei, vid, STANDARD_TPID)

        # Untagged frame — insert tag
        return insert_tag(frame, pcp, dei, vid, STANDARD_TPID)


# ===========================================================================
# Port Configuration Manager (combined)
# ===========================================================================

class PortConfigurationManager:
    """Unified port configuration manager that dispatches to the correct
    engine based on port type."""

    def __init__(self) -> None:
        self.access_engine = AccessPortEngine()
        self.trunk_engine = TrunkPortEngine()

    def classify_ingress(self, port: Port, frame: EthernetFrame) -> int:
        """Classify ingress traffic on a port based on its type."""
        if port.is_access():
            return AccessPortEngine.classify_ingress(port, frame)
        if port.is_trunk():
            return TrunkPortEngine.classify_ingress(port, frame)
        raise PortError(f"Unknown port type: {port.port_type}")

    def apply_egress_tagging(self, port: Port, frame: EthernetFrame, vid: int,
                             pcp: int = 0, dei: int = 0) -> EthernetFrame:
        """Apply egress tagging/untagging based on port type."""
        if port.is_access():
            return AccessPortEngine.apply_egress_tagging(port, frame, vid)
        if port.is_trunk():
            return TrunkPortEngine.apply_egress_tagging(port, frame, vid, pcp, dei)
        raise PortError(f"Unknown port type: {port.port_type}")

    def validate_frame_on_port(self, port: Port, frame: EthernetFrame) -> None:
        """Validate that a frame can ingress on a port without classifying.

        Returns None if valid; raises an exception if the frame is rejected.
        """
        self.classify_ingress(port, frame)


__all__ = [
    "AccessPortEngine",
    "TrunkPortEngine",
    "PortConfigurationManager",
]
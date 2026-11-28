"""Packet Generation Engine and Packet Processing Engine.

Implements the complete end-to-end packet-processing lifecycle:

    SOURCE DEVICE
    -> SOURCE ACCESS PORT
    -> INGRESS VALIDATION
    -> VLAN CLASSIFICATION
    -> LINK TRANSMISSION (to first switch)
    -> REMOTE SWITCH INGRESS (tag removal if trunk)
    -> REMOTE VLAN CLASSIFICATION
    -> SOURCE MAC LEARNING (on the switch)
    -> DESTINATION LOOKUP + FORWARDING DECISION (on the switch)
    -> EGRESS PORT SELECTION
    -> VLAN TAGGING OR UNTAGGING
    -> LINK TRANSMISSION
    -> REMOTE DEVICE INGRESS (switch or end device)
    -> DESTINATION DELIVERY (end device) or REMOTE FORWARDING (switch)

Every stage invokes the actual corresponding implementation. The pipeline
is not a collection of simulated log messages — it uses real in-memory
packet representations and forwarding behavior.

Forwarding decisions are made ONLY on switches, never on end devices.
End devices are sources and destinations only.

Deterministic forwarding safeguards prevent infinite loops: a packet is
never forwarded back out its ingress port, and each hop is tracked via a
work queue with a maximum hop count.
"""

from __future__ import annotations

import uuid
from typing import Optional

from .exceptions import (
    SwitchingError, VLANError, PortError, FrameError, SimulationError,
    TopologyError,
)
from .models import (
    EthernetFrame, MACAddress, PacketResult, ForwardingDecision,
    BROADCAST_MAC,
)
from .topology import TopologyEngine
from .switching import ForwardingEngine
from .ports import PortConfigurationManager
from .vlan import (
    insert_tag, remove_tag, get_vlan_from_frame, is_vlan_tagged,
    ETHERTYPE_VLAN_TAGGED, STANDARD_TPID,
)
from .history import HistoryEngine


class PacketGenerationEngine:
    """Generates Ethernet frames for simulation traffic."""

    @staticmethod
    def generate_packet(packet_id: Optional[str] = None,
                        src_mac: str = "00:00:00:00:00:01",
                        dst_mac: str = "00:00:00:00:00:02",
                        ethertype: int = 0x0800,
                        payload: bytes = b"") -> EthernetFrame:
        """Generate an EthernetFrame for simulation.

        Args:
            packet_id: Optional packet identifier (auto-generated if not given).
            src_mac: Source MAC address string.
            dst_mac: Destination MAC address string.
            ethertype: EtherType (default 0x0800 IPv4).
            payload: Frame payload bytes.

        Returns:
            A new EthernetFrame.
        """
        if not MACAddress.is_valid(src_mac):
            raise FrameError(f"Invalid source MAC: {src_mac}")
        if not MACAddress.is_valid(dst_mac):
            raise FrameError(f"Invalid destination MAC: {dst_mac}")

        return EthernetFrame(
            dst_mac=MACAddress(dst_mac),
            src_mac=MACAddress(src_mac),
            ethertype=ethertype,
            payload=payload,
        )


class PacketProcessingEngine:
    """Processes a packet through the complete switching pipeline.

    The engine coordinates topology, ports, switching, and VLAN engines
    to make real forwarding decisions. Each stage is traced in the
    PacketResult.

    Forwarding decisions are made exclusively on switches. End devices
    are treated as sources and destinations only.
    """

    MAX_HOPS = 16  # Deterministic safeguard against forwarding loops

    def __init__(self, topology_engine: TopologyEngine,
                 forwarding_engine: ForwardingEngine,
                 port_manager: PortConfigurationManager,
                 history_engine: HistoryEngine) -> None:
        self.topology_engine = topology_engine
        self.forwarding_engine = forwarding_engine
        self.port_manager = port_manager
        self.history_engine = history_engine

    def process(self, frame: EthernetFrame, source_device: str,
                source_port: str, dst_mac: Optional[str] = None,
                simulation_id: str = "default",
                packet_id: Optional[str] = None,
                seq: int = 0) -> PacketResult:
        """Process a packet end-to-end through the switching pipeline.

        Args:
            frame: The EthernetFrame to process.
            source_device: The device the packet originates from.
            source_port: The port on the source device.
            dst_mac: Destination MAC (defaults to frame's dst_mac).
            simulation_id: Simulation identifier for event history.
            packet_id: Packet identifier (auto-generated if not given).
            seq: Deterministic sequence number for event ordering.

        Returns:
            A PacketResult with full processing trace.
        """
        if packet_id is None:
            packet_id = str(uuid.uuid4())
        if dst_mac is None:
            dst_mac = str(frame.dst_mac)

        result = PacketResult(
            packet_id=packet_id,
            source_device=source_device,
            destination_device=None,
            src_mac=MACAddress(str(frame.src_mac)),
            dst_mac=MACAddress(dst_mac),
            ingress_switch="",
            ingress_port=source_port,
            assigned_vlan=None,
            frame=frame,
        )

        is_broadcast = (dst_mac == BROADCAST_MAC)
        is_multicast = dst_mac.startswith("01:00:5E") or dst_mac.startswith("01:80:C2")

        topology = self.topology_engine.topology

        # -- Stage: SOURCE DEVICE --
        self._trace(result, simulation_id, seq, "source_device", source_device,
                    source_port, None, "generated",
                    f"Packet {packet_id} generated on {source_device}:{source_port}")
        seq += 1

        # Validate source device exists
        try:
            src_dev = topology.get_device(source_device)
        except TopologyError as e:
            result.dropped = True
            result.drop_reason = f"Source device not found: {e}"
            self._trace(result, simulation_id, seq, "error", source_device,
                        source_port, None, "dropped", str(e))
            self.history_engine.record(result, simulation_id, seq)
            return result
        except Exception as e:  # pragma: no cover - safety net for unexpected types
            result.dropped = True
            result.drop_reason = f"Source device not found: {e}"
            self._trace(result, simulation_id, seq, "error", source_device,
                        source_port, None, "dropped", str(e))
            self.history_engine.record(result, simulation_id, seq)
            return result

        # Validate source port exists
        try:
            src_port = src_dev.get_port(source_port)
        except TopologyError as e:
            result.dropped = True
            result.drop_reason = f"Source port not found: {e}"
            self._trace(result, simulation_id, seq, "error", source_device,
                        source_port, None, "dropped", str(e))
            self.history_engine.record(result, simulation_id, seq)
            return result
        except Exception as e:  # pragma: no cover - safety net for unexpected types
            result.dropped = True
            result.drop_reason = f"Source port not found: {e}"
            self._trace(result, simulation_id, seq, "error", source_device,
                        source_port, None, "dropped", str(e))
            self.history_engine.record(result, simulation_id, seq)
            return result

        # -- Stage: INGRESS VALIDATION (source port) --
        try:
            self.port_manager.validate_frame_on_port(src_port, frame)
        except (VLANError, PortError, FrameError) as e:
            result.dropped = True
            result.drop_reason = f"Ingress validation failed: {e}"
            self._trace(result, simulation_id, seq, "ingress_validation",
                        source_device, source_port, None, "dropped", str(e))
            self.history_engine.record(result, simulation_id, seq)
            return result

        self._trace(result, simulation_id, seq, "ingress_validation",
                    source_device, source_port, None, "passed",
                    "Frame passed ingress validation on source port")
        seq += 1

        # -- Stage: VLAN CLASSIFICATION (source port) --
        try:
            assigned_vlan = self.port_manager.classify_ingress(src_port, frame)
        except (VLANError, PortError) as e:
            result.dropped = True
            result.drop_reason = f"VLAN classification failed: {e}"
            self._trace(result, simulation_id, seq, "vlan_classification",
                        source_device, source_port, None, "dropped", str(e))
            self.history_engine.record(result, simulation_id, seq)
            return result

        result.assigned_vlan = assigned_vlan
        self._trace(result, simulation_id, seq, "vlan_classification",
                    source_device, source_port, assigned_vlan, "classified",
                    f"Frame classified into VLAN {assigned_vlan}")
        seq += 1

        # -- Find the link from the source port to the first switch --
        first_link = self._find_link_from_port(topology, source_device, source_port)
        if first_link is None:
            result.dropped = True
            result.drop_reason = f"No link from source port {source_device}:{source_port}"
            self._trace(result, simulation_id, seq, "egress_port_selection",
                        source_device, source_port, assigned_vlan, "dropped",
                        "No egress link from source port")
            self.history_engine.record(result, simulation_id, seq)
            return result

        first_remote_device, first_remote_port = first_link.other_endpoint(
            source_device, source_port
        )

        # -- Stage: LINK TRANSMISSION (source → first switch) --
        result.trunk_crossings += 1 if first_link.link_type == "trunk" else 0
        self._trace(result, simulation_id, seq, "link_transmission",
                    source_device, source_port, assigned_vlan, "transmitted",
                    f"Frame transmitted on link {first_link.link_id} "
                    f"({first_link.link_type}) to {first_remote_device}:{first_remote_port}")
        seq += 1

        # -- Stage: REMOTE SWITCH INGRESS (first switch) --
        try:
            first_switch_dev = topology.get_device(first_remote_device)
        except TopologyError:
            result.dropped = True
            result.drop_reason = f"Remote device {first_remote_device} not found"
            self._trace(result, simulation_id, seq, "remote_ingress",
                        first_remote_device, first_remote_port, assigned_vlan, "dropped",
                        "Remote device not found")
            self.history_engine.record(result, simulation_id, seq)
            return result

        if first_switch_dev.device_type != "switch":
            result.dropped = True
            result.drop_reason = f"First hop {first_remote_device} is not a switch"
            self._trace(result, simulation_id, seq, "remote_ingress",
                        first_remote_device, first_remote_port, assigned_vlan, "dropped",
                        "First hop is not a switch")
            self.history_engine.record(result, simulation_id, seq)
            return result

        result.ingress_switch = first_remote_device
        result.ingress_port = first_remote_port

        # Decode tag if the first link is a trunk
        current_frame = frame
        current_vlan = assigned_vlan
        current_switch = first_remote_device
        current_port = first_remote_port

        if first_link.link_type == "trunk":
            try:
                untagged_frame, trunk_tag = remove_tag(current_frame)
                current_frame = untagged_frame
                current_vlan = trunk_tag.vid
                result.tagging_operations.append({
                    "switch": first_remote_device,
                    "port": first_remote_port,
                    "operation": "untag_on_ingress",
                    "vlan": current_vlan,
                })
                self._trace(result, simulation_id, seq, "remote_ingress",
                            first_remote_device, first_remote_port, current_vlan, "untagged",
                            f"Removed trunk tag, VLAN {current_vlan}")
            except VLANError as e:
                result.dropped = True
                result.drop_reason = f"First switch ingress tag removal failed: {e}"
                self._trace(result, simulation_id, seq, "remote_ingress",
                            first_remote_device, first_remote_port, assigned_vlan, "dropped", str(e))
                self.history_engine.record(result, simulation_id, seq)
                return result
        else:
            self._trace(result, simulation_id, seq, "remote_ingress",
                        first_remote_device, first_remote_port, current_vlan, "received",
                        "Frame received on access port")

        seq += 1

        # -- Stage: REMOTE VLAN CLASSIFICATION (first switch) --
        # For trunk ports, the VLAN ID is already known from the tag that was
        # removed on ingress. Only access ports need classification.
        if first_link.link_type == "trunk":
            # current_vlan already set from trunk_tag.vid above
            self._trace(result, simulation_id, seq, "remote_vlan_classification",
                        first_remote_device, first_remote_port, current_vlan, "classified",
                        f"VLAN {current_vlan} from trunk tag on first switch")
        else:
            first_switch_port_obj = first_switch_dev.get_port(first_remote_port)
            try:
                classified_vlan = self.port_manager.classify_ingress(
                    first_switch_port_obj, current_frame
                )
            except (VLANError, PortError) as e:
                result.dropped = True
                result.drop_reason = f"Remote VLAN classification failed: {e}"
                self._trace(result, simulation_id, seq, "remote_vlan_classification",
                            first_remote_device, first_remote_port, current_vlan, "dropped", str(e))
                self.history_engine.record(result, simulation_id, seq)
                return result

            current_vlan = classified_vlan
            self._trace(result, simulation_id, seq, "remote_vlan_classification",
                        first_remote_device, first_remote_port, current_vlan, "classified",
                        f"Frame classified into VLAN {classified_vlan} on first switch")
        seq += 1

        # -- Stage: SOURCE MAC LEARNING (first switch, not the end device) --
        self.forwarding_engine.learn_source_mac(
            first_remote_device, str(current_frame.src_mac), current_vlan,
            first_remote_port
        )
        self._trace(result, simulation_id, seq, "mac_learning",
                    first_remote_device, first_remote_port, current_vlan, "learned",
                    f"Learned source MAC {current_frame.src_mac} on port {first_remote_port} VLAN {current_vlan}")
        seq += 1

        # -- Forwarding loop (switch-to-switch via work queue) --
        # Each work item: (switch_id, ingress_port, vlan_id, frame)
        # Forwarding decisions are made only on switches.
        work_items = [(current_switch, current_port, current_vlan, current_frame)]
        hops = 0

        while work_items and hops < self.MAX_HOPS:
            hops += 1
            current_switch, current_port, current_vlan, current_frame = work_items.pop(0)

            # -- Stage: DESTINATION LOOKUP + FORWARDING DECISION (on the switch) --
            decision = self.forwarding_engine.make_forwarding_decision(
                current_switch, current_port, dst_mac, current_vlan,
                is_broadcast=is_broadcast, is_multicast=is_multicast,
            )
            result.add_forwarding_decision(decision)

            if decision.action == "drop":
                result.dropped = True
                result.drop_reason = decision.reason
                self._trace(result, simulation_id, seq, "forwarding_decision",
                            current_switch, current_port, current_vlan, "dropped",
                            decision.reason)
                self.history_engine.record(result, simulation_id, seq)
                return result

            # -- Stage: EGRESS PORT SELECTION --
            if decision.action == "flood":
                egress_ports = self._get_flood_ports(
                    topology, current_switch, current_port, current_vlan
                )
            else:
                egress_ports = [decision.target_port]

            # Process each egress port
            for egress_port in egress_ports:
                egress_link = self._find_link_from_port(
                    topology, current_switch, egress_port
                )
                if egress_link is None:
                    continue  # No link — skip this egress path

                egress_remote_device, egress_remote_port = egress_link.other_endpoint(
                    current_switch, egress_port
                )

                # Get the egress port object on the current switch
                try:
                    egress_port_obj = topology.get_device(current_switch).get_port(egress_port)
                except TopologyError:
                    continue

                link_type = egress_link.link_type

                # -- Stage: VLAN TAGGING OR UNTAGGING --
                try:
                    if link_type == "trunk":
                        tagged_frame = self.port_manager.apply_egress_tagging(
                            egress_port_obj, current_frame, current_vlan,
                            pcp=0, dei=0
                        )
                        result.tagging_operations.append({
                            "switch": current_switch,
                            "port": egress_port,
                            "operation": "tag",
                            "vlan": current_vlan,
                            "tpid": f"0x{STANDARD_TPID:04X}",
                        })
                        self._trace(result, simulation_id, seq, "egress_tagging",
                                    current_switch, egress_port, current_vlan, "tagged",
                                    f"Tagged frame with VLAN {current_vlan} for trunk egress")
                    else:
                        untagged_frame = self.port_manager.apply_egress_tagging(
                            egress_port_obj, current_frame, current_vlan
                        )
                        tagged_frame = untagged_frame
                        result.tagging_operations.append({
                            "switch": current_switch,
                            "port": egress_port,
                            "operation": "untag",
                            "vlan": current_vlan,
                        })
                        self._trace(result, simulation_id, seq, "egress_tagging",
                                    current_switch, egress_port, current_vlan, "untagged",
                                    f"Removed VLAN tag for access port egress")
                except (VLANError, PortError) as e:
                    result.dropped = True
                    result.drop_reason = f"Egress tagging failed: {e}"
                    self._trace(result, simulation_id, seq, "egress_tagging",
                                current_switch, egress_port, current_vlan, "dropped", str(e))
                    self.history_engine.record(result, simulation_id, seq)
                    return result

                seq += 1

                # -- Stage: LINK TRANSMISSION --
                result.trunk_crossings += 1 if link_type == "trunk" else 0
                self._trace(result, simulation_id, seq, "link_transmission",
                            current_switch, egress_port, current_vlan, "transmitted",
                            f"Frame transmitted on link {egress_link.link_id} "
                            f"({link_type}) to {egress_remote_device}:{egress_remote_port}")
                seq += 1

                # -- Stage: REMOTE DEVICE INGRESS --
                try:
                    next_dev = topology.get_device(egress_remote_device)
                except TopologyError:
                    result.dropped = True
                    result.drop_reason = f"Remote device {egress_remote_device} not found"
                    self._trace(result, simulation_id, seq, "remote_ingress",
                                egress_remote_device, egress_remote_port, current_vlan, "dropped",
                                "Remote device not found")
                    self.history_engine.record(result, simulation_id, seq)
                    return result

                if next_dev.device_type == "end_device":
                    # -- Stage: DESTINATION DELIVERY --
                    next_port_obj = next_dev.get_port(egress_remote_port)
                    if not next_port_obj.allows_vlan(current_vlan):
                        # Port not a member of this VLAN — skip this path
                        continue

                    # Only deliver if destination MAC matches (unicast) or broadcast/multicast
                    remote_mac = str(next_dev.mac_address)
                    if remote_mac == dst_mac or is_broadcast or is_multicast:
                        result.delivered = True
                        if result.destination_device is None:
                            result.destination_device = egress_remote_device
                        result.egress_ports.append(egress_remote_port)
                        self._trace(result, simulation_id, seq, "destination_delivery",
                                    egress_remote_device, egress_remote_port, current_vlan, "delivered",
                                    f"Packet delivered to {egress_remote_device}:{egress_remote_port}")
                        # For unicast, stop after delivery. For broadcast/multicast,
                        # continue to other VLAN members.
                        if not (is_broadcast or is_multicast):
                            self.history_engine.record(result, simulation_id, seq)
                            return result
                    # Not the intended destination for this unicast — frame received but not for this device
                    continue

                else:
                    # Remote device is a switch — continue processing via work queue
                    result.egress_ports.append(egress_port)

                    # Decode tag on trunk ingress to the remote switch
                    if link_type == "trunk":
                        try:
                            untagged_frame, trunk_tag = remove_tag(tagged_frame)
                            next_frame = untagged_frame
                            next_vlan = trunk_tag.vid
                            result.tagging_operations.append({
                                "switch": egress_remote_device,
                                "port": egress_remote_port,
                                "operation": "untag_on_ingress",
                                "vlan": next_vlan,
                            })
                            self._trace(result, simulation_id, seq, "remote_ingress",
                                        egress_remote_device, egress_remote_port, next_vlan, "untagged",
                                        f"Removed trunk tag, VLAN {next_vlan}")
                        except VLANError as e:
                            result.dropped = True
                            result.drop_reason = f"Remote ingress tag removal failed: {e}"
                            self._trace(result, simulation_id, seq, "remote_ingress",
                                        egress_remote_device, egress_remote_port, current_vlan, "dropped", str(e))
                            self.history_engine.record(result, simulation_id, seq)
                            return result
                    else:
                        next_frame = tagged_frame
                        next_vlan = current_vlan
                        self._trace(result, simulation_id, seq, "remote_ingress",
                                    egress_remote_device, egress_remote_port, next_vlan, "received",
                                    "Frame received on access port")

                    seq += 1

                    # -- Stage: REMOTE VLAN CLASSIFICATION --
                    # For trunk ports, the VLAN ID is already known from the tag
                    # removed on ingress. Only access ports need classification.
                    if link_type == "trunk":
                        # next_vlan already set from trunk_tag.vid above
                        self._trace(result, simulation_id, seq, "remote_vlan_classification",
                                    egress_remote_device, egress_remote_port, next_vlan, "classified",
                                    f"VLAN {next_vlan} from trunk tag on remote switch")
                    else:
                        next_port_obj = next_dev.get_port(egress_remote_port)
                        try:
                            classified_vlan = self.port_manager.classify_ingress(
                                next_port_obj, next_frame
                            )
                        except (VLANError, PortError) as e:
                            result.dropped = True
                            result.drop_reason = f"Remote VLAN classification failed: {e}"
                            self._trace(result, simulation_id, seq, "remote_vlan_classification",
                                        egress_remote_device, egress_remote_port, next_vlan, "dropped", str(e))
                            self.history_engine.record(result, simulation_id, seq)
                            return result

                        next_vlan = classified_vlan
                        self._trace(result, simulation_id, seq, "remote_vlan_classification",
                                    egress_remote_device, egress_remote_port, next_vlan, "classified",
                                    f"Frame classified into VLAN {classified_vlan} on remote switch")
                    seq += 1

                    # -- Stage: REMOTE MAC LEARNING --
                    self.forwarding_engine.learn_source_mac(
                        egress_remote_device, str(next_frame.src_mac), next_vlan,
                        egress_remote_port
                    )
                    self._trace(result, simulation_id, seq, "remote_mac_learning",
                                egress_remote_device, egress_remote_port, next_vlan, "learned",
                                f"Learned source MAC {next_frame.src_mac} on remote switch")
                    seq += 1

                    # -- Add to work queue for further forwarding --
                    work_items.append((egress_remote_device, egress_remote_port, next_vlan, next_frame))

        # Work queue exhausted or max hops reached — packet not delivered
        if not result.delivered and not result.dropped:
            result.dropped = True
            result.drop_reason = "Destination not reached — packet not delivered"
        self._trace(result, simulation_id, seq, "forwarding_complete",
                    current_switch, current_port, current_vlan, "dropped",
                    "Destination not reached")
        self.history_engine.record(result, simulation_id, seq)
        return result

    # -- Helpers --

    def _find_link_from_port(self, topology: Topology, device_id: str,
                             port_id: str):
        """Find a link connected to the given device:port."""
        for link in topology.links.values():
            if link.endpoint_a == (device_id, port_id):
                return link
            if link.endpoint_b == (device_id, port_id):
                return link
        return None

    def _get_flood_ports(self, topology: Topology, switch_id: str,
                         ingress_port: str, vlan_id: int) -> list:
        """Get all ports on a switch that are members of a VLAN, excluding
        the ingress port, for flooding."""
        device = topology.get_device(switch_id)
        return [
            pid for pid, port in device.ports.items()
            if port.allows_vlan(vlan_id) and pid != ingress_port
        ]

    def _trace(self, result: PacketResult, simulation_id: str, seq: int,
               stage: str, switch_id: str, port_id: str,
               vlan: Optional[int], action: str, detail: str) -> None:
        result.add_trace(stage, switch_id, port_id, vlan, action, detail)
        self.history_engine.event(
            simulation_id=simulation_id,
            packet_id=result.packet_id,
            sequence=seq,
            stage=stage,
            device_id=switch_id,
            port_id=port_id,
            vlan_id=vlan,
            event_type=action,
            detail=detail,
        )


__all__ = [
    "PacketGenerationEngine",
    "PacketProcessingEngine",
]

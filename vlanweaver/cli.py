"""CLI Interface for VLANWeaver backend.

Demonstrates that the backend works without PyQt6. Supports:

    - Loading a network configuration
    - Validating topology
    - Inspecting VLANs, switches, ports
    - Running a simulation
    - Generating traffic
    - Inspecting forwarding decisions
    - Inspecting packet history
    - Inspecting MAC tables
    - Exporting PCAP files

Usage:
    python -m vlanweaver cli demo
    python -m vlanweaver cli --help
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional

from .facade import VLANWeaverBackend
from .models import EthernetFrame, BROADCAST_MAC


def build_demo_topology() -> object:
    """Build the standard campus demo topology:

    2 switches (SW1, SW2), 8 end devices (4 per switch), 4 VLANs (10, 20, 30, 40),
    1 trunk link between switches, multiple access ports.

    VLAN 10: SW1:PC1, SW1:PC2, SW2:PC5, SW2:PC6
    VLAN 20: SW1:PC3, SW1:PC4, SW2:PC7, SW2:PC8
    VLAN 30: SW1:PC1 (second VLAN on trunk only)
    VLAN 40: SW2:PC5 (second VLAN on trunk only)

    Trunk: SW1:Trunk1 <-> SW2:Trunk2 (allowed VLANs: 10, 20, 30, 40)
    """
    from .config import (
        NetworkConfigurationManager, PortConfig, DeviceConfig,
        LinkConfig, VLANConfig,
    )

    mgr = NetworkConfigurationManager()
    config = mgr.create_empty()

    # VLANs
    for vid, name in [(10, "VLAN10"), (20, "VLAN20"), (30, "VLAN30"), (40, "VLAN40")]:
        mgr.add_vlan(vid, name)

    # Switches
    mgr.add_device("SW1", "switch", "AA:BB:CC:00:00:01")
    mgr.add_device("SW2", "switch", "AA:BB:CC:00:00:02")

    # End devices
    for i in range(1, 9):
        mgr.add_device(f"PC{i}", "end_device", f"00:00:00:00:00:{i:02X}")

    # SW1 ports
    mgr.add_port_to_device("SW1", "Port1", "access", 10)    # PC1
    mgr.add_port_to_device("SW1", "Port2", "access", 10)    # PC2
    mgr.add_port_to_device("SW1", "Port3", "access", 20)    # PC3
    mgr.add_port_to_device("SW1", "Port4", "access", 20)    # PC4
    mgr.add_port_to_device("SW1", "Trunk1", "trunk", None, [10, 20, 30, 40])

    # SW2 ports
    mgr.add_port_to_device("SW2", "Port5", "access", 10)    # PC5
    mgr.add_port_to_device("SW2", "Port6", "access", 10)    # PC6
    mgr.add_port_to_device("SW2", "Port7", "access", 20)    # PC7
    mgr.add_port_to_device("SW2", "Port8", "access", 20)    # PC8
    mgr.add_port_to_device("SW2", "Trunk2", "trunk", None, [10, 20, 30, 40])

    # Links
    mgr.add_link("Link1", "SW1", "Port1", "PC1", "Port1", "access")
    mgr.add_link("Link2", "SW1", "Port2", "PC2", "Port1", "access")
    mgr.add_link("Link3", "SW1", "Port3", "PC3", "Port1", "access")
    mgr.add_link("Link4", "SW1", "Port4", "PC4", "Port1", "access")
    mgr.add_link("Link5", "SW1", "Trunk1", "SW2", "Trunk2", "trunk")
    mgr.add_link("Link6", "SW2", "Port5", "PC5", "Port1", "access")
    mgr.add_link("Link7", "SW2", "Port6", "PC6", "Port1", "access")
    mgr.add_link("Link8", "SW2", "Port7", "PC7", "Port1", "access")
    mgr.add_link("Link9", "SW2", "Port8", "PC8", "Port1", "access")

    # PC ports (access VLAN matches the connected switch port's VLAN)
    pc_vlans = {1: 10, 2: 10, 3: 20, 4: 20, 5: 10, 6: 10, 7: 20, 8: 20}
    for i in range(1, 9):
        mgr.add_port_to_device(f"PC{i}", "Port1", "access", pc_vlans[i])

    mgr.validate()
    return config


def cmd_demo(args: argparse.Namespace) -> int:
    """Run the deterministic campus demo."""
    backend = VLANWeaverBackend()

    print("=== VLANWeaver Campus Demo ===")
    print()

    # Build and load configuration
    config = build_demo_topology()
    print("[1] Network configuration built:")
    print(f"    VLANs: 10, 20, 30, 40")
    print(f"    Switches: SW1, SW2")
    print(f"    End devices: PC1-PC8")
    print(f"    Trunk: SW1:Trunk1 <-> SW2:Trunk2 (VLANs 10,20,30,40)")
    print()

    backend.validate_network(config)
    print("[2] Configuration validated: OK")
    print()

    backend.initialize_simulation("campus-demo")
    topology = backend.config_to_topology(config)
    backend.load_topology(topology)
    backend.validate_topology()
    print("[3] Topology loaded and validated")
    print()

    backend.start_simulation()
    print("[6] Simulation started")
    print()

    # Test 1: Same-VLAN unicast (PC1 -> PC2, VLAN 10, same switch)
    print("--- Test 1: Same-VLAN unicast (PC1 -> PC2, VLAN 10) ---")
    frame = backend.generate_packet(
        src_mac="00:00:00:00:00:01",
        dst_mac="00:00:00:00:00:02",
    )
    result = backend.process_packet(frame, "PC1", "Port1")
    print(f"    Source: PC1:Port1 -> Destination: PC2:Port1")
    print(f"    Delivered: {result.delivered}, Dropped: {result.dropped}")
    if result.drop_reason:
        print(f"    Drop reason: {result.drop_reason}")
    print(f"    Forwarding decisions: {len(result.forwarding_decisions)}")
    for d in result.forwarding_decisions:
        print(f"      {d.switch_id}:{d.port_id} -> {d.action} ({d.reason})")
    print(f"    Tagging operations: {result.tagging_operations}")
    print(f"    Trunk crossings: {result.trunk_crossings}")
    print(f"    Processing trace: {len(result.processing_trace)} stages")
    print()

    # Test 2: Cross-switch same-VLAN unicast (PC1 -> PC5, VLAN 10)
    print("--- Test 2: Cross-switch same-VLAN unicast (PC1 -> PC5, VLAN 10) ---")
    frame2 = backend.generate_packet(
        src_mac="00:00:00:00:00:01",
        dst_mac="00:00:00:00:00:05",
    )
    result2 = backend.process_packet(frame2, "PC1", "Port1")
    print(f"    Source: PC1:Port1 -> Destination: PC5:Port1")
    print(f"    Delivered: {result2.delivered}, Dropped: {result2.dropped}")
    if result2.drop_reason:
        print(f"    Drop reason: {result2.drop_reason}")
    print(f"    Forwarding decisions: {len(result2.forwarding_decisions)}")
    for d in result2.forwarding_decisions:
        print(f"      {d.switch_id}:{d.port_id} -> {d.action} ({d.reason})")
    print(f"    Tagging operations: {result2.tagging_operations}")
    print(f"    Trunk crossings: {result2.trunk_crossings}")
    print()

    # Test 3: Broadcast isolation (broadcast in VLAN 10 from PC1)
    print("--- Test 3: Broadcast isolation (broadcast in VLAN 10 from PC1) ---")
    frame3 = backend.generate_packet(
        src_mac="00:00:00:00:00:01",
        dst_mac=BROADCAST_MAC,
    )
    result3 = backend.process_packet(frame3, "PC1", "Port1")
    print(f"    Source: PC1:Port1 -> Destination: BROADCAST")
    print(f"    Delivered: {result3.delivered}, Dropped: {result3.dropped}")
    print(f"    Egress ports: {result3.egress_ports}")
    print(f"    Trunk crossings: {result3.trunk_crossings}")
    print(f"    Forwarding decisions: {len(result3.forwarding_decisions)}")
    for d in result3.forwarding_decisions:
        print(f"      {d.switch_id}:{d.port_id} -> {d.action} ({d.reason})")
    print()

    # Test 4: Cross-VLAN traffic should be blocked (PC1 VLAN 10 -> PC3 VLAN 20)
    print("--- Test 4: Cross-VLAN isolation (PC1 VLAN 10 -> PC3 VLAN 20) ---")
    frame4 = backend.generate_packet(
        src_mac="00:00:00:00:00:01",
        dst_mac="00:00:00:00:00:03",
    )
    result4 = backend.process_packet(frame4, "PC1", "Port1")
    print(f"    Source: PC1:Port1 (VLAN 10) -> Destination: PC3:Port1 (VLAN 20)")
    print(f"    Delivered: {result4.delivered}, Dropped: {result4.dropped}")
    if result4.drop_reason:
        print(f"    Drop reason: {result4.drop_reason}")
    print()

    # MAC tables
    print("--- MAC Tables ---")
    for sw in ["SW1", "SW2"]:
        mac_table = backend.get_mac_table(sw)
        print(f"    {sw}: {mac_table if mac_table else '(empty)'}")
    print()

    # Export PCAP
    pcap_path = "evidence/pcap/campus_demo.pcap"
    pcap_result = backend.export_pcap(pcap_path)
    print(f"--- PCAP Export ---")
    print(f"    File: {pcap_result['file_path']}")
    print(f"    Packets: {pcap_result['packet_count']}")
    print(f"    VLAN-tagged: {pcap_result.get('vlan_tagged_frames', 0)}")
    print()

    # Simulation state
    state = backend.get_simulation_state()
    print(f"--- Simulation State ---")
    print(f"    State: {state['state']}")
    print(f"    Packets processed: {state['packets_processed']}")
    print(f"    Packets delivered: {state['packets_delivered']}")
    print(f"    Packets dropped: {state['packets_dropped']}")
    print()

    print("=== Demo complete ===")
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    """Inspect topology/VLANs/ports/MAC tables."""
    backend = VLANWeaverBackend()

    if args.topology:
        print(json.dumps(backend.inspect_topology(), indent=2))
    elif args.vlans:
        print(json.dumps(backend.inspect_vlans(), indent=2))
    elif args.switches:
        print(json.dumps(backend.inspect_switches(), indent=2))
    elif args.ports:
        print(json.dumps(backend.inspect_ports(args.ports), indent=2))
    elif args.mac_table:
        print(json.dumps(backend.get_mac_table(args.mac_table), indent=2))
    else:
        print("Use --topology, --vlans, --switches, --ports <device>, or --mac-table <switch>")
        return 1
    return 0


def cmd_pcap(args: argparse.Namespace) -> int:
    """Export PCAP from captured results."""
    backend = VLANWeaverBackend()
    result = backend.export_pcap(args.output)
    print(json.dumps(result, indent=2))
    return 0


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="vlanweaver",
        description="VLANWeaver — IEEE 802.1Q VLAN Tagging & Trunking Backend CLI",
    )
    sub = parser.add_subparsers(dest="command")

    # demo
    demo_p = sub.add_parser("demo", help="Run the deterministic campus demo")

    # inspect
    inspect_p = sub.add_parser("inspect", help="Inspect topology/VLANs/ports/MAC tables")
    inspect_p.add_argument("--topology", action="store_true")
    inspect_p.add_argument("--vlans", action="store_true")
    inspect_p.add_argument("--switches", action="store_true")
    inspect_p.add_argument("--ports", metavar="DEVICE")
    inspect_p.add_argument("--mac-table", metavar="SWITCH")

    # pcap
    pcap_p = sub.add_parser("pcap", help="Export PCAP capture")
    pcap_p.add_argument("--output", default="evidence/pcap/capture.pcap")

    args = parser.parse_args(argv)

    if args.command == "demo":
        return cmd_demo(args)
    if args.command == "inspect":
        return cmd_inspect(args)
    if args.command == "pcap":
        return cmd_pcap(args)

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
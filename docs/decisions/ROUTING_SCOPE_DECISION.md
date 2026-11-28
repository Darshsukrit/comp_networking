# ROUTING SCOPE DECISION

**Project:** VLANWeaver — IEEE 802.1Q VLAN Tagging & Inter-VLAN Trunking Packet Router  
**Date:** 2026-11-28  
**Status:** DECIDED — Phase 1 deliverable  
**Decision:** Layer 3 inter-VLAN routing is OUT OF SCOPE for the current backend implementation.

---

## 1. REQUIREMENTS ANALYSIS

### 1.1 Faculty project specification (authoritative)

Section 1.1 — Project description:
> "Construct raw Ethernet frames embedded with 4-byte 802.1Q VLAN tags (TPID, PCP, DEI, VID) and build a software trunking switch enforcing broadcast domain isolation."

Section 1.2 — Expected output:
> "Virtual campus VLAN segmentation simulator with Wireshark-compatible PCAP output."

Section 1.3 — Required technology stack:
> Python 3.10+, Scapy, struct, PyQt6

Section 1.4 — Mandatory networking capabilities (25 items):
1. Raw Ethernet frame construction
2. Ethernet frame parsing
3. IEEE 802.1Q VLAN tagging
4–7. TPID, PCP, DEI, VID handling
8. VLAN membership management
9. Access port configuration
10. Trunk port configuration
11–12. MAC address learning, MAC forwarding database
13. Unicast forwarding
14. Unknown-unicast flooding
15. Broadcast forwarding
16. Broadcast-domain isolation
17–18. Trunk tagging and untagging, VLAN filtering
19. Multiple virtual switches
20. Multiple virtual end devices
21. End-to-end packet processing
22. Simulation orchestration
23. Wireshark-compatible PCAP export
24. Automated testing
25. Reproducible verification evidence

**None of the 25 mandatory capabilities mention IP addressing, routing tables, TTL, gateway interfaces, or Layer 3 forwarding.**

### 1.2 Project title vs. detailed specification

The project title ("IEEE 802.1Q VLAN Tagging & Inter-VLAN Trunking Packet Router") mentions "Inter-VLAN ... Packet Router," which could imply Layer 3 routing. However, the detailed faculty specification (Section 1.4) is the authoritative requirements source and defines a purely Layer 2 VLAN switching and trunking simulator. The directive (Section 18, Phase 14) states:

> "The detailed faculty specification emphasizes Layer 2 VLAN tagging, trunking and broadcast-domain isolation but does not explicitly define Layer 3 routing. This ambiguity must be handled through a documented decision."

> "Do not silently equate VLAN switching with inter-VLAN routing."

---

## 2. DECISION

**Layer 3 inter-VLAN routing is explicitly OUT OF SCOPE for this backend implementation.**

Rationale:
1. The faculty specification's mandatory capabilities list (Section 1.4) contains 25 items, all Layer 2. No IP routing capability is listed.
2. The detailed specification (Sections 1.1–1.2) describes a "VLAN segmentation simulator," not a router.
3. Implementing Layer 3 routing would require IP packet parsing, TTL validation/decrement, routing tables, gateway interfaces, and Ethernet header reconstruction — none of which are specified.
4. The directive instructs: "Complete the Layer 2 switching backend first. Do not delay mandatory Layer 2 implementation because routing scope is unresolved."
5. No routing behavior is required for the frontend integration contract — Anti will build a frontend that consumes Layer 2 switching APIs.

---

## 3. EXTENSION POINT PRESERVED

A clean extension point is preserved for future Layer 3 routing work:

### 3.1 Where routing would integrate

The packet processing pipeline in `vlanweaver/packet.py` has a well-defined forwarding decision stage. A future `vlanweaver/routing.py` module could:

- Register VLAN gateway interfaces (virtual Layer 3 interfaces per VLAN)
- Parse IP packets from Ethernet payloads
- Consult a routing table for inter-VLAN forwarding
- Reconstruct Ethernet headers with new source/destination MACs
- Decrement TTL and validate

### 3.2 Extension contract

Future routing implementation must:
- Not bypass VLAN isolation (Layer 2 switching must remain isolated)
- Only route packets explicitly destined for a gateway MAC
- Preserve all existing Layer 2 behavior when routing is disabled
- Be independently testable

### 3.3 Code hooks reserved

No routing code is written. The following are documented as future extension points:
- `vlanweaver/models.py`: Add `IPAddress`, `RouteEntry`, `GatewayInterface` models when routing is authorized
- `vlanweaver/packet.py`: Add routing decision branch after Layer 2 destination lookup fails and destination is on a different VLAN
- `vlanweaver/facade.py`: Add `configure_gateway()`, `add_route()` API methods when routing is authorized

---

## 4. VERIFICATION OF LAYER 2 ISOLATION

Since routing is out of scope, the backend must demonstrate that:
- Direct Layer 2 switching does NOT cross VLAN boundaries
- A broadcast in VLAN 10 does not reach VLAN 20, 30, or 40
- Unknown-unicast flooding stays within the appropriate VLAN
- The forwarding database is VLAN-aware (MAC learned on VLAN 10 is not forwarded from VLAN 20)

These are verified by the broadcast-domain isolation tests (Phase 9) and end-to-end campus tests (Phase 17.3).

---

## 5. STATUS

| Item | Status |
|------|--------|
| Layer 2 VLAN switching | IN SCOPE — to be implemented |
| Layer 3 inter-VLAN routing | OUT OF SCOPE — documented decision, extension point preserved |
| IP addressing / subnets | OUT OF SCOPE |
| Routing table / route selection | OUT OF SCOPE |
| TTL validation/decrement | OUT OF SCOPE |
| Gateway interfaces | OUT OF SCOPE |

---

## 6. REVISIT TRIGGER

This decision should be revisited if:
- The project owner explicitly authorizes Layer 3 routing, OR
- The faculty specification is amended to include routing requirements

Until then, the backend is a pure Layer 2 VLAN switching and trunking simulator.

---

**Related documents:**
- `docs/architecture/INITIAL_ARCHITECTURE.md` — Architecture with routing extension points noted
- `docs/api/BACKEND_API_CONTRACT.md` — API contract (Layer 2 only)
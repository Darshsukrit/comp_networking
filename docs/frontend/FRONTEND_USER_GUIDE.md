# VLANWeaver — Desktop User Guide

## 1. Installation & Startup

Ensure `PyQt6` and `scapy` are installed in your Python 3.10+ environment, then launch from the repository root:

```powershell
python -m frontend
```

The application opens with the **Campus Demo** topology loaded (`SW1`, `SW2`, `PC1`–`PC8`, VLANs `10, 20, 30, 40`, and an `802.1Q` trunk link) in the `READY` state.

---

## 2. Building & Editing a Topology

- **Add Devices:** On the **Topology Canvas**, click the Switch or End Device icon on the left floating palette (or use **Switches & Ports → + Add Device**).
- **Configure Ports:** Select a device on the canvas to open the **Inspector** tab, then click **+ Port** to add an Access port (single VLAN) or Trunk port (allowed VLAN list).
- **Connect Ports:** Click **Connect Two Ports** on the floating palette, then click the source device and target device.
- **Move Nodes:** Drag any device node freely; visual positions do not alter logical network configuration.
- **Save / Open JSON:** Use **Save JSON** and **Open JSON** in the top header bar.

---

## 3. Managing VLANs

Open **VLAN Management** to create, rename, or delete VLANs (VID `1–4094`) and inspect which access and trunk ports carry each VLAN.

---

## 4. Running Simulations

1. Click **Start Sim** in the top header bar (transitions state to `RUNNING`).
2. **Quick Canvas Simulation:** In the right-side **Simulation** tab, choose a Source End Device, Destination (device or Broadcast), and payload, then click **Send & Trace Packet**. Use the **Trace Playback** controls (`Reset`, `Step Back`, `Play`, `Pause`, `Step Forward`) to step through the recorded backend events and watch active nodes/links highlight.
3. **Full Simulator View:** Open **Packet Simulator** to run the 4 **Guided Scenarios** or construct custom frames in **Manual Packet Builder**.

---

## 5. Inspecting Results & Exporting PCAP

- **MAC Address Table:** View learned `(MAC, VLAN) -> Port` bindings per switch, with search filtering.
- **Packet Inspector:** Select any processed packet to inspect Ethernet / 802.1Q fields, tagging operations, forwarding decisions, and raw hex bytes.
- **PCAP Export:** Open **PCAP Export**, choose an output `.pcap` path, and click **Export & Verify PCAP** to generate a libpcap file and view structural + Scapy verification.

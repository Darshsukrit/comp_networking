"""Unit tests for port configuration manager (ports.py)."""

import pytest

from vlanweaver.ports import (
    AccessPortEngine, TrunkPortEngine, PortConfigurationManager,
)
from vlanweaver.models import Port, EthernetFrame, MACAddress
from vlanweaver.vlan import STANDARD_TPID
from vlanweaver.exceptions import PortError, VLANError


class TestAccessPortEngine:
    def test_classify_ingress_untagged(self):
        port = Port(port_id="Port1", device_id="SW1",
                    port_type="access", access_vlan=10)
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        vid = AccessPortEngine.classify_ingress(port, frame)
        assert vid == 10

    def test_classify_ingress_tagged_rejected(self):
        port = Port(port_id="Port1", device_id="SW1",
                    port_type="access", access_vlan=10)
        from vlanweaver.vlan import insert_tag
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        tagged = insert_tag(frame, pcp=0, dei=0, vid=10)
        with pytest.raises(VLANError):
            AccessPortEngine.classify_ingress(port, tagged)

    def test_classify_ingress_no_access_vlan(self):
        port = Port(port_id="Port1", device_id="SW1",
                    port_type="access", access_vlan=None)
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        with pytest.raises(PortError):
            AccessPortEngine.classify_ingress(port, frame)

    def test_classify_ingress_not_access_port(self):
        port = Port(port_id="Trunk1", device_id="SW1",
                    port_type="trunk", allowed_vlans={10, 20})
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        with pytest.raises(PortError):
            AccessPortEngine.classify_ingress(port, frame)

    def test_apply_egress_tagging_untagged(self):
        port = Port(port_id="Port1", device_id="SW1",
                    port_type="access", access_vlan=10)
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        result = AccessPortEngine.apply_egress_tagging(port, frame, 10)
        assert result.ethertype == 0x0800  # untagged
        assert result.payload == b"hello"

    def test_apply_egress_tagging_removes_tag(self):
        port = Port(port_id="Port1", device_id="SW1",
                    port_type="access", access_vlan=10)
        from vlanweaver.vlan import insert_tag
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        tagged = insert_tag(frame, pcp=0, dei=0, vid=10)
        result = AccessPortEngine.apply_egress_tagging(port, tagged, 10)
        assert result.ethertype == 0x0800  # untagged after egress
        assert result.payload == b"hello"

    def test_apply_egress_tagging_vlan_mismatch(self):
        port = Port(port_id="Port1", device_id="SW1",
                    port_type="access", access_vlan=10)
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        with pytest.raises(PortError):
            AccessPortEngine.apply_egress_tagging(port, frame, 20)

    def test_allows_vlan(self):
        port = Port(port_id="Port1", device_id="SW1",
                    port_type="access", access_vlan=10)
        assert port.allows_vlan(10) is True
        assert port.allows_vlan(20) is False

    def test_is_access(self):
        port = Port(port_id="Port1", device_id="SW1",
                    port_type="access", access_vlan=10)
        assert port.is_access() is True
        assert port.is_trunk() is False


class TestTrunkPortEngine:
    def test_classify_ingress_tagged(self):
        port = Port(port_id="Trunk1", device_id="SW1",
                    port_type="trunk", allowed_vlans={10, 20, 30})
        from vlanweaver.vlan import insert_tag
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        tagged = insert_tag(frame, pcp=0, dei=0, vid=20)
        vid = TrunkPortEngine.classify_ingress(port, tagged)
        assert vid == 20

    def test_classify_ingress_untagged_rejected(self):
        port = Port(port_id="Trunk1", device_id="SW1",
                    port_type="trunk", allowed_vlans={10, 20})
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        with pytest.raises(VLANError):
            TrunkPortEngine.classify_ingress(port, frame)

    def test_classify_ingress_vlan_not_allowed(self):
        port = Port(port_id="Trunk1", device_id="SW1",
                    port_type="trunk", allowed_vlans={10, 20})
        from vlanweaver.vlan import insert_tag
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        tagged = insert_tag(frame, pcp=0, dei=0, vid=99)
        with pytest.raises(VLANError):
            TrunkPortEngine.classify_ingress(port, tagged)

    def test_apply_egress_tagging_inserts_tag(self):
        port = Port(port_id="Trunk1", device_id="SW1",
                    port_type="trunk", allowed_vlans={10, 20})
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        tagged = TrunkPortEngine.apply_egress_tagging(port, frame, 10)
        assert tagged.ethertype == 0x8100  # tagged
        from vlanweaver.vlan import remove_tag
        untagged, tag = remove_tag(tagged)
        assert tag.vid == 10
        assert untagged.payload == b"hello"

    def test_apply_egress_tagging_passthrough_same_vlan(self):
        port = Port(port_id="Trunk1", device_id="SW1",
                    port_type="trunk", allowed_vlans={10, 20})
        from vlanweaver.vlan import insert_tag
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        tagged = insert_tag(frame, pcp=0, dei=0, vid=10)
        result = TrunkPortEngine.apply_egress_tagging(port, tagged, 10)
        assert result is tagged  # pass through

    def test_apply_egress_tagging_vlan_not_allowed(self):
        port = Port(port_id="Trunk1", device_id="SW1",
                    port_type="trunk", allowed_vlans={10, 20})
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        with pytest.raises(PortError):
            TrunkPortEngine.apply_egress_tagging(port, frame, 99)

    def test_is_trunk(self):
        port = Port(port_id="Trunk1", device_id="SW1",
                    port_type="trunk", allowed_vlans={10, 20})
        assert port.is_trunk() is True
        assert port.is_access() is False

    def test_allows_vlan_trunk(self):
        port = Port(port_id="Trunk1", device_id="SW1",
                    port_type="trunk", allowed_vlans={10, 20, 30})
        assert port.allows_vlan(10) is True
        assert port.allows_vlan(20) is True
        assert port.allows_vlan(99) is False


class TestPortConfigurationManager:
    def setup_method(self):
        self.mgr = PortConfigurationManager()

    def test_classify_access_port(self):
        port = Port(port_id="Port1", device_id="SW1",
                    port_type="access", access_vlan=10)
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        vid = self.mgr.classify_ingress(port, frame)
        assert vid == 10

    def test_classify_trunk_port(self):
        port = Port(port_id="Trunk1", device_id="SW1",
                    port_type="trunk", allowed_vlans={10, 20})
        from vlanweaver.vlan import insert_tag
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        tagged = insert_tag(frame, pcp=0, dei=0, vid=20)
        vid = self.mgr.classify_ingress(port, tagged)
        assert vid == 20

    def test_apply_egress_access(self):
        port = Port(port_id="Port1", device_id="SW1",
                    port_type="access", access_vlan=10)
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        result = self.mgr.apply_egress_tagging(port, frame, 10)
        assert result.ethertype == 0x0800  # untagged

    def test_apply_egress_trunk(self):
        port = Port(port_id="Trunk1", device_id="SW1",
                    port_type="trunk", allowed_vlans={10, 20})
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        result = self.mgr.apply_egress_tagging(port, frame, 10, pcp=3, dei=1)
        assert result.ethertype == 0x8100  # tagged

    def test_validate_frame_on_port(self):
        port = Port(port_id="Port1", device_id="SW1",
                    port_type="access", access_vlan=10)
        frame = EthernetFrame(
            dst_mac="AA:BB:CC:DD:EE:FF",
            src_mac="11:22:33:44:55:66",
            ethertype=0x0800,
            payload=b"hello",
        )
        # Should not raise
        self.mgr.validate_frame_on_port(port, frame)

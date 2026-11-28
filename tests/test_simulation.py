"""Unit tests for simulation orchestrator (simulation.py)."""

import pytest

from vlanweaver.simulation import SimulationOrchestrator, SimulationState
from vlanweaver.exceptions import SimulationError


class TestSimulationState:
    def test_initial_state(self):
        state = SimulationState()
        assert state.state == "CREATED"
        assert state.simulation_id == ""
        assert state.config_loaded is False
        assert state.topology_validated is False

    def test_valid_transitions(self):
        state = SimulationState(state="CREATED")
        assert state.can_transition("CONFIGURED") is True
        assert state.can_transition("RUNNING") is False
        assert state.can_transition("ERROR") is True

    def test_transition(self):
        state = SimulationState(state="CREATED")
        state.transition("CONFIGURED")
        assert state.state == "CONFIGURED"
        state.transition("READY")
        assert state.state == "READY"
        state.transition("RUNNING")
        assert state.state == "RUNNING"

    def test_invalid_transition(self):
        state = SimulationState(state="CREATED")
        with pytest.raises(SimulationError):
            state.transition("RUNNING")

    def test_completed_to_created(self):
        state = SimulationState(state="COMPLETED")
        state.transition("CREATED")
        assert state.state == "CREATED"

    def test_error_to_created(self):
        state = SimulationState(state="ERROR")
        state.transition("CREATED")
        assert state.state == "CREATED"


class TestSimulationOrchestrator:
    def setup_method(self):
        self.orch = SimulationOrchestrator()

    def test_initialize(self):
        sid = self.orch.initialize("sim-1")
        assert sid == "sim-1"
        assert self.orch.state.state == "CREATED"
        assert self.orch.state.simulation_id == "sim-1"

    def test_load_network(self):
        from vlanweaver.models import Topology
        self.orch.initialize("sim-1")
        topo = Topology()
        self.orch.load_network(topo)
        assert self.orch.state.state == "CONFIGURED"
        assert self.orch.state.config_loaded is True

    def test_load_network_wrong_state(self):
        from vlanweaver.models import Topology
        self.orch.initialize("sim-1")
        self.orch.load_network(Topology())
        self.orch.validate_topology()
        self.orch.start()
        # Now in RUNNING state - load_network should fail
        with pytest.raises(SimulationError):
            self.orch.load_network(Topology())

    def test_validate_topology(self):
        from vlanweaver.models import Topology
        self.orch.initialize("sim-1")
        topo = Topology()
        self.orch.load_network(topo)
        self.orch.validate_topology()
        assert self.orch.state.state == "READY"
        assert self.orch.state.topology_validated is True

    def test_validate_topology_no_config(self):
        self.orch.initialize("sim-1")
        with pytest.raises(SimulationError):
            self.orch.validate_topology()

    def test_start_stop(self):
        from vlanweaver.models import Topology
        self.orch.initialize("sim-1")
        self.orch.load_network(Topology())
        self.orch.validate_topology()
        self.orch.start()
        assert self.orch.state.state == "RUNNING"
        self.orch.stop()
        assert self.orch.state.state == "STOPPED"

    def test_start_not_ready(self):
        self.orch.initialize("sim-1")
        with pytest.raises(SimulationError):
            self.orch.start()

    def test_reset(self):
        from vlanweaver.models import Topology
        self.orch.initialize("sim-1")
        self.orch.load_network(Topology())
        self.orch.validate_topology()
        self.orch.start()
        self.orch.reset()
        assert self.orch.state.state == "CREATED"
        assert self.orch.state.topology_validated is False
        # config_loaded preserved
        assert self.orch.state.config_loaded is True

    def test_process_packet_not_running(self):
        from vlanweaver.models import EthernetFrame
        self.orch.initialize("sim-1")
        frame = EthernetFrame(
            dst_mac="00:00:00:00:00:02",
            src_mac="00:00:00:00:00:01",
            ethertype=0x0800,
            payload=b"",
        )
        with pytest.raises(SimulationError):
            self.orch.process_packet(frame, "PC1", "Port1")

    def test_multiple_packets_same_run(self):
        """Verify that multiple packets can be processed in one RUNNING simulation."""
        from vlanweaver.models import EthernetFrame
        # Build a simple topology
        self.orch.topology_engine.create_switch("SW1", "AA:BB:CC:00:00:01")
        self.orch.topology_engine.create_device("PC1", "end_device",
                                                "00:00:00:00:00:01")
        self.orch.topology_engine.create_device("PC2", "end_device",
                                                "00:00:00:00:00:02")
        self.orch.topology_engine.configure_port("SW1", "Port1", "access", 10)
        self.orch.topology_engine.configure_port("SW1", "Port2", "access", 10)
        self.orch.topology_engine.configure_port("PC1", "Port1", "access", 10)
        self.orch.topology_engine.configure_port("PC2", "Port1", "access", 10)
        self.orch.topology_engine.create_link("Link1", "SW1", "Port1", "PC1", "Port1",
                                              "access")
        self.orch.topology_engine.create_link("Link2", "SW1", "Port2", "PC2", "Port1",
                                              "access")
        self.orch.topology_engine.validate_before_simulation()

        self.orch.initialize("sim-multi")
        self.orch.load_network(self.orch.topology_engine.topology)
        self.orch.validate_topology()
        self.orch.start()

        # Process multiple packets
        results = []
        for i in range(3):
            frame = EthernetFrame(
                dst_mac="00:00:00:00:00:02",
                src_mac="00:00:00:00:00:01",
                ethertype=0x0800,
                payload=b"test",
            )
            result = self.orch.process_packet(frame, "PC1", "Port1")
            results.append(result)

        assert len(results) == 3
        assert self.orch.state.state == "RUNNING"
        assert self.orch.state.packets_processed == 3
        assert all(r.delivered for r in results)
        assert self.orch.state.packets_delivered == 3

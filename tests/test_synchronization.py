"""Automated correctness tests for the synchronization engine (no GUI needed).

Run from the project root:   python -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from core.deadlock import build_wait_for_graph, find_cycle
from core.dining_philosophers import DiningPhilosophersSimulation
from core.monitor import Monitor
from core.producer_consumer import ProducerConsumerSimulation
from core.race_condition import RaceConditionSimulation
from core.readers_writers import ReadersWritersSimulation
from core import reports
from core.benchmark import run_benchmark


class DeadlockDetectionTests(unittest.TestCase):
    def test_cycle_found(self):
        graph = {"A": ["B"], "B": ["C"], "C": ["A"]}
        self.assertEqual(set(find_cycle(graph)), {"A", "B", "C"})

    def test_no_cycle(self):
        self.assertIsNone(find_cycle({"A": ["B"], "B": ["C"]}))

    def test_graph_from_ownership(self):
        graph, labels = build_wait_for_graph({"F1": {"P1"}, "F2": {"P2"}},
                                             {"P1": ("F2", 0), "P2": ("F1", 0)})
        self.assertEqual(set(find_cycle(graph)), {"P1", "P2"})
        self.assertEqual(labels[("P1", "P2")], "F2")


class StarvationDetectionTests(unittest.TestCase):
    def test_threshold(self):
        m = Monitor("t", starvation_threshold=0.1)
        m.register_thread("T", "x")
        m.wait_for("T", "R")
        self.assertEqual(m.check_starvation(), [])
        time.sleep(0.15)
        self.assertEqual(m.check_starvation(), ["T"])
        self.assertEqual(m.check_starvation(), [])      # reported once per wait


class ProducerConsumerTests(unittest.TestCase):
    def test_bounded_buffer_never_overflows(self):
        sim = ProducerConsumerSimulation(num_producers=3, num_consumers=2, capacity=3,
                                         ops_limit=8, speed=8)
        sim.start()
        self.assertTrue(sim.done_event.wait(30))
        self.assertEqual(sim.monitor.counters["produced"], 24)
        self.assertEqual(sim.monitor.counters["consumed"], 24)
        self.assertEqual(sim.buffer, [])
        self.assertLessEqual(sim.max_fill, 3)


class ReadersWritersTests(unittest.TestCase):
    def test_mutual_exclusion_all_policies(self):
        for policy in ("reader", "writer", "fair"):
            with self.subTest(policy=policy):
                sim = ReadersWritersSimulation(policy=policy, ops_limit=4, speed=8)
                sim.start()
                self.assertTrue(sim.done_event.wait(40))
                self.assertEqual(sim.violations, 0)
                self.assertEqual(sim.database["version"], 2 * 4)    # every write counted once

    def test_fair_policy_is_starvation_free(self):
        sim = ReadersWritersSimulation(policy="fair", num_readers=5, num_writers=2,
                                       reader_think=(0.05, 0.1), ops_limit=6, speed=8)
        sim.start()
        self.assertTrue(sim.done_event.wait(40))
        self.assertEqual(sim.monitor.counters["fairness_switches"], 0)


class DiningPhilosophersTests(unittest.TestCase):
    def test_unsafe_mode_deadlocks_and_is_detected(self):
        sim = DiningPhilosophersSimulation(mode="unsafe", speed=3)
        sim.start()
        t0 = time.time()
        while not sim.monitor.deadlocks and time.time() - t0 < 15:
            time.sleep(0.1)
        self.assertTrue(sim.monitor.deadlocks, "deadlock was not detected")
        self.assertEqual(len(sim.monitor.deadlocks[0]["threads"]), 5)
        sim.stop()

    def test_recovery_breaks_deadlock(self):
        sim = DiningPhilosophersSimulation(mode="unsafe", speed=3, auto_resolve=True)
        sim.start()
        t0 = time.time()
        while time.time() - t0 < 20 and sim.monitor.completed < 3:
            time.sleep(0.1)
        self.assertGreaterEqual(sim.monitor.completed, 3, "no philosopher ate after recovery")
        sim.stop()

    def test_safe_modes_finish(self):
        for mode in ("ordered", "waiter"):
            with self.subTest(mode=mode):
                sim = DiningPhilosophersSimulation(mode=mode, ops_limit=3, speed=6)
                sim.start()
                self.assertTrue(sim.done_event.wait(30), f"{mode} did not finish")
                self.assertEqual(sim.monitor.completed, 15)
                self.assertEqual(sim.monitor.deadlocks, [])


class RaceConditionTests(unittest.TestCase):
    def test_lock_prevents_lost_updates(self):
        safe = RaceConditionSimulation(use_lock=True, increments=1000)
        safe.start()
        self.assertTrue(safe.done_event.wait(30))
        self.assertEqual(safe.counter, safe.expected)

    def test_no_lock_loses_updates(self):
        unsafe = RaceConditionSimulation(use_lock=False, increments=1000)
        unsafe.start()
        self.assertTrue(unsafe.done_event.wait(30))
        self.assertLess(unsafe.counter, unsafe.expected)


class LifecycleAndReportTests(unittest.TestCase):
    def test_pause_resume_stop_reset(self):
        sim = ProducerConsumerSimulation(speed=5)
        sim.start()
        time.sleep(0.5)
        sim.pause()
        self.assertEqual(sim.status, "Paused")
        before = sim.monitor.completed
        time.sleep(0.5)
        self.assertEqual(sim.monitor.completed, before)
        sim.resume()
        sim.stop()
        self.assertEqual(sim.status, "Stopped")
        sim.reset()
        self.assertEqual(sim.status, "Idle")
        self.assertEqual(sim.monitor.completed, 0)

    def test_exports(self):
        sim = RaceConditionSimulation(increments=200)
        sim.start()
        sim.done_event.wait(10)
        result = run_benchmark(RaceConditionSimulation(increments=200), "suite", "label")
        with tempfile.TemporaryDirectory() as d:
            for name in ("logs.csv", "logs.json"):
                reports.export_logs([sim], os.path.join(d, name))
            for name in ("stats.csv", "stats.json"):
                reports.export_statistics([sim], [result], os.path.join(d, name))
            reports.export_configuration([sim], os.path.join(d, "cfg.json"))
            reports.export_configuration([sim], os.path.join(d, "cfg.csv"))
            reports.export_full_report([sim], [result], os.path.join(d, "full.json"))
            self.assertEqual(len(os.listdir(d)), 7)


if __name__ == "__main__":
    unittest.main()

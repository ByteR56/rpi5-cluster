import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "monitoring"))
sys.path.insert(0, str(ROOT))

from dashboard import load_nodes_from_inventory  # noqa: E402
from sim import SimCluster  # noqa: E402


class TestSim(unittest.TestCase):
    def test_shape(self):
        state = SimCluster(4).state()
        self.assertEqual(state["source"], "simulator")
        self.assertEqual(len(state["nodes"]), 4)
        for node in state["nodes"]:
            self.assertIn("host", node)
            self.assertIn("cpu_pct", node)
            self.assertGreaterEqual(node["cpu_pct"], 0)
            self.assertLessEqual(node["cpu_pct"], 100)
            self.assertIn("mem", node)
            self.assertIn("temp_c", node)

    def test_count_one(self):
        self.assertEqual(len(SimCluster(1).state()["nodes"]), 1)


class TestInventory(unittest.TestCase):
    def test_parse(self):
        text = """
HEAD_IP=10.0.0.1
WORKERS="pi5-02 10.0.0.2 pi5-03 10.0.0.3"
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "inventory.env"
            path.write_text(text, encoding="utf-8")
            nodes = load_nodes_from_inventory(path)
        self.assertEqual(nodes, ["10.0.0.1", "10.0.0.2", "10.0.0.3"])


class TestLayout(unittest.TestCase):
    def test_required_files(self):
        required = [
            "README.md",
            "LICENSE",
            "inventory.example.env",
            "bootstrap/head.sh",
            "bootstrap/worker.sh",
            "bootstrap/mpi.sh",
            "monitoring/agent.py",
            "monitoring/web.py",
            "monitoring/static/index.html",
            "mpi/pi_monte_carlo.py",
            "examples/k3s-job.yaml",
        ]
        for rel in required:
            self.assertTrue((ROOT / rel).exists(), f"missing {rel}")


if __name__ == "__main__":
    unittest.main()

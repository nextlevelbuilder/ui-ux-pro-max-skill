import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from design_system import DesignSystemGenerator


class DashboardIntentTests(unittest.TestCase):
    def test_dashboard_intent(self):
        generator = DesignSystemGenerator()
        for query in ("SaaS dashboard", "数据看板"):
            self.assertEqual(generator.generate(query)["pattern"]["name"], "Dashboard Overview")
        for query in ("internal SaaS dashboard", "内部仪表盘"):
            self.assertIn("App Shell", generator.generate(query)["pattern"]["name"])
        for query in ("SaaS dashboard landing page", "仪表盘产品官网"):
            name = generator.generate(query)["pattern"]["name"]
            self.assertNotIn("App Shell", name)
            self.assertNotEqual(name, "Dashboard Overview")

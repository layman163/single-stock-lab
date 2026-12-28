import unittest
from tools.check_public import findings


class PublicationTests(unittest.TestCase):
    def test_private_inputs_and_build_outputs(self):
        for name in (
            "runs/summary.json",
            "data/ticks.csv",
            ".env",
            "logs/session.log",
            "tools/cache.zip",
            "examples/config.local.py",
            "docs/view.png",
        ):
            with self.subTest(name=name):
                self.assertTrue(findings(name, b"example"))

    def test_handle_synthetic_markers_without_echoing_content(self):
        for value in (
            "person" + "@" + "example.org",
            "/home/" + "sample/local",
            "ghp_" + "z" * 36,
            "client_secret=" + "x" * 18,
        ):
            result = findings("README.md", value.encode("utf8"))
            self.assertTrue(result)
            self.assertNotIn(value, str(result))

    def test_regular_source(self):
        self.assertEqual(findings("stocklab/market.py", b"def sample(): pass\n"), [])

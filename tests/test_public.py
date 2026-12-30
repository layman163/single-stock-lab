import unittest
from tools.check_public import ROOT, VENDOR_SHA256, findings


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

    def test_web_assets_and_local_launchers_are_scanned(self):
        for name in (
            "tools/web/static/index.html",
            "tools/web/static/watch.js",
            "tools/prepare_local.zsh",
            "启动网页版.command",
            "启动单股回测.command",
        ):
            with self.subTest(name=name):
                self.assertFalse(findings(name, b"sample"))
                self.assertTrue(findings(name, b"client_secret=" + b"x" * 18))
        for name in (
            "tools/web/static/account.js",
            "tools/web/static/quote.json",
            "private/monitor/watch.sqlite3",
            "tools/web/static/keys.txt",
            "local.command",
        ):
            self.assertTrue(findings(name, b"sample"))

    def test_regular_source(self):
        self.assertEqual(findings("stocklab/market.py", b"def sample(): pass\n"), [])

    def test_chart_distributions_require_exact_upstream_bytes(self):
        for name in VENDOR_SHA256:
            with self.subTest(name=name):
                data = (ROOT / name).read_bytes()
                self.assertEqual(findings(name, data), [])
                self.assertTrue(findings(name, data + b"\n"))
        for file in ("features.js", "signals.js"):
            self.assertTrue(findings("tools/web/static/" + file, b" " * 250_001))
        self.assertTrue(findings("tools/web/static/vendor/other.js", b"sample"))

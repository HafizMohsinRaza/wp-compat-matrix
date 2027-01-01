import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from wp_matrix import main, version

BASE = ["--current", "6.2", "8.0", "--proposed", "6.5", "8.2"]


def run_cli(args, data=None):
    out, err = io.StringIO(), io.StringIO()
    with tempfile.TemporaryDirectory() as folder, redirect_stdout(out), redirect_stderr(err):
        if data is None:
            source = ["--demo"]
        else:
            path = Path(folder, "sites.csv")
            path.write_bytes(data.encode("utf-8"))
            source = ["--csv", str(path)]
        try:
            code = main(source + args)
        except SystemExit as exc:
            code = exc.code
        return code, out.getvalue(), err.getvalue()


class MatrixTests(unittest.TestCase):
    def test_numeric_order_and_patch(self):
        self.assertGreater(version("6.10"), version("6.9.12"))
        self.assertEqual(version("8.2"), version("8.2.0"))
        self.assertLess(version("8.2.1"), version("8.2.10"))

    def test_demo_report(self):
        code, out, err = run_cli(BASE)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("LOST 1  BELOW 1  GAINED 0  KEPT 2", out)
        self.assertIn("journal  WordPress 6.4 < 6.5, PHP 8.1 < 8.2", out)

    def test_gate_preserves_json(self):
        code, out, err = run_cli(BASE + ["--json", "--fail-on-loss"])
        self.assertEqual((code, err), (1, ""))
        report = json.loads(out)
        self.assertEqual(report["sites"][1]["below_proposed"], ["wordpress", "php"])
        self.assertEqual(report["sites"][1]["below_current"], [])
        self.assertEqual(report["counts"]["lost"], 1)

    def test_existing_gap_does_not_fail_gate(self):
        data = "site,wordpress,php\na,5.9,8.3\nb,6.5,8.2\n"
        code, out, _ = run_cli(BASE + ["--fail-on-loss"], data)
        self.assertEqual(code, 0)
        self.assertIn("BELOW 1  GAINED 0  KEPT 1", out)

    def test_mixed_changes_and_quoted_names(self):
        data = '\ufeffPHP,Site,WordPress\r\n8.0,"shop, west",6.5\r\n8.2,news,6.4\r\n'
        args = ["--current", "6.5", "8.0", "--proposed", "6.4", "8.1", "--json"]
        code, out, _ = run_cli(args, data)
        self.assertEqual(code, 0)
        lost, gained = json.loads(out)["sites"]
        self.assertEqual((lost["site"], lost["below_proposed"]), ("shop, west", ["php"]))
        self.assertEqual((gained["status"], gained["below_current"]), ("gained", ["wordpress"]))

    def test_malformed_inventory_never_emits_partial_results(self):
        header = "site,wordpress,php\n"
        good = header + "blog,6.5,8.3\n"
        for data in ("", header, "site,php,php\na,6.3,8.2", good + "BLOG,6.5,8.0",
                     good + ",6.4,8.1", good + "a,6.3", good + "x,6.4,8.3,extra",
                     good + "x,6.4,8.3-rc", good + '"unterminated,6.5,8.0'):
            with self.subTest(data=data):
                code, out, err = run_cli(BASE + ["--json"], data)
                self.assertEqual((code, out), (2, ""))
                self.assertIn("error:", err)

    def test_invalid_requirement(self):
        for value in ("6", "latest", "8.1-beta", "8.2.1.0", "8..1"):
            with self.subTest(value=value):
                code, out, _ = run_cli(BASE[:-1] + [value])
                self.assertEqual((code, out), (2, ""))


if __name__ == "__main__":
    unittest.main()

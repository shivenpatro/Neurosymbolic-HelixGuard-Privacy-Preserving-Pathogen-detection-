from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from v2_fixtures import make_pipeline, random_fasta  # noqa: E402

from helixguard import cli  # noqa: E402


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(argv)
        except SystemExit as exc:  # argparse errors
            code = int(exc.code)
    return code, out.getvalue(), err.getvalue()


class CliV2Tests(unittest.TestCase):
    def test_release_flag_defaults_to_v1_and_rejects_unknown(self):
        parsed = cli.parser().parse_args(["analyze", "--fasta", "a", "--metadata", "b", "--out", "c"])
        self.assertEqual(parsed.release, "v1")
        parsed = cli.parser().parse_args(["analyze", "--release", "v2", "--fasta", "a", "--metadata", "b", "--out", "c"])
        self.assertEqual(parsed.release, "v2")
        self.assertNotEqual(run(["analyze", "--release", "v3", "--fasta", "a", "--metadata", "b", "--out", "c"])[0], 0)

    def test_analyze_v2_writes_report_files_and_verify_dispatches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "g.fna").write_text(random_fasta(), encoding="ascii")
            (root / "m.json").write_text(json.dumps({"record_id": "cli-v2", "host_context": "human"}), encoding="utf-8")
            pipeline = make_pipeline(root / "rel")
            with mock.patch.object(cli, "_v2_pipeline", return_value=pipeline):
                code, out, err = run(["analyze", "--release", "v2", "--fasta", str(root / "g.fna"),
                                      "--metadata", str(root / "m.json"), "--out", str(root / "out")])
            self.assertEqual(code, 0, err)
            summary = json.loads(out)
            self.assertEqual(summary["release"], "v2")
            self.assertEqual(summary["verdict"], "PATHOGEN_CAPACITY_LIKELY")
            self.assertTrue((root / "out" / "report.json").is_file())
            self.assertTrue((root / "out" / "report.md").is_file())
            code, out, err = run(["verify-report", str(root / "out" / "report.json")])
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["schema_version"], "helixguard-analysis-report-v2")
            broken = json.loads((root / "out" / "report.json").read_text())
            broken["surprise"] = True
            (root / "broken.json").write_text(json.dumps(broken), encoding="utf-8")
            self.assertEqual(run(["verify-report", str(root / "broken.json")])[0], 2)

    def test_v1_path_is_not_routed_to_v2(self):
        with mock.patch.object(cli, "_v2_pipeline", side_effect=AssertionError("v2 must not be used")):
            code, _, err = run(["analyze", "--fasta", "missing.fna", "--metadata", "missing.json", "--out", "x"])
        self.assertEqual(code, 2)  # file-not-found STOP from v1, never the v2 factory
        self.assertIn("STOP", err)

    def test_demo_v2_is_not_available(self):
        code, _, err = run(["demo", "--release", "v2", "--case", "supported"])
        self.assertEqual(code, 2)
        self.assertIn("no v2 demonstration", err)


if __name__ == "__main__":
    unittest.main()

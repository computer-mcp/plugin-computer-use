"""Exercise source receipts and cleanup with disposable Git repos and a Swift double."""
import argparse
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("validate_host_source", ROOT / "scripts/validate_host_source.py")
DRIVER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DRIVER)


class DriverTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(
            prefix="cua-driver-", dir=os.environ.get("COMPUTER_MCP_CUA_TEST_OUTPUT"))
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.host = self.root / "host"
        self.plugin = self.root / "plugin"
        self.output = self.root / "output"
        self.host.mkdir()
        self.plugin.mkdir()
        (self.host / "Tests/ComputerMCPMacOSTests").mkdir(parents=True)
        (self.host / "Tests/ComputerMCPMacOSTests/placeholder").touch()
        for name in DRIVER.INPUTS:
            path = self.plugin / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((ROOT / name).read_bytes())
        self.args = argparse.Namespace(host_source=self.host, plugin_source=self.plugin,
                                       host_sha=self.commit(self.host),
                                       plugin_sha=self.commit(self.plugin),
                                       output=self.output, timeout=1)

    @staticmethod
    def commit(root):
        git = ["git", "-C", str(root), "-c", "core.hooksPath=/dev/null"]
        environment = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        for arguments in (["init", "--quiet"], ["add", "."],
                          ["-c", "user.name=Test Fixture", "-c", "user.email=fixture@example.invalid",
                           "commit", "--quiet", "--no-gpg-sign", "-m", "Fixture"]):
            subprocess.run(git + arguments, env=environment, capture_output=True, timeout=5,
                           check=True)
        return subprocess.check_output(git + ["rev-parse", "HEAD"], env=environment,
                                       text=True, timeout=5).strip()

    def swift_evidence(self, cwd, environment):
        self.assertTrue((cwd / "Tests/ComputerMCPMacOSTests" / DRIVER.FIXTURE).is_file())
        Path(environment["COMPUTER_MCP_CUA_CASES"]).write_text(json.dumps({
            "kind": "deterministic", "run_id": environment["COMPUTER_MCP_CUA_RUN_ID"],
            "tests_executed": 1, "cases": sorted(DRIVER.CASES),
        }))
        return "print('mock Swift completed')"

    def run_mocked(self, test_process=None):
        popen = subprocess.Popen

        def launch(command, *args, **kwargs):
            if command[0] == "/usr/bin/swift":
                program = "pass"
                if command[1] == "test":
                    self.assertEqual(command[command.index("--test-product") + 1],
                                     "ComputerMCPMacOSTests")
                    self.assertEqual(command[command.index("--filter") + 1],
                                     "ComputerUseSourceIntegrationTests")
                    respond = test_process or self.swift_evidence
                    program = respond(kwargs["cwd"], kwargs["env"])
                else:
                    self.assertEqual(command[1], "build")
                    self.assertEqual(command[-2:], ["--product", "computer-mcp-execution-bootstrap"])
                command = [sys.executable, "-B", "-c", program]
            return popen(command, *args, **kwargs)

        with patch.object(subprocess, "Popen", side_effect=launch):
            DRIVER.run(self.args)

    def test_requires_exact_clean_checkout(self):
        DRIVER.verify_source(self.host, self.args.host_sha)
        with self.assertRaisesRegex(ValueError, "differs"):
            DRIVER.verify_source(self.host, "b" * 40)
        (self.host / "untracked").touch()
        with self.assertRaisesRegex(ValueError, "must be clean"):
            DRIVER.verify_source(self.host, self.args.host_sha)
        for value in ("master", "a" * 7, "A" * 40, "0" * 41):
            with self.assertRaises(argparse.ArgumentTypeError):
                DRIVER.revision(value)

    def test_output_and_sources_must_be_disjoint(self):
        for output in (self.host / "ignored", self.plugin / "ignored", self.root):
            with self.assertRaises(ValueError):
                DRIVER.validate_locations(self.host, self.plugin, output)
        with self.assertRaises(ValueError):
            DRIVER.validate_locations(self.host, self.host / "nested", self.output)
        self.output.symlink_to(self.root / "missing")
        with self.assertRaises(ValueError):
            DRIVER.validate_locations(self.host, self.plugin, self.output)

    def test_output_cannot_overlap_case_aliased_checkouts(self):
        if not self.host.with_name("HOST").is_dir():
            self.skipTest("Temporary filesystem is case-sensitive")

        for output in (self.host.with_name("HOST") / "ignored" / "result",
                       self.plugin.with_name("PLUGIN") / "ignored" / "result",
                       self.root.with_name(self.root.name.upper())):
            with self.subTest(output=output), self.assertRaisesRegex(ValueError, "outside both"):
                DRIVER.validate_locations(self.host, self.plugin, DRIVER.absolute(output))

    def test_source_checkouts_cannot_be_case_aliases_or_nested(self):
        host_alias = self.host.with_name("HOST")
        if not host_alias.is_dir():
            self.skipTest("Temporary filesystem is case-sensitive")

        (self.host / "nested").mkdir()
        for plugin in (host_alias, host_alias / "nested"):
            with self.subTest(plugin=plugin), self.assertRaisesRegex(ValueError, "separate, non-nested"):
                DRIVER.validate_locations(self.host, DRIVER.absolute(plugin), self.output)

    def test_success_exports_without_editing_inputs_and_removes_owned_trees(self):
        original = {name: (self.plugin / name).read_bytes() for name in DRIVER.INPUTS}
        self.run_mocked()
        receipt = json.loads((self.output / "receipt.json").read_text())
        self.assertEqual(receipt["status"], "passed")
        self.assertEqual(receipt["cleanup"], "confirmed")
        self.assertFalse(receipt["native_verified"])
        self.assertEqual(receipt["host_sha"], self.args.host_sha)
        self.assertEqual(receipt["plugin_sha"], self.args.plugin_sha)
        self.assertEqual(set(receipt["cases"]), DRIVER.CASES)
        self.assertEqual(original, {name: (self.plugin / name).read_bytes() for name in DRIVER.INPUTS})
        for name in ("host-source", "plugin-source"):
            self.assertFalse((self.output / name).exists())
        self.assertFalse((self.host / "Tests/ComputerMCPMacOSTests" / DRIVER.FIXTURE).exists())

    def test_zero_case_stale_and_duplicate_evidence_cannot_pass(self):
        good = {"kind": "deterministic", "run_id": "this-run", "tests_executed": 1,
                "cases": sorted(DRIVER.CASES)}
        for changes in ({"cases": []}, {"run_id": "old-run"}, {"tests_executed": 0},
                        {"tests_executed": True}, {"cases": sorted(DRIVER.CASES) * 2}):
            with self.assertRaises(ValueError):
                DRIVER.validate_evidence(good | changes, "this-run")

    def test_no_matching_swift_test_cannot_report_success(self):
        def no_test(*arguments):
            return "pass"
        with self.assertRaises(FileNotFoundError):
            self.run_mocked(no_test)
        receipt = json.loads((self.output / "receipt.json").read_text())
        self.assertEqual(receipt["status"], "failed")
        self.assertIn("unverified", receipt["cleanup"])
        self.assertFalse((self.output / "host-source").exists())

    def test_command_failure_retains_logs_and_removes_exports(self):
        def failure(*arguments):
            return "print('failure evidence'); raise SystemExit(7)"
        with self.assertRaisesRegex(RuntimeError, "exited 7"):
            self.run_mocked(failure)
        self.assertEqual((self.output / "swift-test.log").read_text(), "failure evidence\n")
        self.assertFalse((self.output / "plugin-source").exists())
        self.assertEqual(json.loads((self.output / "receipt.json").read_text())["status"], "failed")

    def test_source_change_during_execution_invalidates_success(self):
        def mutate(*arguments):
            program = self.swift_evidence(*arguments)
            (self.plugin / "computer-mcp-plugin.toml").write_text("changed")
            return program
        with self.assertRaisesRegex(ValueError, "must be clean"):
            self.run_mocked(mutate)
        self.assertEqual(json.loads((self.output / "receipt.json").read_text())["status"], "failed")

    def test_archive_rejects_escape_and_links(self):
        for name, kind in (("../escape", tarfile.REGTYPE), ("link", tarfile.SYMTYPE)):
            archive = self.root / "source.tar"
            with tarfile.open(archive, "w") as output:
                item = tarfile.TarInfo(name)
                item.type = kind
                item.linkname = "/outside"
                output.addfile(item, io.BytesIO())
            with self.assertRaises(ValueError):
                DRIVER.extract_source(archive, self.root / ("unpack-" + str(kind)))
        self.assertFalse((self.root / "escape").exists())

    def test_archive_preserves_executable_mode_and_bytes(self):
        archive = self.root / "source.tar"
        with tarfile.open(archive, "w") as output:
            item = tarfile.TarInfo("bin/peer")
            item.mode, item.size = 0o755, 4
            output.addfile(item, io.BytesIO(b"peer"))
        unpacked = self.root / "unpacked"
        DRIVER.extract_source(archive, unpacked)
        self.assertEqual((unpacked / "bin/peer").read_bytes(), b"peer")
        self.assertEqual((unpacked / "bin/peer").stat().st_mode & 0o777, 0o755)

    def test_bounded_process_execution_and_failure(self):
        log = self.root / "command.log"
        DRIVER.run_process([sys.executable, "-B", "-c", "print('owned child')"], self.root,
                           dict(os.environ), log, 2)
        self.assertIn("owned child", log.read_text())
        with self.assertRaisesRegex(RuntimeError, "exited 3"):
            DRIVER.run_process([sys.executable, "-B", "-c", "raise SystemExit(3)"], self.root,
                               dict(os.environ), log, 2)
        with self.assertRaises(TimeoutError):
            DRIVER.run_process([sys.executable, "-B", "-c", "import time; time.sleep(10)"],
                               self.root, dict(os.environ), log, 0.1)


if __name__ == "__main__":
    unittest.main()

import importlib.util
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
import zipfile

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("build_package", ROOT / "scripts/build_package.py")
BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILDER)


class PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.output = Path(temporary.name)
        cls.artifact, cls.receipt = cls.build(cls.output / "first")

    @staticmethod
    def build(output):
        result = subprocess.run(
            [str(ROOT / "scripts/build-package.sh"), str(output)],
            text=True, capture_output=True, timeout=10, check=True)
        return output / "computer-use.zip", json.loads(result.stdout)

    def test_reproducible_owned_contents(self):
        first = self.artifact.read_bytes()
        other, _ = self.build(self.output / "second")
        second = other.read_bytes()
        self.assertEqual(first, second)
        self.assertEqual(self.receipt["id"], "computer-use")
        self.assertEqual(self.receipt["sha256"], hashlib.sha256(first).hexdigest())
        with zipfile.ZipFile(self.artifact) as archive:
            self.assertEqual(set(archive.namelist()), {
                "README.md", "computer-mcp-plugin.toml",
                ".github/assets/logo/logo-light.png",
                ".github/assets/logo/logo-dark.png",
                "LICENSE", "THIRD_PARTY_NOTICES.md", "ThirdPartyNotices.txt",
                "CONTRIBUTING.md", "docs/README.md",
                "docs/Architecture/README.md",
                "docs/Architecture/Package.md",
                "docs/Architecture/Documentation.md",
                "docs/Reference/Release.md",
                "docs/Reference/HostIntegration.md",
                "skills/observe-act-verify/SKILL.md",
                "skills/observe-act-verify/agents/openai.yaml",
            })
            for name in ("LICENSE", "THIRD_PARTY_NOTICES.md", "ThirdPartyNotices.txt",
                         ".github/assets/logo/logo-light.png",
                         ".github/assets/logo/logo-dark.png"):
                self.assertEqual(archive.read(name), (ROOT / name).read_bytes())
            for item in archive.infolist():
                self.assertEqual(item.date_time, (1980, 1, 1, 0, 0, 0))
                self.assertEqual((item.external_attr >> 16) & 0o777, 0o644)

    def test_archived_declarations_and_native_stdio_binding(self):
        with zipfile.ZipFile(self.artifact) as archive:
            manifest = tomllib.loads(archive.read("computer-mcp-plugin.toml").decode())
            self.assertEqual(manifest["skills"], [{"id": "guidance", "path": "skills"}])
            self.assertTrue(archive.read("skills/observe-act-verify/SKILL.md"))
        self.assertEqual(manifest["id"], "computer-use")
        self.assertEqual(manifest["version"], self.receipt["version"])
        self.assertIs(type(manifest["plugin_api"]), int)
        self.assertEqual(manifest["plugin_api"], 1)
        self.assertEqual(manifest["compatibility"]["minimum_host"], "0.1.0")
        self.assertEqual(sorted(entry["id"] for entry in manifest["permissions"]),
                         ["desktop-control", "screen"])
        for entry in manifest["permissions"]:
            self.assertEqual(set(entry), {"id", "access", "purpose"})
            self.assertEqual(entry["access"], "allow")
            self.assertTrue(entry["purpose"].strip())
        self.assertNotIn("sandbox", manifest)
        self.assertEqual(manifest.get("cli", []), [])

        native, = manifest["mcp"]
        self.assertEqual(set(native), {"id", "transport", "executable", "args", "prefix",
                                       "capabilities"})
        self.assertEqual(native["id"], "native")
        self.assertEqual(native["transport"], "stdio")
        self.assertEqual(native["prefix"], "computer-use")
        self.assertEqual(native["capabilities"], ["tools"])
        dependency, = manifest["dependencies"]
        self.assertEqual(native["executable"], {"dependency": dependency["id"]})
        self.assertEqual(dependency["applications"], [{
            "bundle_identifier": "com.openai.sky.CUAService",
            "executable": "Contents/SharedSupport/SkyComputerUseClient.app/Contents/MacOS/"
                          "SkyComputerUseClient",
        }])

        scenario = json.loads((ROOT / "tests/fixtures/package-smoke.json").read_text())
        call = scenario["call"]
        self.assertEqual(call["kind"], "mcp")
        self.assertEqual(call["component"], native["id"])
        self.assertEqual(dependency["id"], "computer-use-client")
        source = ROOT / "tests/fixtures/native_mcp.c"
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            peer = home / "SkyComputerUseClient"
            subprocess.run(["cc", "-Wall", "-Wextra", "-Werror", str(source), "-o", str(peer)],
                           capture_output=True, timeout=10, check=True)
            command, = dependency["commands"]
            executable = shutil.which(command, path=temp)
            self.assertEqual(executable, str(peer))
            messages = [
                {"id": 1, "method": "initialize", "params": {
                    "protocolVersion": "2025-03-26", "capabilities": {},
                    "clientInfo": {"name": "package-test", "version": "1"},
                }},
                {"method": "notifications/initialized"},
                {"id": 2, "method": "tools/list"},
                {"id": 3, "method": "tools/call", "params": {
                    "name": call["tool"], "arguments": call["arguments"],
                }},
            ]
            result = subprocess.run(
                [executable, *native["args"]], cwd=home, text=True, capture_output=True,
                env={key: temp for key in ("HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "TMPDIR")},
                input="".join(json.dumps({"jsonrpc": "2.0", **message}) + "\n"
                              for message in messages),
                timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)
            initialized, listed, called = map(json.loads, result.stdout.splitlines())
            self.assertEqual([reply["id"] for reply in (initialized, listed, called)], [1, 2, 3])
            self.assertIn("tools", initialized["result"]["capabilities"])
            self.assertIn(call["tool"], [tool["name"] for tool in listed["result"]["tools"]])
            expected = scenario["expected"]["structuredContent"]["result"]
            self.assertEqual(called["result"]["isError"], expected["isError"])
            self.assertEqual(called["result"]["content"], expected["content"])
            for key, value in expected["structuredContent"].items():
                self.assertEqual(called["result"]["structuredContent"][key], value)
            self.assertEqual((home / "cua-peer-calls.log").read_text().splitlines(),
                             [call["tool"]])

    def test_rejects_links_oversize_and_special_files(self):
        for kind in ("file-link", "root-link", "documentation-link", "oversize", "fifo"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temp:
                root = Path(temp) / "source"
                root.mkdir()
                for name in ("README.md", "CONTRIBUTING.md", "computer-mcp-plugin.toml",
                             "LICENSE", "THIRD_PARTY_NOTICES.md", "ThirdPartyNotices.txt"):
                    shutil.copyfile(ROOT / name, root / name)
                shutil.copytree(ROOT / ".github/assets/logo", root / ".github/assets/logo")
                shutil.copytree(ROOT / "skills", root / "skills")
                shutil.copytree(ROOT / "docs", root / "docs")
                target = root / "skills" / "unsafe"
                if kind == "file-link":
                    target.symlink_to(root / "README.md")
                elif kind == "root-link":
                    (root / "skills").rename(root / "guidance")
                    (root / "skills").symlink_to(root / "guidance", target_is_directory=True)
                elif kind == "documentation-link":
                    (root / "docs" / "unsafe").symlink_to(root / "README.md")
                elif kind == "oversize":
                    target.write_bytes(b"x" * 1_048_577)
                else:
                    import os
                    os.mkfifo(target)
                with self.assertRaises(ValueError):
                    BUILDER.package_bytes(root)

    def test_skips_hidden_files_and_python_caches(self):
        expected, _ = BUILDER.package_bytes(ROOT)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "source"
            shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            (root / "docs" / ".DS_Store").write_bytes(b"finder")
            (root / "skills" / "__pycache__").mkdir()
            (root / "skills" / "__pycache__" / "cached.pyc").write_bytes(b"cache")
            (root / "skills" / "stale.pyc").write_bytes(b"cache")
            actual, _ = BUILDER.package_bytes(root)
        self.assertEqual(actual, expected)

    def test_requires_license_notices_and_logos(self):
        for name in ("LICENSE", "THIRD_PARTY_NOTICES.md", "ThirdPartyNotices.txt",
                         ".github/assets/logo/logo-light.png",
                         ".github/assets/logo/logo-dark.png"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                root = Path(temp) / "source"
                shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
                (root / name).unlink()
                with self.assertRaises(FileNotFoundError):
                    BUILDER.package_bytes(root)

    def test_command_is_idempotent_but_never_overwrites_different_output(self):
        with tempfile.TemporaryDirectory() as temp:
            command = [sys.executable, str(ROOT / "scripts/build_package.py"), temp]
            first = subprocess.run(command, capture_output=True, timeout=10)
            second = subprocess.run(command, capture_output=True, timeout=10)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(first.stdout, second.stdout)
            artifact = Path(temp) / "computer-use.zip"
            artifact.write_bytes(b"keep")
            failed = subprocess.run(command, capture_output=True, timeout=10)
            self.assertNotEqual(failed.returncode, 0)
            self.assertEqual(artifact.read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()

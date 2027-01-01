import ctypes
import os
import subprocess
import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import windows_flight as w
import windows_flight_guest as guest


class Tests(unittest.TestCase):
    def test_exact_main_artifact(self):
        sha = "a" * 40
        run = dict(id=123, head_sha=sha, head_branch="main", event="push", conclusion="success",
                   head_repository={"full_name": w.REPO}, path=".github/workflows/combined.yml")
        artifact = dict(id=456, name=f"AllTheCreate-{sha[:7]}.mrpack", expired=False)
        self.assertEqual(w.select_pack(sha, [run], lambda _: [artifact]), (456, 123))
        for change in (dict(event="pull_request"), dict(head_sha="b" * 40), dict(conclusion="failure"),
                       dict(head_branch="feature"), dict(head_repository={"full_name": "other/repo"})):
            self.assertIsNone(w.select_pack(sha, [{**run, **change}], lambda _: [artifact]))
        self.assertIsNone(w.select_pack(sha, [run], lambda _: [{**artifact, "expired": True}]))

    def test_pack_paths_and_origins(self):
        self.assertEqual(w.safe_parts("mods/example.jar"), ("mods", "example.jar"))
        for path in ("../outside", "mods/../secret", "mods/C:thing", "mods/CON.jar", "mods/a.", "mods/a\\b", "/x"):
            with self.assertRaises(ValueError):
                w.safe_parts(path)
        self.assertEqual(w.validate_download("https://edge.forgecdn.net/file"), w.CF_HOST)
        for url in ("http://cdn.modrinth.com/file", "https://127.0.0.1/file", "https://cdn.modrinth.com@evil.example/foo"):
            with self.assertRaises(ValueError):
                w.validate_download(url)

    def test_prism_components_and_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "cfg"
            path.write_text("[General]\nMaxMemAlloc=999\n[Other]\nfoo=bar\n")
            guest.patch_cfg(path, {"MaxMemAlloc": 8192, "OverrideMemory": "true"})
            self.assertIn("[General]\nMaxMemAlloc=8192\nOverrideMemory=true\n[Other]", path.read_text())
            path.write_text(json.dumps({"components": [{"uid": "net.minecraft", "version": "1.21.1"},
                                                        {"uid": "net.neoforged", "version": "21.1.269"}]}))
            guest.verify_components(path, {"minecraft": "1.21.1", "neoforge": "21.1.269"})
            with self.assertRaises(ValueError):
                guest.verify_components(path, {"minecraft": "1.21.1", "neoforge": "21.1.268"})

    def test_no_online_account_or_tokens(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            (base / "data").mkdir()
            path = base / "data/accounts.json"
            path.write_text(json.dumps({"accounts": [{"type": "Offline"}]}))
            guest.verify_account(base)
            for accounts in ([{"type": "MSA"}], [{"type": "Offline", "refreshToken": "credential"}],
                             [{"type": "Offline"}, {"type": "Offline"}]):
                path.write_text(json.dumps({"accounts": accounts}))
                with self.assertRaises(ValueError):
                    guest.verify_account(base)

    def test_require_network_denial(self):
        with patch("windows_flight_guest.socket.create_connection", side_effect=OSError):
            guest.check_network(["192.0.2.1:443"])
        with patch("windows_flight_guest.socket.create_connection"):
            with self.assertRaisesRegex(RuntimeError, "Network denial failed"):
                guest.check_network(["192.0.2.1:443"])

    @unittest.skipUnless(os.name == "nt", "Windows Job Object API")
    def test_real_job_closes_descendant_on_worker_exit(self):
        tools = pathlib.Path(__file__).resolve().parents[1] / "tools"
        code = ("import sys, subprocess; sys.path.insert(0, " + repr(str(tools)) +
                "); import windows_flight_guest as g; job=g.restrict_job(4, 20); "
                "child=subprocess.Popen([sys.executable, '-c', 'import time;time.sleep(60)'], "
                "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); print(child.pid, flush=True)")
        child_pid = int(subprocess.check_output([sys.executable, "-c", code], text=True, timeout=20).strip())
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.WaitForSingleObject.restype = wintypes.DWORD
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        process = kernel.OpenProcess(0x00100000, False, child_pid)
        if process:
            try:
                self.assertEqual(kernel.WaitForSingleObject(process, 5000), 0)
            finally:
                kernel.CloseHandle(process)
        else:
            self.assertEqual(ctypes.get_last_error(), 87)  # process no longer exists

    def test_plex_unknown_is_never_idle(self):
        self.assertFalse(w.plex_idle(""))
        with patch("windows_flight.urllib.request.build_opener") as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = b'<MediaContainer size="0"/>'
            self.assertTrue(w.plex_idle("test-token"))
            response.read.return_value = b'<MediaContainer size="1"><Video/></MediaContainer>'
            self.assertFalse(w.plex_idle("test-token"))
            response.read.return_value = b'invalid'
            self.assertFalse(w.plex_idle("test-token"))


if __name__ == "__main__":
    unittest.main()

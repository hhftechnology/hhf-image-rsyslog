import unittest
from unittest.mock import patch
import native

class NativeGuardTest(unittest.TestCase):
    def check(self, endpoints, expect_pass, status="running", arch="amd64", machine=None, runner=None):
        host, arch_name = native.NATIVE[arch]
        parts = ["Driver: docker-container"]
        for ep in endpoints:
            parts += ["Endpoint: " + ep, "Status: " + status, "Platforms: linux/" + arch]
        out = ["default", native.SOCKET, "linux/" + host, "\n".join(parts)]
        with patch.dict(native.os.environ, {"RUNNER_ARCH": runner or arch_name,
                                            "DOCKER_HOST": "", "DOCKER_CONTEXT": ""}, clear=True), \
             patch.object(native.platform, "machine", return_value=machine or host), \
             patch.object(native, "capture", side_effect=out):
            if expect_pass:
                self.assertTrue(native.check_native(arch, "local-builder")["native"])
            else:
                with self.assertRaises(ValueError):
                    native.check_native(arch, "local-builder")

    def test_local_socket(self):
        self.check([native.SOCKET], True)
        self.check([native.SOCKET], True, arch="arm64")

    def test_default_context(self):
        self.check(["default"], True)

    def test_remote_and_other_local_socket(self):
        for endpoint in ("tcp://localhost:2375", "ssh://host", "unix:///other/socket"):
            self.check([endpoint], False)

    def test_multiple_nodes(self):
        self.check(["default", native.SOCKET], False)

    def test_stopped(self):
        self.check([native.SOCKET], False, status="stopped")

    def test_wrong_host_arch(self):
        self.check([native.SOCKET], False, machine="aarch64")

    def test_owner_manual_exact_ref_only(self):
        repo = "hhftechnology/hhf-image-example"
        env = {"GITHUB_REPOSITORY": repo, "GITHUB_EVENT_NAME": "workflow_dispatch"}
        for ref in ("refs/heads/main", "refs/heads/fix/native-portability"):
            native.check_owner_dispatch(repo, dict(env, GITHUB_REF=ref))
        for ref in ("refs/pull/1/merge", "refs/heads/dev", "refs/tags/v1"):
            with self.assertRaises(ValueError):
                native.check_owner_dispatch(repo, dict(env, GITHUB_REF=ref))
        for bad in (dict(env, GITHUB_REF="refs/heads/main", GITHUB_EVENT_NAME="pull_request"),
                    dict(env, GITHUB_REF="refs/heads/main", GITHUB_REPOSITORY="other/fork")):
            with self.assertRaises(ValueError):
                native.check_owner_dispatch(repo, bad)

if __name__ == "__main__":
    unittest.main()

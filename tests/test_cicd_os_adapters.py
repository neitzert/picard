"""Tests for CI/CD platform and OS-level substrate adapters (0.5.0 batch)."""

import json
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

class _FakeResp:
    def __init__(self, status=200, data=None):
        self.status = status
        self._data = data if data is not None else {}

    async def json(self):
        return self._data

    def raise_for_status(self):
        if self.status >= 400:
            raise Exception(f"HTTP {self.status}")

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        pass


class _FakeSess:
    def __init__(self, responses: dict | None = None, default=None):
        self._r = responses or {}
        self._default = default or _FakeResp()

    def _resp(self, method: str):
        return self._r.get(method, self._default)

    def get(self, *a, **kw):
        return self._resp("get")

    def post(self, *a, **kw):
        return self._resp("post")

    def put(self, *a, **kw):
        return self._resp("put")

    def patch(self, *a, **kw):
        return self._resp("patch")

    def delete(self, *a, **kw):
        return self._resp("delete")

    def request(self, *a, **kw):
        return self._resp("request")

    async def close(self):
        pass


CHUNK = "PCHK:2:abc12345:0:0:1:dGVzdA"


# ---------------------------------------------------------------------------
# github-actions-var
# ---------------------------------------------------------------------------

from picard.adapters.github_actions_var_adapter import GitHubActionsVarAdapter


class TestGitHubActionsVar:
    def test_profile(self):
        a = GitHubActionsVarAdapter(token="t", owner="o", repo="r")
        p = a.profile()
        assert p.name == "github-actions-var"
        assert p.persistent is True

    @pytest.mark.asyncio
    async def test_write(self):
        a = GitHubActionsVarAdapter(token="t", owner="o", repo="r")
        a._session = _FakeSess(default=_FakeResp(201))
        ref = await a.write_chunk(CHUNK)
        assert ref.adapter_name == "github-actions-var"
        loc = json.loads(ref.location)
        assert loc["manifest"] == "abc12345"

    @pytest.mark.asyncio
    async def test_read(self):
        a = GitHubActionsVarAdapter(token="t", owner="o", repo="r")
        a._session = _FakeSess(default=_FakeResp(200, {"value": CHUNK}))
        ref = MagicMock()
        ref.location = json.dumps({"var": "PICARD_ABC12345_12345678", "manifest": "abc12345"})
        assert await a.read_chunk(ref) == CHUNK

    @pytest.mark.asyncio
    async def test_delete(self):
        a = GitHubActionsVarAdapter(token="t", owner="o", repo="r")
        a._session = _FakeSess(default=_FakeResp(204))
        ref = MagicMock()
        ref.location = json.dumps({"var": "PICARD_ABC12345_12345678", "manifest": "abc12345"})
        assert await a.delete_chunk(ref) is True

    @pytest.mark.asyncio
    async def test_list(self):
        a = GitHubActionsVarAdapter(token="t", owner="o", repo="r")
        data = {"variables": [{"name": "PICARD_ABC12345_AAAAAAAA"}, {"name": "OTHER_VAR"}]}
        a._session = _FakeSess(default=_FakeResp(200, data))
        refs = await a.list_chunks("abc12345")
        assert len(refs) == 1

    @pytest.mark.asyncio
    async def test_health_no_creds(self):
        a = GitHubActionsVarAdapter()
        assert await a.health_check() is False


# ---------------------------------------------------------------------------
# circleci-env
# ---------------------------------------------------------------------------

from picard.adapters.circleci_env_adapter import CircleCIEnvAdapter


class TestCircleCIEnv:
    def test_profile(self):
        a = CircleCIEnvAdapter(token="t", project_slug="gh/org/repo")
        assert a.profile().name == "circleci-env"

    @pytest.mark.asyncio
    async def test_write(self):
        a = CircleCIEnvAdapter(token="t", project_slug="gh/org/repo")
        a._session = _FakeSess(default=_FakeResp(201, {"name": "X", "value": CHUNK}))
        ref = await a.write_chunk(CHUNK)
        assert ref.adapter_name == "circleci-env"

    @pytest.mark.asyncio
    async def test_read(self):
        a = CircleCIEnvAdapter(token="t", project_slug="gh/org/repo")
        a._session = _FakeSess(default=_FakeResp(200, {"name": "X", "value": CHUNK}))
        ref = MagicMock()
        ref.location = json.dumps({"var": "PICARD_ABC12345_00000000", "manifest": "abc12345"})
        assert await a.read_chunk(ref) == CHUNK

    @pytest.mark.asyncio
    async def test_health_no_creds(self):
        a = CircleCIEnvAdapter()
        assert await a.health_check() is False


# ---------------------------------------------------------------------------
# travis-env
# ---------------------------------------------------------------------------

from picard.adapters.travis_env_adapter import TravisEnvAdapter


class TestTravisEnv:
    def test_profile(self):
        a = TravisEnvAdapter(token="t", repo_slug="org/repo")
        assert a.profile().name == "travis-env"

    @pytest.mark.asyncio
    async def test_write(self):
        a = TravisEnvAdapter(token="t", repo_slug="org/repo")
        a._session = _FakeSess(default=_FakeResp(200, {"id": "ev-1", "name": "X"}))
        ref = await a.write_chunk(CHUNK)
        assert ref.adapter_name == "travis-env"

    @pytest.mark.asyncio
    async def test_health_no_creds(self):
        a = TravisEnvAdapter()
        assert await a.health_check() is False


# ---------------------------------------------------------------------------
# buildkite-meta
# ---------------------------------------------------------------------------

from picard.adapters.buildkite_meta_adapter import BuildkiteMetaAdapter


class TestBuildkiteMeta:
    def test_profile(self):
        a = BuildkiteMetaAdapter(token="t", org_slug="org", pipeline_slug="pl", build_number="42")
        assert a.profile().name == "buildkite-meta"
        assert a.profile().max_chunk_bytes == 100_000

    @pytest.mark.asyncio
    async def test_write(self):
        a = BuildkiteMetaAdapter(token="t", org_slug="org", pipeline_slug="pl", build_number="42")
        a._session = _FakeSess(default=_FakeResp(201))
        ref = await a.write_chunk(CHUNK)
        loc = json.loads(ref.location)
        assert loc["key"].startswith("picard:abc12345:")

    @pytest.mark.asyncio
    async def test_health_no_creds(self):
        a = BuildkiteMetaAdapter()
        assert await a.health_check() is False


# ---------------------------------------------------------------------------
# teamcity-param
# ---------------------------------------------------------------------------

from picard.adapters.teamcity_param_adapter import TeamCityParamAdapter


class TestTeamCityParam:
    def test_profile(self):
        a = TeamCityParamAdapter(url="http://tc", token="t", build_type_id="MyBT")
        assert a.profile().name == "teamcity-param"

    @pytest.mark.asyncio
    async def test_write(self):
        a = TeamCityParamAdapter(url="http://tc", token="t", build_type_id="MyBT")
        a._session = _FakeSess(default=_FakeResp(200, {"name": "picard.abc12345.x", "value": CHUNK}))
        ref = await a.write_chunk(CHUNK)
        loc = json.loads(ref.location)
        assert loc["param"].startswith("picard.abc12345.")

    @pytest.mark.asyncio
    async def test_health_no_creds(self):
        a = TeamCityParamAdapter()
        assert await a.health_check() is False


# ---------------------------------------------------------------------------
# drone-var
# ---------------------------------------------------------------------------

from picard.adapters.drone_var_adapter import DroneVarAdapter


class TestDroneVar:
    def test_profile(self):
        a = DroneVarAdapter(token="t", server="http://drone", owner="o", repo="r")
        assert a.profile().name == "drone-var"
        assert a.profile().max_chunk_bytes == 180

    @pytest.mark.asyncio
    async def test_write_encode_decode(self):
        a = DroneVarAdapter(token="t", server="http://drone", owner="o", repo="r")
        a._session = _FakeSess(default=_FakeResp(200))
        short_chunk = "PCHK:2:abc12345:0:0:1:x"
        ref = await a.write_chunk(short_chunk)
        loc = json.loads(ref.location)
        decoded = a._decode_name(loc["name"])
        assert decoded == short_chunk

    @pytest.mark.asyncio
    async def test_read_decodes_name(self):
        a = DroneVarAdapter(token="t", server="http://drone", owner="o", repo="r")
        short_chunk = "PCHK:2:abc12345:0:0:1:x"
        name = a._encode_name("abc12345", short_chunk)
        ref = MagicMock()
        ref.location = json.dumps({"name": name, "manifest": "abc12345"})
        assert await a.read_chunk(ref) == short_chunk


# ---------------------------------------------------------------------------
# woodpecker-secret
# ---------------------------------------------------------------------------

from picard.adapters.woodpecker_secret_adapter import WoodpeckerSecretAdapter


class TestWoodpeckerSecret:
    def test_profile(self):
        a = WoodpeckerSecretAdapter(token="t", server="http://wp", owner="o", repo="r")
        assert a.profile().name == "woodpecker-secret"

    @pytest.mark.asyncio
    async def test_encode_decode(self):
        a = WoodpeckerSecretAdapter()
        short_chunk = "PCHK:2:abc12345:0:0:1:x"
        name = a._encode_name("abc12345", short_chunk)
        assert a._decode_name(name) == short_chunk

    def test_decode_invalid(self):
        a = WoodpeckerSecretAdapter()
        assert a._decode_name("not_a_valid_name") is None


# ---------------------------------------------------------------------------
# terraform-cloud-var
# ---------------------------------------------------------------------------

from picard.adapters.terraform_cloud_var_adapter import TerraformCloudVarAdapter


class TestTerraformCloudVar:
    def test_profile(self):
        a = TerraformCloudVarAdapter(token="t", workspace_id="ws-xxx")
        assert a.profile().name == "terraform-cloud-var"
        assert a.profile().max_chunk_bytes == 256_000

    @pytest.mark.asyncio
    async def test_write(self):
        a = TerraformCloudVarAdapter(token="t", workspace_id="ws-xxx")
        resp_data = {"data": {"id": "var-123", "attributes": {"key": "PICARD_ABC12345_X"}}}
        a._session = _FakeSess(default=_FakeResp(200, resp_data))
        ref = await a.write_chunk(CHUNK)
        loc = json.loads(ref.location)
        assert loc["id"] == "var-123"

    @pytest.mark.asyncio
    async def test_health_no_creds(self):
        a = TerraformCloudVarAdapter()
        assert await a.health_check() is False


# ---------------------------------------------------------------------------
# sops-secret
# ---------------------------------------------------------------------------

from picard.adapters.sops_secret_adapter import SopsSecretAdapter


class TestSopsSecret:
    def test_profile(self):
        a = SopsSecretAdapter()
        assert a.profile().name == "sops-secret"
        assert a.profile().persistent is True

    @pytest.mark.asyncio
    async def test_health_no_sops(self):
        a = SopsSecretAdapter()
        with patch("asyncio.create_subprocess_exec", side_effect=FileNotFoundError):
            assert await a.health_check() is False


# ---------------------------------------------------------------------------
# ansible-vault-var
# ---------------------------------------------------------------------------

from picard.adapters.ansible_vault_var_adapter import AnsibleVaultVarAdapter


class TestAnsibleVaultVar:
    def test_profile(self):
        a = AnsibleVaultVarAdapter()
        assert a.profile().name == "ansible-vault-var"

    @pytest.mark.asyncio
    async def test_health_no_ansible(self):
        a = AnsibleVaultVarAdapter(password="secret")
        with patch("asyncio.create_subprocess_exec", side_effect=FileNotFoundError):
            assert await a.health_check() is False


# ---------------------------------------------------------------------------
# k8s-annotation
# ---------------------------------------------------------------------------

from picard.adapters.k8s_annotation_adapter import K8sAnnotationAdapter


class TestK8sAnnotation:
    def test_profile(self):
        a = K8sAnnotationAdapter(server="http://k8s", token="t")
        assert a.profile().name == "k8s-annotation"
        assert a.profile().max_chunk_bytes == 240_000

    @pytest.mark.asyncio
    async def test_health_no_server(self):
        a = K8sAnnotationAdapter()
        assert await a.health_check() is False

    @pytest.mark.asyncio
    async def test_write(self):
        a = K8sAnnotationAdapter(server="http://k8s", token="t", namespace="default")
        get_resp = _FakeResp(200, {"metadata": {"annotations": {}}})
        post_resp = _FakeResp(200, {"metadata": {"name": "picard-store"}})
        patch_resp = _FakeResp(200, {"metadata": {"annotations": {}}})
        sess = _FakeSess({"get": get_resp, "post": post_resp, "patch": patch_resp})
        a._session = sess
        ref = await a.write_chunk(CHUNK)
        loc = json.loads(ref.location)
        assert loc["key"].startswith("picard.io/")


# ---------------------------------------------------------------------------
# coolify-env
# ---------------------------------------------------------------------------

from picard.adapters.coolify_env_adapter import CoolifyEnvAdapter


class TestCoolifyEnv:
    def test_profile(self):
        a = CoolifyEnvAdapter(token="t", server_url="http://coolify", app_uuid="app-1")
        assert a.profile().name == "coolify-env"

    @pytest.mark.asyncio
    async def test_write(self):
        a = CoolifyEnvAdapter(token="t", server_url="http://coolify", app_uuid="app-1")
        a._session = _FakeSess(default=_FakeResp(200, {"uuid": "env-123"}))
        ref = await a.write_chunk(CHUNK)
        loc = json.loads(ref.location)
        assert loc["uuid"] == "env-123"

    @pytest.mark.asyncio
    async def test_health_no_creds(self):
        a = CoolifyEnvAdapter()
        assert await a.health_check() is False


# ---------------------------------------------------------------------------
# dokku-env
# ---------------------------------------------------------------------------

from picard.adapters.dokku_env_adapter import DokkuEnvAdapter


class TestDokkuEnv:
    def test_profile(self):
        a = DokkuEnvAdapter(host="myserver", app="myapp")
        assert a.profile().name == "dokku-env"

    @pytest.mark.asyncio
    async def test_health_no_host(self):
        a = DokkuEnvAdapter()
        assert await a.health_check() is False


# ---------------------------------------------------------------------------
# render-env
# ---------------------------------------------------------------------------

from picard.adapters.render_env_adapter import RenderEnvAdapter


class TestRenderEnv:
    def test_profile(self):
        a = RenderEnvAdapter(api_key="k", service_id="srv-xxx")
        assert a.profile().name == "render-env"

    @pytest.mark.asyncio
    async def test_write(self):
        a = RenderEnvAdapter(api_key="k", service_id="srv-xxx")
        resp_data = [{"envVar": {"id": "ev-1", "key": "PICARD_ABC12345_X", "value": CHUNK}}]
        a._session = _FakeSess(default=_FakeResp(200, resp_data))
        ref = await a.write_chunk(CHUNK)
        assert ref.adapter_name == "render-env"

    @pytest.mark.asyncio
    async def test_health_no_creds(self):
        a = RenderEnvAdapter()
        assert await a.health_check() is False


# ---------------------------------------------------------------------------
# dconf-key
# ---------------------------------------------------------------------------

from picard.adapters.dconf_key_adapter import DconfKeyAdapter


class TestDconfKey:
    def test_profile(self):
        a = DconfKeyAdapter()
        assert a.profile().name == "dconf-key"
        assert a.profile().tags["platform"] == "linux"

    @pytest.mark.asyncio
    async def test_health_no_dconf(self):
        a = DconfKeyAdapter()
        with patch("asyncio.create_subprocess_exec", side_effect=FileNotFoundError):
            assert await a.health_check() is False


# ---------------------------------------------------------------------------
# systemd-dropin
# ---------------------------------------------------------------------------

from picard.adapters.systemd_dropin_adapter import SystemdDropinAdapter
import tempfile
import os


class TestSystemdDropin:
    def test_profile(self):
        with tempfile.TemporaryDirectory() as d:
            a = SystemdDropinAdapter(dropin_dir=d)
            assert a.profile().name == "systemd-dropin"
            assert a.profile().persistent is True

    @pytest.mark.asyncio
    async def test_write_read_delete(self):
        with tempfile.TemporaryDirectory() as d:
            a = SystemdDropinAdapter(dropin_dir=d)
            ref = await a.write_chunk(CHUNK)
            assert await a.read_chunk(ref) == CHUNK
            assert await a.delete_chunk(ref) is True
            assert await a.delete_chunk(ref) is False

    @pytest.mark.asyncio
    async def test_list(self):
        with tempfile.TemporaryDirectory() as d:
            a = SystemdDropinAdapter(dropin_dir=d)
            await a.write_chunk(CHUNK)
            await a.write_chunk(CHUNK)
            refs = await a.list_chunks("abc12345")
            assert len(refs) == 2


# ---------------------------------------------------------------------------
# macos-defaults
# ---------------------------------------------------------------------------

from picard.adapters.macos_defaults_adapter import MacOSDefaultsAdapter


class TestMacOSDefaults:
    def test_profile(self):
        a = MacOSDefaultsAdapter()
        assert a.profile().name == "macos-defaults"
        assert a.profile().tags["platform"] == "macos"

    @pytest.mark.asyncio
    async def test_health_no_defaults(self):
        a = MacOSDefaultsAdapter()
        with patch("asyncio.create_subprocess_exec", side_effect=FileNotFoundError):
            assert await a.health_check() is False


# ---------------------------------------------------------------------------
# ntfs-ads
# ---------------------------------------------------------------------------

from picard.adapters.ntfs_ads_adapter import NtfsAdsAdapter


class TestNtfsAds:
    def test_profile(self):
        a = NtfsAdsAdapter()
        assert a.profile().name == "ntfs-ads"

    @pytest.mark.asyncio
    async def test_health_not_windows(self):
        a = NtfsAdsAdapter()
        if sys.platform != "win32":
            assert await a.health_check() is False

    @pytest.mark.asyncio
    async def test_write_read_windows(self):
        if sys.platform != "win32":
            pytest.skip("NTFS ADS only on Windows")
        with tempfile.TemporaryDirectory() as d:
            a = NtfsAdsAdapter(storage_dir=d)
            ref = await a.write_chunk(CHUNK)
            result = await a.read_chunk(ref)
            assert result == CHUNK


# ---------------------------------------------------------------------------
# snap-config
# ---------------------------------------------------------------------------

from picard.adapters.snap_config_adapter import SnapConfigAdapter


class TestSnapConfig:
    def test_profile(self):
        a = SnapConfigAdapter()
        assert a.profile().name == "snap-config"
        assert a.profile().max_chunk_bytes == 4_000

    @pytest.mark.asyncio
    async def test_health_no_snap(self):
        a = SnapConfigAdapter()
        with patch("asyncio.create_subprocess_exec", side_effect=FileNotFoundError):
            assert await a.health_check() is False


# ---------------------------------------------------------------------------
# podman-label
# ---------------------------------------------------------------------------

from picard.adapters.podman_label_adapter import PodmanLabelAdapter


class TestPodmanLabel:
    def test_profile(self):
        a = PodmanLabelAdapter()
        assert a.profile().name == "podman-label"

    @pytest.mark.asyncio
    async def test_health_no_socket(self):
        a = PodmanLabelAdapter(socket_path="/nonexistent.sock")
        assert await a.health_check() is False


# ---------------------------------------------------------------------------
# windows-wmi
# ---------------------------------------------------------------------------

from picard.adapters.windows_wmi_adapter import WindowsWmiAdapter


class TestWindowsWmi:
    def test_profile(self):
        a = WindowsWmiAdapter()
        assert a.profile().name == "windows-wmi"

    @pytest.mark.asyncio
    async def test_health_not_windows(self):
        a = WindowsWmiAdapter()
        if sys.platform != "win32":
            assert await a.health_check() is False


# ---------------------------------------------------------------------------
# windows-named-pipe
# ---------------------------------------------------------------------------

from picard.adapters.windows_named_pipe_adapter import WindowsNamedPipeAdapter


class TestWindowsNamedPipe:
    def test_profile(self):
        a = WindowsNamedPipeAdapter()
        assert a.profile().name == "windows-named-pipe"
        assert a.profile().persistent is False

    @pytest.mark.asyncio
    async def test_write_read_delete(self):
        a = WindowsNamedPipeAdapter()
        ref = await a.write_chunk(CHUNK)
        assert await a.read_chunk(ref) == CHUNK
        assert await a.delete_chunk(ref) is True
        assert await a.delete_chunk(ref) is False

    @pytest.mark.asyncio
    async def test_list(self):
        a = WindowsNamedPipeAdapter()
        await a.write_chunk(CHUNK)
        await a.write_chunk(CHUNK)
        refs = await a.list_chunks("abc12345")
        assert len(refs) == 2

    @pytest.mark.asyncio
    async def test_health(self):
        a = WindowsNamedPipeAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)


# ---------------------------------------------------------------------------
# spacelift-env
# ---------------------------------------------------------------------------

from picard.adapters.spacelift_env_adapter import SpaceliftEnvAdapter


class TestSpaceliftEnv:
    def test_profile(self):
        a = SpaceliftEnvAdapter()
        assert a.profile().name == "spacelift-env"
        assert a.profile().max_chunk_bytes == 65_000

    @pytest.mark.asyncio
    async def test_health_no_creds(self):
        a = SpaceliftEnvAdapter()
        assert await a.health_check() is False

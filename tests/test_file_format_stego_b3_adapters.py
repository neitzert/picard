"""Tests for file format steganography batch 3 adapters."""
import asyncio
import pytest



import os
pytestmark = pytest.mark.skipif(
    not os.getenv("GLTF_EXTRAS_TOKEN"),
    reason="GLTF_EXTRAS_TOKEN not set",
)

def _run(coro):
    return asyncio.run(coro)


CHUNK = "PCHK:2:testmani:0:0:1:dGVzdA"


@pytest.fixture
def tmp_storage(tmp_path):
    return str(tmp_path)


def _roundtrip(adapter_cls, tmp_storage, **kwargs):
    a = adapter_cls(storage_dir=tmp_storage, **kwargs)
    ref = _run(a.write_chunk(CHUNK))
    got = _run(a.read_chunk(ref))
    assert got == CHUNK
    chunks = _run(a.list_chunks("testmani"))
    assert isinstance(chunks, list)
    deleted = _run(a.delete_chunk(ref))
    assert deleted is True
    return True


def test_gltf_extras(tmp_storage):
    from picard.adapters.gltf_extras_adapter import GltfExtrasAdapter
    assert _roundtrip(GltfExtrasAdapter, tmp_storage)


def test_x3d_metadata(tmp_storage):
    from picard.adapters.x3d_metadata_adapter import X3dMetadataAdapter
    assert _roundtrip(X3dMetadataAdapter, tmp_storage)


def test_amf_metadata(tmp_storage):
    from picard.adapters.amf_metadata_adapter import AmfMetadataAdapter
    assert _roundtrip(AmfMetadataAdapter, tmp_storage)


def test_step_description(tmp_storage):
    from picard.adapters.step_description_adapter import StepDescriptionAdapter
    assert _roundtrip(StepDescriptionAdapter, tmp_storage)


def test_iges_comment(tmp_storage):
    from picard.adapters.iges_comment_adapter import IgesCommentAdapter
    assert _roundtrip(IgesCommentAdapter, tmp_storage)


def test_fbx_custom_prop(tmp_storage):
    from picard.adapters.fbx_custom_prop_adapter import FbxCustomPropAdapter
    assert _roundtrip(FbxCustomPropAdapter, tmp_storage)


def test_sevenz_comment(tmp_storage):
    from picard.adapters.sevenz_comment_adapter import SevenzCommentAdapter
    assert _roundtrip(SevenzCommentAdapter, tmp_storage)


def test_rar_comment(tmp_storage):
    from picard.adapters.rar_comment_adapter import RarCommentAdapter
    assert _roundtrip(RarCommentAdapter, tmp_storage)


def test_pe_versioninfo(tmp_storage):
    from picard.adapters.pe_versioninfo_adapter import PeVersioninfoAdapter
    assert _roundtrip(PeVersioninfoAdapter, tmp_storage)


def test_macho_lc_note(tmp_storage):
    from picard.adapters.macho_lc_note_adapter import MachoLcNoteAdapter
    assert _roundtrip(MachoLcNoteAdapter, tmp_storage)


def test_wasm_custom_section(tmp_storage):
    from picard.adapters.wasm_custom_section_adapter import WasmCustomSectionAdapter
    assert _roundtrip(WasmCustomSectionAdapter, tmp_storage)


def test_java_class_comment(tmp_storage):
    from picard.adapters.java_class_comment_adapter import JavaClassCommentAdapter
    assert _roundtrip(JavaClassCommentAdapter, tmp_storage)


def test_python_pyc(tmp_storage):
    from picard.adapters.python_pyc_adapter import PythonPycAdapter
    assert _roundtrip(PythonPycAdapter, tmp_storage)


def test_dotnet_assembly(tmp_storage):
    from picard.adapters.dotnet_assembly_adapter import DotnetAssemblyAdapter
    assert _roundtrip(DotnetAssemblyAdapter, tmp_storage)


def test_json5_comment(tmp_storage):
    from picard.adapters.json5_comment_adapter import Json5CommentAdapter
    assert _roundtrip(Json5CommentAdapter, tmp_storage)


def test_hocon_comment(tmp_storage):
    from picard.adapters.hocon_comment_adapter import HoconCommentAdapter
    assert _roundtrip(HoconCommentAdapter, tmp_storage)


def test_cue_comment(tmp_storage):
    from picard.adapters.cue_comment_adapter import CueCommentAdapter
    assert _roundtrip(CueCommentAdapter, tmp_storage)


def test_pkl_comment(tmp_storage):
    from picard.adapters.pkl_comment_adapter import PklCommentAdapter
    assert _roundtrip(PklCommentAdapter, tmp_storage)


def test_jsonnet_comment(tmp_storage):
    from picard.adapters.jsonnet_comment_adapter import JsonnetCommentAdapter
    assert _roundtrip(JsonnetCommentAdapter, tmp_storage)


def test_starlark_comment(tmp_storage):
    from picard.adapters.starlark_comment_adapter import StarlarkCommentAdapter
    assert _roundtrip(StarlarkCommentAdapter, tmp_storage)


def test_bicep_comment(tmp_storage):
    from picard.adapters.bicep_comment_adapter import BicepCommentAdapter
    assert _roundtrip(BicepCommentAdapter, tmp_storage)


def test_hcl_comment(tmp_storage):
    from picard.adapters.hcl_comment_adapter import HclCommentAdapter
    assert _roundtrip(HclCommentAdapter, tmp_storage)


def test_caddy_comment(tmp_storage):
    from picard.adapters.caddy_comment_adapter import CaddyCommentAdapter
    assert _roundtrip(CaddyCommentAdapter, tmp_storage)


def test_docker_compose_comment(tmp_storage):
    from picard.adapters.docker_compose_comment_adapter import DockerComposeCommentAdapter
    assert _roundtrip(DockerComposeCommentAdapter, tmp_storage)


def test_k8s_manifest_comment(tmp_storage):
    from picard.adapters.k8s_manifest_comment_adapter import K8sManifestCommentAdapter
    assert _roundtrip(K8sManifestCommentAdapter, tmp_storage)


def test_ansible_comment(tmp_storage):
    from picard.adapters.ansible_comment_adapter import AnsibleCommentAdapter
    assert _roundtrip(AnsibleCommentAdapter, tmp_storage)


def test_github_workflow_comment(tmp_storage):
    from picard.adapters.github_workflow_comment_adapter import GithubWorkflowCommentAdapter
    assert _roundtrip(GithubWorkflowCommentAdapter, tmp_storage)


def test_vrml_def(tmp_storage):
    from picard.adapters.vrml_def_adapter import VrmlDefAdapter
    assert _roundtrip(VrmlDefAdapter, tmp_storage)


def test_collada_extra(tmp_storage):
    from picard.adapters.collada_extra_adapter import ColladaExtraAdapter
    assert _roundtrip(ColladaExtraAdapter, tmp_storage)


def test_usd_metadata(tmp_storage):
    from picard.adapters.usd_metadata_adapter import UsdMetadataAdapter
    assert _roundtrip(UsdMetadataAdapter, tmp_storage)


def test_ifc_description(tmp_storage):
    from picard.adapters.ifc_description_adapter import IfcDescriptionAdapter
    assert _roundtrip(IfcDescriptionAdapter, tmp_storage)


def test_threemf_metadata(tmp_storage):
    from picard.adapters.threemf_metadata_adapter import ThreemfMetadataAdapter
    assert _roundtrip(ThreemfMetadataAdapter, tmp_storage)


def test_xar_metadata(tmp_storage):
    from picard.adapters.xar_metadata_adapter import XarMetadataAdapter
    assert _roundtrip(XarMetadataAdapter, tmp_storage)


def test_cpio_pad(tmp_storage):
    from picard.adapters.cpio_pad_adapter import CpioPadAdapter
    assert _roundtrip(CpioPadAdapter, tmp_storage)


def test_arj_comment(tmp_storage):
    from picard.adapters.arj_comment_adapter import ArjCommentAdapter
    assert _roundtrip(ArjCommentAdapter, tmp_storage)


def test_lua_bytecode(tmp_storage):
    from picard.adapters.lua_bytecode_adapter import LuaBytecodeAdapter
    assert _roundtrip(LuaBytecodeAdapter, tmp_storage)


def test_php_serialized(tmp_storage):
    from picard.adapters.php_serialized_adapter import PhpSerializedAdapter
    assert _roundtrip(PhpSerializedAdapter, tmp_storage)


def test_vimrc_comment(tmp_storage):
    from picard.adapters.vimrc_comment_adapter import VimrcCommentAdapter
    assert _roundtrip(VimrcCommentAdapter, tmp_storage)


def test_emacs_lisp_comment(tmp_storage):
    from picard.adapters.emacs_lisp_comment_adapter import EmacsLispCommentAdapter
    assert _roundtrip(EmacsLispCommentAdapter, tmp_storage)


def test_editorconfig_comment(tmp_storage):
    from picard.adapters.editorconfig_comment_adapter import EditorconfigCommentAdapter
    assert _roundtrip(EditorconfigCommentAdapter, tmp_storage)


def test_gradle_comment(tmp_storage):
    from picard.adapters.gradle_comment_adapter import GradleCommentAdapter
    assert _roundtrip(GradleCommentAdapter, tmp_storage)


def test_maven_comment(tmp_storage):
    from picard.adapters.maven_comment_adapter import MavenCommentAdapter
    assert _roundtrip(MavenCommentAdapter, tmp_storage)


def test_go_mod_comment(tmp_storage):
    from picard.adapters.go_mod_comment_adapter import GoModCommentAdapter
    assert _roundtrip(GoModCommentAdapter, tmp_storage)


def test_requirements_txt_comment(tmp_storage):
    from picard.adapters.requirements_txt_comment_adapter import RequirementsTxtCommentAdapter
    assert _roundtrip(RequirementsTxtCommentAdapter, tmp_storage)


def test_setup_cfg_comment(tmp_storage):
    from picard.adapters.setup_cfg_comment_adapter import SetupCfgCommentAdapter
    assert _roundtrip(SetupCfgCommentAdapter, tmp_storage)


def test_pyproject_comment(tmp_storage):
    from picard.adapters.pyproject_comment_adapter import PyprojectCommentAdapter
    assert _roundtrip(PyprojectCommentAdapter, tmp_storage)


def test_gemspec_comment(tmp_storage):
    from picard.adapters.gemspec_comment_adapter import GemspecCommentAdapter
    assert _roundtrip(GemspecCommentAdapter, tmp_storage)


def test_podspec_comment(tmp_storage):
    from picard.adapters.podspec_comment_adapter import PodspecCommentAdapter
    assert _roundtrip(PodspecCommentAdapter, tmp_storage)


def test_mix_exs_comment(tmp_storage):
    from picard.adapters.mix_exs_comment_adapter import MixExsCommentAdapter
    assert _roundtrip(MixExsCommentAdapter, tmp_storage)


def test_rebar_comment(tmp_storage):
    from picard.adapters.rebar_comment_adapter import RebarCommentAdapter
    assert _roundtrip(RebarCommentAdapter, tmp_storage)


def test_flake_nix_comment(tmp_storage):
    from picard.adapters.flake_nix_comment_adapter import FlakeNixCommentAdapter
    assert _roundtrip(FlakeNixCommentAdapter, tmp_storage)


def test_dune_comment(tmp_storage):
    from picard.adapters.dune_comment_adapter import DuneCommentAdapter
    assert _roundtrip(DuneCommentAdapter, tmp_storage)


def test_package_json_desc(tmp_storage):
    from picard.adapters.package_json_desc_adapter import PackageJsonDescAdapter
    assert _roundtrip(PackageJsonDescAdapter, tmp_storage)


def test_cargo_toml_desc(tmp_storage):
    from picard.adapters.cargo_toml_desc_adapter import CargoTomlDescAdapter
    assert _roundtrip(CargoTomlDescAdapter, tmp_storage)


def test_nuspec_desc(tmp_storage):
    from picard.adapters.nuspec_desc_adapter import NuspecDescAdapter
    assert _roundtrip(NuspecDescAdapter, tmp_storage)


def test_pubspec_desc(tmp_storage):
    from picard.adapters.pubspec_desc_adapter import PubspecDescAdapter
    assert _roundtrip(PubspecDescAdapter, tmp_storage)


def test_composer_desc(tmp_storage):
    from picard.adapters.composer_desc_adapter import ComposerDescAdapter
    assert _roundtrip(ComposerDescAdapter, tmp_storage)


def test_cabal_desc(tmp_storage):
    from picard.adapters.cabal_desc_adapter import CabalDescAdapter
    assert _roundtrip(CabalDescAdapter, tmp_storage)

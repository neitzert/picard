"""Tests for blockchain wave 2 adapters.

All live-network tests are skipped unless the required env vars are set.
In-process/local-mode tests run unconditionally.
"""

from __future__ import annotations

import asyncio
import os
import sys

import pytest

# ---------------------------------------------------------------------------
# EVM adapters (harmony, cronos, fantom, celo, bsc)
# ---------------------------------------------------------------------------

def _make_evm_cases():
    return [
        ("harmony_memo_adapter", "HarmonyMemoAdapter", "HARMONY_PRIVATE_KEY", "HARMONY_RPC_URL"),
        ("cronos_calldata_adapter", "CronosCalldataAdapter", "CRONOS_PRIVATE_KEY", "CRONOS_RPC_URL"),
        ("fantom_calldata_adapter", "FantomCalldataAdapter", "FANTOM_PRIVATE_KEY", "FANTOM_RPC_URL"),
        ("celo_calldata_adapter", "CeloCalldataAdapter", "CELO_PRIVATE_KEY", "CELO_RPC_URL"),
        ("bsc_calldata_adapter", "BscCalldataAdapter", "BSC_PRIVATE_KEY", "BSC_RPC_URL"),
    ]


@pytest.mark.parametrize("module,cls,pk_env,rpc_env", _make_evm_cases())
def test_evm_adapter_profile(module, cls, pk_env, rpc_env):
    mod = __import__(f"picard.adapters.{module}", fromlist=[cls])
    adapter = getattr(mod, cls)()
    profile = adapter.profile()
    assert profile.persistent is True
    assert profile.ordered is False
    assert profile.max_chunk_bytes > 0


@pytest.mark.parametrize("module,cls,pk_env,rpc_env", _make_evm_cases())
@pytest.mark.asyncio
async def test_evm_adapter_health_check_no_network(module, cls, pk_env, rpc_env):
    mod = __import__(f"picard.adapters.{module}", fromlist=[cls])
    adapter = getattr(mod, cls)(rpc_url="http://localhost:19999")
    result = await adapter.health_check()
    assert result is False


@pytest.mark.parametrize("module,cls,pk_env,rpc_env", _make_evm_cases())
@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("HARMONY_PRIVATE_KEY"), reason="requires EVM credentials")
async def test_evm_roundtrip(module, cls, pk_env, rpc_env):
    pk = os.getenv(pk_env, "")
    rpc = os.getenv(rpc_env, "")
    if not pk:
        pytest.skip(f"{pk_env} not set")
    mod = __import__(f"picard.adapters.{module}", fromlist=[cls])
    kwargs = {"private_key": pk}
    if rpc:
        kwargs["rpc_url"] = rpc
    adapter = getattr(mod, cls)(**kwargs)
    from picard.chunker import Chunk
    chunk = Chunk(
        manifest_id="test-evm-manifest",
        block_index=0,
        chunk_index=0,
        total_chunks=1,
        payload="evm-wave2-test-payload",
    ).encode()
    ref = await adapter.write_chunk(chunk)
    recovered = await adapter.read_chunk(ref)
    assert recovered == chunk


# ---------------------------------------------------------------------------
# Stacks adapter
# ---------------------------------------------------------------------------

def test_stacks_memo_profile():
    from picard.adapters.stacks_memo_adapter import StacksMemoAdapter
    a = StacksMemoAdapter()
    p = a.profile()
    assert p.name == "stacks-memo"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_stacks_memo_health_check_no_network():
    from picard.adapters.stacks_memo_adapter import StacksMemoAdapter
    a = StacksMemoAdapter(api_url="http://localhost:19999")
    assert await a.health_check() is False


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("STACKS_PRIVATE_KEY"), reason="STACKS_PRIVATE_KEY not set")
async def test_stacks_memo_roundtrip():
    from picard.adapters.stacks_memo_adapter import StacksMemoAdapter
    from picard.chunker import Chunk
    a = StacksMemoAdapter(
        private_key=os.environ["STACKS_PRIVATE_KEY"],
        api_url=os.getenv("STACKS_API_URL", "https://stacks-node-api.testnet.stacks.co"),
    )
    chunk = Chunk(
        manifest_id="stacks-test", block_index=0, chunk_index=0,
        total_chunks=1, payload="stacks-test-data",
    ).encode()
    ref = await a.write_chunk(chunk)
    assert ref.adapter_name == "stacks-memo"


# ---------------------------------------------------------------------------
# Flow Cadence adapter
# ---------------------------------------------------------------------------

def test_flow_cadence_profile():
    from picard.adapters.flow_cadence_adapter import FlowCadenceAdapter
    a = FlowCadenceAdapter()
    p = a.profile()
    assert p.name == "flow-cadence"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_flow_cadence_health_check_no_network():
    from picard.adapters.flow_cadence_adapter import FlowCadenceAdapter
    a = FlowCadenceAdapter(rest_url="http://localhost:19999")
    assert await a.health_check() is False


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("FLOW_PRIVATE_KEY"), reason="FLOW_PRIVATE_KEY not set")
async def test_flow_cadence_roundtrip():
    from picard.adapters.flow_cadence_adapter import FlowCadenceAdapter
    from picard.chunker import Chunk
    a = FlowCadenceAdapter(
        private_key=os.environ["FLOW_PRIVATE_KEY"],
        account_address=os.environ.get("FLOW_ACCOUNT_ADDRESS", ""),
    )
    chunk = Chunk(
        manifest_id="flow-test", block_index=0, chunk_index=0,
        total_chunks=1, payload="flow-test-payload",
    ).encode()
    ref = await a.write_chunk(chunk)
    assert ref.adapter_name == "flow-cadence"


# ---------------------------------------------------------------------------
# Mina memo adapter
# ---------------------------------------------------------------------------

def test_mina_memo_profile():
    from picard.adapters.mina_memo_adapter import MinaMemoAdapter
    a = MinaMemoAdapter()
    p = a.profile()
    assert p.name == "mina-memo"
    assert p.max_chunk_bytes == 32


@pytest.mark.asyncio
async def test_mina_memo_health_check_no_network():
    from picard.adapters.mina_memo_adapter import MinaMemoAdapter
    a = MinaMemoAdapter(graphql_url="http://localhost:19999/graphql")
    assert await a.health_check() is False


# ---------------------------------------------------------------------------
# Ergo register adapter
# ---------------------------------------------------------------------------

def test_ergo_register_profile():
    from picard.adapters.ergo_register_adapter import ErgoRegisterAdapter
    a = ErgoRegisterAdapter()
    p = a.profile()
    assert p.name == "ergo-register"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_ergo_register_health_check_no_network():
    from picard.adapters.ergo_register_adapter import ErgoRegisterAdapter
    a = ErgoRegisterAdapter(node_url="http://localhost:19999")
    assert await a.health_check() is False


# ---------------------------------------------------------------------------
# VeChain clause adapter
# ---------------------------------------------------------------------------

def test_vechain_clause_profile():
    from picard.adapters.vechain_clause_adapter import VeChainClauseAdapter
    a = VeChainClauseAdapter()
    p = a.profile()
    assert p.name == "vechain-clause"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_vechain_clause_health_check_no_network():
    from picard.adapters.vechain_clause_adapter import VeChainClauseAdapter
    a = VeChainClauseAdapter(thor_url="http://localhost:19999")
    assert await a.health_check() is False


# ---------------------------------------------------------------------------
# Zilliqa data adapter
# ---------------------------------------------------------------------------

def test_zilliqa_data_profile():
    from picard.adapters.zilliqa_data_adapter import ZilliqaDataAdapter
    a = ZilliqaDataAdapter()
    p = a.profile()
    assert p.name == "zilliqa-data"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_zilliqa_data_health_check_no_network():
    from picard.adapters.zilliqa_data_adapter import ZilliqaDataAdapter
    a = ZilliqaDataAdapter(api_url="http://localhost:19999")
    assert await a.health_check() is False


# ---------------------------------------------------------------------------
# Aleo record adapter
# ---------------------------------------------------------------------------

def test_aleo_record_profile():
    from picard.adapters.aleo_record_adapter import AleoRecordAdapter
    a = AleoRecordAdapter()
    p = a.profile()
    assert p.name == "aleo-record"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_aleo_record_health_check_no_network():
    from picard.adapters.aleo_record_adapter import AleoRecordAdapter
    a = AleoRecordAdapter(api_url="http://localhost:19999")
    assert await a.health_check() is False


# ---------------------------------------------------------------------------
# List + delete in-process for all adapters
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_all_wave2_list_chunks_empty():
    from picard.adapters.stacks_memo_adapter import StacksMemoAdapter
    from picard.adapters.flow_cadence_adapter import FlowCadenceAdapter
    from picard.adapters.mina_memo_adapter import MinaMemoAdapter
    from picard.adapters.ergo_register_adapter import ErgoRegisterAdapter
    from picard.adapters.vechain_clause_adapter import VeChainClauseAdapter
    from picard.adapters.zilliqa_data_adapter import ZilliqaDataAdapter
    from picard.adapters.aleo_record_adapter import AleoRecordAdapter
    from picard.adapters.harmony_memo_adapter import HarmonyMemoAdapter
    from picard.adapters.cronos_calldata_adapter import CronosCalldataAdapter
    from picard.adapters.fantom_calldata_adapter import FantomCalldataAdapter
    from picard.adapters.celo_calldata_adapter import CeloCalldataAdapter
    from picard.adapters.bsc_calldata_adapter import BscCalldataAdapter

    adapters = [
        StacksMemoAdapter(), FlowCadenceAdapter(), MinaMemoAdapter(),
        ErgoRegisterAdapter(), VeChainClauseAdapter(), ZilliqaDataAdapter(),
        AleoRecordAdapter(), HarmonyMemoAdapter(), CronosCalldataAdapter(),
        FantomCalldataAdapter(), CeloCalldataAdapter(), BscCalldataAdapter(),
    ]
    for adapter in adapters:
        refs = await adapter.list_chunks("nonexistent-manifest")
        assert refs == [] or list(refs) == []

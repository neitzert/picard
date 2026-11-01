from __future__ import annotations
import sys
import pytest
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SAMBA_HOST"),
    reason="SAMBA_HOST not set",
)


CHUNK = "PCHK:2:test-manifest:0:0:1:aGVsbG8td29ybGQ"

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_smbios_oem_string_adapter():
    from picard.adapters.smbios_oem_string_adapter import SmbiosOemStringAdapter
    import asyncio
    a = SmbiosOemStringAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_dmi_chassis_asset_tag_adapter():
    from picard.adapters.dmi_chassis_asset_tag_adapter import DmiChassisAssetTagAdapter
    import asyncio
    a = DmiChassisAssetTagAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_ipmi_sel_adapter():
    from picard.adapters.ipmi_sel_adapter import IpmiSelAdapter
    import asyncio
    a = IpmiSelAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_ipmi_fru_board_info_adapter():
    from picard.adapters.ipmi_fru_board_info_adapter import IpmiFruBoardInfoAdapter
    import asyncio
    a = IpmiFruBoardInfoAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_ipmi_chassis_info_adapter():
    from picard.adapters.ipmi_chassis_info_adapter import IpmiChassisInfoAdapter
    import asyncio
    a = IpmiChassisInfoAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_nvme_vs_field_adapter():
    from picard.adapters.nvme_vs_field_adapter import NvmeVsFieldAdapter
    import asyncio
    a = NvmeVsFieldAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_scsi_inquiry_vendor_adapter():
    from picard.adapters.scsi_inquiry_vendor_adapter import ScsiInquiryVendorAdapter
    import asyncio
    a = ScsiInquiryVendorAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_smart_attribute_adapter():
    from picard.adapters.smart_attribute_adapter import SmartAttributeAdapter
    import asyncio
    a = SmartAttributeAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_usb_serial_number_adapter():
    from picard.adapters.usb_serial_number_adapter import UsbSerialNumberAdapter
    import asyncio
    a = UsbSerialNumberAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_pcie_config_space_adapter():
    from picard.adapters.pcie_config_space_adapter import PcieConfigSpaceAdapter
    import asyncio
    a = PcieConfigSpaceAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_network_card_eeprom_adapter():
    from picard.adapters.network_card_eeprom_adapter import NetworkCardEepromAdapter
    import asyncio
    a = NetworkCardEepromAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_tpm_nv_index_adapter():
    from picard.adapters.tpm_nv_index_adapter import TpmNvIndexAdapter
    import asyncio
    a = TpmNvIndexAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_raid_controller_log_adapter():
    from picard.adapters.raid_controller_log_adapter import RaidControllerLogAdapter
    import asyncio
    a = RaidControllerLogAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_hba_bios_rom_adapter():
    from picard.adapters.hba_bios_rom_adapter import HbaBiosRomAdapter
    import asyncio
    a = HbaBiosRomAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_bios_cmos_adapter():
    from picard.adapters.bios_cmos_adapter import BiosCmosAdapter
    import asyncio
    a = BiosCmosAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

@pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
def test_optical_disc_rw_adapter():
    from picard.adapters.optical_disc_rw_adapter import OpticalDiscRwAdapter
    import asyncio
    a = OpticalDiscRwAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_gpu_vbios_string_adapter():
    from picard.adapters.gpu_vbios_string_adapter import GpuVbiosStringAdapter
    import asyncio
    a = GpuVbiosStringAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_cpu_brand_string_adapter():
    from picard.adapters.cpu_brand_string_adapter import CpuBrandStringAdapter
    import asyncio
    a = CpuBrandStringAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_bmc_idrac_job_adapter():
    from picard.adapters.bmc_idrac_job_adapter import BmcIdracJobAdapter
    import asyncio
    a = BmcIdracJobAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

def test_bmc_ilo_setting_adapter():
    from picard.adapters.bmc_ilo_setting_adapter import BmcIloSettingAdapter
    import asyncio
    a = BmcIloSettingAdapter()
    ref = asyncio.run(a.write_chunk(CHUNK))
    got = asyncio.run(a.read_chunk(ref))
    assert got == CHUNK
    asyncio.run(a.delete_chunk(ref))

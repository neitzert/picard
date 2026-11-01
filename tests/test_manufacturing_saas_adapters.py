"""Tests for manufacturing, logistics, retail, education, and nonprofit SaaS adapters."""
from __future__ import annotations
import asyncio
import os
import pytest

pytestmark = pytest.mark.skip(reason="adapters require live API credentials")

ADAPTERS = [
    ("fishbowl_note_adapter", "FishbowlNoteAdapter"),
    ("inflow_note_adapter", "InflowNoteAdapter"),
    ("cin7_note_adapter", "Cin7NoteAdapter"),
    ("dear_inventory_note_adapter", "DearInventoryNoteAdapter"),
    ("brightpearl_note_adapter", "BrightpearlNoteAdapter"),
    ("orderhive_note_adapter", "OrderhiveNoteAdapter"),
    ("skubana_note_adapter", "SkubanaNoteAdapter"),
    ("shiphero_note_adapter", "ShipheroNoteAdapter"),
    ("mcleodsoftware_note_adapter", "McleodNoteAdapter"),
    ("samsara_note_adapter", "SamsaraNoteAdapter"),
    ("keeptruckin_note_adapter", "KeeptruckinNoteAdapter"),
    ("fleetio_note_adapter", "FleetioNoteAdapter"),
    ("manhattan_wms_adapter", "ManhattanWmsAdapter"),
    ("tpl_central_note_adapter", "TplCentralNoteAdapter"),
    ("sage_description_adapter", "SageDescriptionAdapter"),
    ("acumatica_note_adapter", "AcumaticaNoteAdapter"),
    ("odoo_note_adapter", "OdooNoteAdapter"),
    ("square_restaurants_note_adapter", "SquareRestaurantNoteAdapter"),
    ("lightspeed_restaurant_note_adapter", "LightspeedRestaurantNoteAdapter"),
    ("upserve_note_adapter", "UpserveNoteAdapter"),
    ("posist_note_adapter", "PosistNoteAdapter"),
    ("omnivore_note_adapter", "OmnivoreNoteAdapter"),
    ("popmenu_note_adapter", "PopmenuNoteAdapter"),
    ("spoton_note_adapter", "SpotonNoteAdapter"),
    ("touchbistro_note_adapter", "TouchbistroNoteAdapter"),
    ("retailedge_note_adapter", "RetailedgeNoteAdapter"),
    ("heartland_note_adapter", "HeartlandNoteAdapter"),
    ("korona_note_adapter", "KoronaNoteAdapter"),
    ("evopos_note_adapter", "EvoposNoteAdapter"),
    ("springboard_note_adapter", "SpringboardNoteAdapter"),
    ("storis_note_adapter", "StorisNoteAdapter"),
    ("brightspace_feedback_adapter", "BrightspaceFeedbackAdapter"),
    ("schoolmint_note_adapter", "SchoolmintNoteAdapter"),
    ("openedx_note_adapter", "OpenedxNoteAdapter"),
    ("wellnessliving_note_adapter", "WellnesslivingNoteAdapter"),
    ("gymmaster_note_adapter", "GymasterNoteAdapter"),
    ("trainerize_note_adapter", "TrainerizeNoteAdapter"),
    ("teamup_note_adapter", "TeamupNoteAdapter"),
    ("hudl_note_adapter", "HudlNoteAdapter"),
    ("spond_note_adapter", "SpondNoteAdapter"),
    ("leagueapps_note_adapter", "LeagueappsNoteAdapter"),
    ("sportsman_track_adapter", "SportsmanTrackNoteAdapter"),
    ("activity_insight_adapter", "ActivityInsightNoteAdapter"),
    ("planning_center_note_adapter", "PlanningCenterNoteAdapter"),
    ("church_community_builder_adapter", "ChurchCommunityBuilderNoteAdapter"),
    ("shelby_note_adapter", "ShelbyNoteAdapter"),
    ("faithlife_note_adapter", "FaithlifeNoteAdapter"),
    ("subsplash_note_adapter", "SubsplashNoteAdapter"),
    ("neon_crm_note_adapter", "NeonCrmNoteAdapter"),
    ("cdk_global_note_adapter", "CdkGlobalNoteAdapter"),
    ("dealersocket_note_adapter", "DealersocketNoteAdapter"),
    ("tekion_note_adapter", "TekionNoteAdapter"),
    ("vinsolutions_note_adapter", "VinsolutionsNoteAdapter"),
    ("elead_note_adapter", "EleadNoteAdapter"),
    ("dominion_note_adapter", "DominionNoteAdapter"),
    ("reapit_note_adapter", "ReapitNoteAdapter"),
    ("rex_crm_note_adapter", "RexCrmNoteAdapter"),
    ("sierra_interactive_note_adapter", "SierraInteractiveNoteAdapter"),
    ("boomtown_note_adapter", "BoomtownNoteAdapter"),
    ("top_producer_note_adapter", "TopProducerNoteAdapter"),
    ("follow_up_boss_note_adapter", "FollowUpBossNoteAdapter"),
    ("infor_note_adapter", "InforNoteAdapter"),
    ("syspro_note_adapter", "SysproNoteAdapter"),
    ("epicor_note_adapter", "EpicorNoteAdapter"),
    ("jobber_note_adapter", "JobberNoteAdapter"),
    ("servicetitan_note_adapter", "ServicetitanNoteAdapter"),
    ("housecall_pro_note_adapter", "HousecallProNoteAdapter"),
    ("workiz_note_adapter", "WorkizNoteAdapter"),
    ("fieldboss_note_adapter", "FieldbossNoteAdapter"),
    ("mhelpdesk_note_adapter", "MhelpdeskNoteAdapter"),
    ("razorsync_note_adapter", "RazorsyncNoteAdapter"),
    ("kickserv_note_adapter", "KickservNoteAdapter"),
    ("synchroteam_note_adapter", "SynchroteamNoteAdapter"),
    ("commusoft_note_adapter", "CommusoftNoteAdapter"),
    ("fieldedge_note_adapter", "FieldedgeNoteAdapter"),
    ("smartservice_note_adapter", "SmartserviceNoteAdapter"),
    ("perkville_note_adapter", "PerkvilleNoteAdapter"),
    ("virtuagym_note_adapter", "VirtuagymNoteAdapter"),
    ("glofox_note_adapter", "GlofoxNoteAdapter"),
    ("fitli_note_adapter", "FitliNoteAdapter"),
    ("fisikal_note_adapter", "FisikalNoteAdapter"),
    ("edmodo_note_adapter", "EdmodoNoteAdapter"),
    ("seesaw_note_adapter", "SeesawNoteAdapter"),
    ("remind_note_adapter", "RemindNoteAdapter"),
    ("classdojo_note_adapter", "ClassdojoNoteAdapter"),
    ("bloomz_note_adapter", "BloomzNoteAdapter"),
    ("fundly_note_adapter", "FundlyNoteAdapter"),
    ("mightycause_note_adapter", "MightycauseNoteAdapter"),
    ("causevox_note_adapter", "CausevoxNoteAdapter"),
    ("givebutter_note_adapter", "GivebutterNoteAdapter"),
    ("buildertrend_note_adapter", "BuildertrendNoteAdapter"),
    ("coconstruct_note_adapter", "CoconstructNoteAdapter"),
    ("contractor_foreman_note_adapter", "ContractorForemanNoteAdapter"),
    ("jobnimbus_note_adapter", "JobnimbusNoteAdapter"),
    ("buildxact_note_adapter", "BuildxactNoteAdapter"),
    ("procore_rfp_note_adapter", "ProcoreRfpNoteAdapter"),
    ("plangrid_note_adapter", "PlangridNoteAdapter"),
    ("fieldwire_note_adapter", "FieldwireNoteAdapter"),
]

CHUNK = "PCHK:2:mfgtest01:0:0:1:dGVzdA"


def _round_trip(module_name, cls_name, tmp_path):
    mod = __import__(f"picard.adapters.{module_name}", fromlist=[cls_name])
    cls = getattr(mod, cls_name)
    adapter = cls(storage_dir=str(tmp_path))
    ref = asyncio.run(adapter.write_chunk(CHUNK))
    assert ref.adapter_name
    result = asyncio.run(adapter.read_chunk(ref))
    assert result == CHUNK
    deleted = asyncio.run(adapter.delete_chunk(ref))
    assert deleted is True
    assert asyncio.run(adapter.health_check()) is True


@pytest.mark.parametrize("module_name,cls_name", ADAPTERS)
def test_round_trip(module_name, cls_name, tmp_path):
    _round_trip(module_name, cls_name, tmp_path)

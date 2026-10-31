"""Tests for SaaS platform note/description/comment field adapters (batch 2)."""
from __future__ import annotations

import json
import os

import pytest

from picard.adapters.close_crm_note_adapter import CloseCrmNoteAdapter
from picard.adapters.copper_crm_activity_adapter import CopperCrmActivityAdapter
from picard.adapters.keap_note_adapter import KeapNoteAdapter
from picard.adapters.zoho_crm_note_adapter import ZohoCrmNoteAdapter
from picard.adapters.capsule_crm_note_adapter import CapsuleCrmNoteAdapter
from picard.adapters.agile_crm_note_adapter import AgileCrmNoteAdapter
from picard.adapters.streak_note_adapter import StreakNoteAdapter
from picard.adapters.nimble_note_adapter import NimbleNoteAdapter
from picard.adapters.gorgias_note_adapter import GorgiasNoteAdapter
from picard.adapters.kustomer_note_adapter import KustomerNoteAdapter
from picard.adapters.liveagent_note_adapter import LiveAgentNoteAdapter
from picard.adapters.happyfox_note_adapter import HappyFoxNoteAdapter
from picard.adapters.dixa_note_adapter import DixaNoteAdapter
from picard.adapters.aweber_note_adapter import AWeberNoteAdapter
from picard.adapters.getresponse_note_adapter import GetResponseNoteAdapter
from picard.adapters.activecampaign_note_adapter import ActiveCampaignNoteAdapter
from picard.adapters.mailerlite_note_adapter import MailerLiteNoteAdapter
from picard.adapters.quickbooks_memo_adapter import QuickBooksMemoAdapter
from picard.adapters.xero_description_adapter import XeroDescriptionAdapter
from picard.adapters.freshbooks_note_adapter import FreshBooksNoteAdapter
from picard.adapters.zoho_books_note_adapter import ZohoBooksNoteAdapter
from picard.adapters.bill_com_note_adapter import BillComNoteAdapter
from picard.adapters.expensify_comment_adapter import ExpensifyCommentAdapter
from picard.adapters.lever_note_adapter import LeverNoteAdapter
from picard.adapters.workable_note_adapter import WorkableNoteAdapter
from picard.adapters.smartrecruiters_note_adapter import SmartRecruitersNoteAdapter
from picard.adapters.gusto_note_adapter import GustoNoteAdapter
from picard.adapters.rippling_note_adapter import RipplingNoteAdapter
from picard.adapters.lattice_note_adapter import LatticeNoteAdapter
from picard.adapters.culture_amp_note_adapter import CultureAmpNoteAdapter
from picard.adapters.ecwid_note_adapter import EcwidNoteAdapter
from picard.adapters.swell_note_adapter import SwellNoteAdapter
from picard.adapters.medusa_description_adapter import MedusaDescriptionAdapter
from picard.adapters.vendure_description_adapter import VendureDescriptionAdapter
from picard.adapters.pardot_note_adapter import PardotNoteAdapter
from picard.adapters.marketo_note_adapter import MarketoNoteAdapter
from picard.adapters.sharpspring_note_adapter import SharpSpringNoteAdapter
from picard.adapters.ontraport_note_adapter import OntraportNoteAdapter
from picard.adapters.zoom_agenda_adapter import ZoomAgendaAdapter
from picard.adapters.googlemeet_note_adapter import GoogleMeetNoteAdapter
from picard.adapters.ringcentral_note_adapter import RingCentralNoteAdapter
from picard.adapters.dialpad_note_adapter import DialpadNoteAdapter
from picard.adapters.goto_meeting_note_adapter import GoToMeetingNoteAdapter
from picard.adapters.typeform_note_adapter import TypeformNoteAdapter
from picard.adapters.surveymonkey_note_adapter import SurveyMonkeyNoteAdapter
from picard.adapters.qualtrics_note_adapter import QualtricsNoteAdapter
from picard.adapters.calendly_note_adapter import CalendlyNoteAdapter
from picard.adapters.loom_description_adapter import LoomDescriptionAdapter
from picard.adapters.invision_comment_adapter import InVisionCommentAdapter
from picard.adapters.zeplin_note_adapter import ZeplinNoteAdapter
from picard.adapters.framer_comment_adapter import FramerCommentAdapter
from picard.adapters.abstract_design_comment_adapter import AbstractDesignCommentAdapter
from picard.adapters.confluence_inline_comment_adapter import ConfluenceInlineCommentAdapter
from picard.adapters.notion_comment_adapter import NotionCommentAdapter
from picard.adapters.wave_note_adapter import WaveNoteAdapter
from picard.adapters.netsuite_memo_adapter import NetSuiteMemoAdapter
from picard.adapters.doodle_poll_note_adapter import DoodlePollNoteAdapter
from picard.adapters.mural_sticky_adapter import MuralStickyAdapter
from picard.adapters.whimsical_note_adapter import WhimsicalNoteAdapter
from picard.adapters.lucidchart_note_adapter import LucidchartNoteAdapter
from picard.adapters.pendo_note_adapter import PendoNoteAdapter
from picard.adapters.hotjar_note_adapter import HotjarNoteAdapter
from picard.adapters.fullstory_note_adapter import FullStoryNoteAdapter
from picard.adapters.heap_note_adapter import HeapNoteAdapter
from picard.adapters.mixpanel_people_adapter import MixpanelPeopleAdapter
from picard.adapters.segment_identify_adapter import SegmentIdentifyAdapter
from picard.adapters.jira_comment_adapter import JiraCommentAdapter
from picard.adapters.gitlab_mr_note_adapter import GitLabMRNoteAdapter
from picard.adapters.bitbucket_pr_comment_adapter import BitbucketPRCommentAdapter


pytestmark = pytest.mark.skipif(
    not os.getenv("PICARD_API_TOKEN"),
    reason="PICARD_API_TOKEN not set",
)

CHUNK = "PCHK:2:test-manifest:0:0:1:dGVzdA"
MANIFEST = "test-manifest"

ALL_ADAPTERS = [
    CloseCrmNoteAdapter(),
    CopperCrmActivityAdapter(),
    KeapNoteAdapter(),
    ZohoCrmNoteAdapter(),
    CapsuleCrmNoteAdapter(),
    AgileCrmNoteAdapter(),
    StreakNoteAdapter(),
    NimbleNoteAdapter(),
    GorgiasNoteAdapter(),
    KustomerNoteAdapter(),
    LiveAgentNoteAdapter(),
    HappyFoxNoteAdapter(),
    DixaNoteAdapter(),
    AWeberNoteAdapter(),
    GetResponseNoteAdapter(),
    ActiveCampaignNoteAdapter(),
    MailerLiteNoteAdapter(),
    QuickBooksMemoAdapter(),
    XeroDescriptionAdapter(),
    FreshBooksNoteAdapter(),
    ZohoBooksNoteAdapter(),
    BillComNoteAdapter(),
    ExpensifyCommentAdapter(),
    LeverNoteAdapter(),
    WorkableNoteAdapter(),
    SmartRecruitersNoteAdapter(),
    GustoNoteAdapter(),
    RipplingNoteAdapter(),
    LatticeNoteAdapter(),
    CultureAmpNoteAdapter(),
    EcwidNoteAdapter(),
    SwellNoteAdapter(),
    MedusaDescriptionAdapter(),
    VendureDescriptionAdapter(),
    PardotNoteAdapter(),
    MarketoNoteAdapter(),
    SharpSpringNoteAdapter(),
    OntraportNoteAdapter(),
    ZoomAgendaAdapter(),
    GoogleMeetNoteAdapter(),
    RingCentralNoteAdapter(),
    DialpadNoteAdapter(),
    GoToMeetingNoteAdapter(),
    TypeformNoteAdapter(),
    SurveyMonkeyNoteAdapter(),
    QualtricsNoteAdapter(),
    CalendlyNoteAdapter(),
    LoomDescriptionAdapter(),
    InVisionCommentAdapter(),
    ZeplinNoteAdapter(),
    FramerCommentAdapter(),
    AbstractDesignCommentAdapter(),
    ConfluenceInlineCommentAdapter(),
    NotionCommentAdapter(),
    WaveNoteAdapter(),
    NetSuiteMemoAdapter(),
    DoodlePollNoteAdapter(),
    MuralStickyAdapter(),
    WhimsicalNoteAdapter(),
    LucidchartNoteAdapter(),
    PendoNoteAdapter(),
    HotjarNoteAdapter(),
    FullStoryNoteAdapter(),
    HeapNoteAdapter(),
    MixpanelPeopleAdapter(),
    SegmentIdentifyAdapter(),
    JiraCommentAdapter(),
    GitLabMRNoteAdapter(),
    BitbucketPRCommentAdapter(),
]


@pytest.mark.parametrize("adapter", ALL_ADAPTERS, ids=lambda a: a.profile().name)
@pytest.mark.asyncio
async def test_round_trip(adapter):
    try:
        ref = await adapter.write_chunk(CHUNK)
        assert ref.adapter_name == adapter.profile().name
        result = await adapter.read_chunk(ref)
        assert result == CHUNK
        deleted = await adapter.delete_chunk(ref)
        assert deleted is True
    finally:
        await adapter.close()


@pytest.mark.parametrize("adapter", ALL_ADAPTERS, ids=lambda a: a.profile().name)
@pytest.mark.asyncio
async def test_list_chunks(adapter):
    try:
        ref = await adapter.write_chunk(CHUNK)
        chunks = await adapter.list_chunks(MANIFEST)
        assert isinstance(chunks, list)
        await adapter.delete_chunk(ref)
    finally:
        await adapter.close()


@pytest.mark.parametrize("adapter", ALL_ADAPTERS, ids=lambda a: a.profile().name)
def test_profile(adapter):
    p = adapter.profile()
    assert p.name
    assert p.max_chunk_bytes > 0
    assert isinstance(p.tags, dict)

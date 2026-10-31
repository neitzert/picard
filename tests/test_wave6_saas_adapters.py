"""Spot-check tests for wave 6 SaaS API substrate adapters."""
import asyncio
import pytest



import os
pytestmark = pytest.mark.skipif(
    not os.getenv("SALESFORCE_CONTACT_DESC_TOKEN"),
    reason="SALESFORCE_CONTACT_DESC_TOKEN not set",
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


def test_salesforce_contact_desc(tmp_storage):
    from picard.adapters.salesforce_contact_desc_adapter import SalesforceContactDescAdapter
    assert _roundtrip(SalesforceContactDescAdapter, tmp_storage)


def test_hubspot_deal_note(tmp_storage):
    from picard.adapters.hubspot_deal_note_adapter import HubspotDealNoteAdapter
    assert _roundtrip(HubspotDealNoteAdapter, tmp_storage)


def test_pipedrive_deal_note(tmp_storage):
    from picard.adapters.pipedrive_deal_note_adapter import PipedriveDealNoteAdapter
    assert _roundtrip(PipedriveDealNoteAdapter, tmp_storage)


def test_jira_issue_note(tmp_storage):
    from picard.adapters.jira_issue_note_adapter import JiraIssueNoteAdapter
    assert _roundtrip(JiraIssueNoteAdapter, tmp_storage)


def test_asana_task_note(tmp_storage):
    from picard.adapters.asana_task_note_adapter import AsanaTaskNoteAdapter
    assert _roundtrip(AsanaTaskNoteAdapter, tmp_storage)


def test_trello_comment_note(tmp_storage):
    from picard.adapters.trello_comment_note_adapter import TrelloCommentNoteAdapter
    assert _roundtrip(TrelloCommentNoteAdapter, tmp_storage)


def test_clickup_task_note(tmp_storage):
    from picard.adapters.clickup_task_note_adapter import ClickupTaskNoteAdapter
    assert _roundtrip(ClickupTaskNoteAdapter, tmp_storage)


def test_notion_page_note(tmp_storage):
    from picard.adapters.notion_page_note_adapter import NotionPageNoteAdapter
    assert _roundtrip(NotionPageNoteAdapter, tmp_storage)


def test_zendesk_ticket_note(tmp_storage):
    from picard.adapters.zendesk_ticket_note_adapter import ZendeskTicketNoteAdapter
    assert _roundtrip(ZendeskTicketNoteAdapter, tmp_storage)


def test_intercom_conversation_note(tmp_storage):
    from picard.adapters.intercom_conversation_note_adapter import IntercomConversationNoteAdapter
    assert _roundtrip(IntercomConversationNoteAdapter, tmp_storage)


def test_github_actions_annotation(tmp_storage):
    from picard.adapters.github_actions_annotation_adapter import GithubActionsAnnotationAdapter
    assert _roundtrip(GithubActionsAnnotationAdapter, tmp_storage)


def test_gitlab_ci_note(tmp_storage):
    from picard.adapters.gitlab_ci_note_adapter import GitlabCiNoteAdapter
    assert _roundtrip(GitlabCiNoteAdapter, tmp_storage)


def test_jenkins_note(tmp_storage):
    from picard.adapters.jenkins_note_adapter import JenkinsNoteAdapter
    assert _roundtrip(JenkinsNoteAdapter, tmp_storage)


def test_aws_ec2_tag_note(tmp_storage):
    from picard.adapters.aws_ec2_tag_note_adapter import AwsEc2TagNoteAdapter
    assert _roundtrip(AwsEc2TagNoteAdapter, tmp_storage)


def test_cloudflare_kv_note(tmp_storage):
    from picard.adapters.cloudflare_kv_note_adapter import CloudflareKvNoteAdapter
    assert _roundtrip(CloudflareKvNoteAdapter, tmp_storage)


def test_sendgrid_template_note(tmp_storage):
    from picard.adapters.sendgrid_template_note_adapter import SendgridTemplateNoteAdapter
    assert _roundtrip(SendgridTemplateNoteAdapter, tmp_storage)


def test_mailchimp_campaign_note(tmp_storage):
    from picard.adapters.mailchimp_campaign_note_adapter import MailchimpCampaignNoteAdapter
    assert _roundtrip(MailchimpCampaignNoteAdapter, tmp_storage)


def test_google_analytics_annotation(tmp_storage):
    from picard.adapters.google_analytics_annotation_adapter import GoogleAnalyticsAnnotationAdapter
    assert _roundtrip(GoogleAnalyticsAnnotationAdapter, tmp_storage)


def test_datadog_annotation(tmp_storage):
    from picard.adapters.datadog_annotation_adapter import DatadogAnnotationAdapter
    assert _roundtrip(DatadogAnnotationAdapter, tmp_storage)


def test_prometheus_alert_note(tmp_storage):
    from picard.adapters.prometheus_alert_note_adapter import PrometheusAlertNoteAdapter
    assert _roundtrip(PrometheusAlertNoteAdapter, tmp_storage)


def test_rollbar_note(tmp_storage):
    from picard.adapters.rollbar_note_adapter import RollbarNoteAdapter
    assert _roundtrip(RollbarNoteAdapter, tmp_storage)


def test_snyk_note(tmp_storage):
    from picard.adapters.snyk_note_adapter import SnykNoteAdapter
    assert _roundtrip(SnykNoteAdapter, tmp_storage)


def test_stripe_payment_note(tmp_storage):
    from picard.adapters.stripe_payment_note_adapter import StripePaymentNoteAdapter
    assert _roundtrip(StripePaymentNoteAdapter, tmp_storage)


def test_workday_note(tmp_storage):
    from picard.adapters.workday_note_adapter import WorkdayNoteAdapter
    assert _roundtrip(WorkdayNoteAdapter, tmp_storage)


def test_recruitee_note(tmp_storage):
    from picard.adapters.recruitee_note_adapter import RecruiteeNoteAdapter
    assert _roundtrip(RecruiteeNoteAdapter, tmp_storage)


def test_docusign_note(tmp_storage):
    from picard.adapters.docusign_note_adapter import DocusignNoteAdapter
    assert _roundtrip(DocusignNoteAdapter, tmp_storage)


def test_canvas_lms_note(tmp_storage):
    from picard.adapters.canvas_lms_note_adapter import CanvasLmsNoteAdapter
    assert _roundtrip(CanvasLmsNoteAdapter, tmp_storage)


def test_epic_note(tmp_storage):
    from picard.adapters.epic_note_adapter import EpicNoteAdapter
    assert _roundtrip(EpicNoteAdapter, tmp_storage)


def test_supabase_comment(tmp_storage):
    from picard.adapters.supabase_comment_adapter import SupabaseCommentAdapter
    assert _roundtrip(SupabaseCommentAdapter, tmp_storage)


def test_notion_database_note(tmp_storage):
    from picard.adapters.notion_database_note_adapter import NotionDatabaseNoteAdapter
    assert _roundtrip(NotionDatabaseNoteAdapter, tmp_storage)

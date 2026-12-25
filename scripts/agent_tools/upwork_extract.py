# 2026-10-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Upwork.AttachmentDownloader import AttachmentDownloader
from Df.Harness.Upwork.JobExtractor import JobExtractor
from Df.Harness.Upwork.PageDecoder import PageDecoder
from Df.Harness.Upwork.RpcClient import RpcClient as RPC
from Df.Harness.Upwork.SafeRedirect import SafeRedirect
from Df.Harness.Upwork.TabSelector import TabSelector
from pathlib import Path
from .text_browser import UPWORK_PAGE_STATE_EXPR
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
MAX_ATTACHMENT = AttachmentDownloader.MAX_ATTACHMENT
_PAGE_STATE_EXPR = UPWORK_PAGE_STATE_EXPR
# @used-by :mod:`agent_tools.upwork_extract`
def _eval_session(mux, session_id, expression, *, await_promise=False, read_only=False, timeout_ms=25000):
	return JobExtractor.eval_session(mux, session_id, expression, await_promise=await_promise, read_only=read_only, timeout_ms=timeout_ms)
# @used-by :mod:`agent_tools.upwork_extract`
def attachment_path(directory: Path, filename: str) -> Path:
	return AttachmentDownloader.attachment_path(directory, filename)
# @used-by :mod:`agent_tools.upwork_extract`
def decode_page(page, job_id):
	return PageDecoder(page, job_id).decode()
# @used-by :mod:`agent_tools.upwork_extract`
def download_attachment(attachment, directory: Path, cookies=(), user_agent='UpworkOnboarding/2'):
	return AttachmentDownloader(attachment, directory, cookies, user_agent).download()
# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
# @used-by :mod:`agent_tools.upwork_extract`
def extract_upwork_job(url_or_id, cdp_port=9222, fetch_related=True, attachments_dir=None, tab_id=None, *, session_id=None, chrome_profile=None, profile_directory=None, browser_context_id=None, config=None, http_get=None, cdp_call=None):
	return JobExtractor(url_or_id, cdp_port, fetch_related, attachments_dir, tab_id, session_id=session_id, chrome_profile=chrome_profile, profile_directory=profile_directory, browser_context_id=browser_context_id, config=config, http_get=http_get, cdp_call=cdp_call).extract()
# @used-by :mod:`agent_tools.upwork_extract`
def select_tab(tabs, job_id, tab_id=None):
	return TabSelector(tabs, job_id, tab_id).select()
# @used-by :mod:`agent_tools.upwork_extract`
def upwork_host(url):
	return AttachmentDownloader.upwork_host(url)
__all__ = ['MAX_ATTACHMENT', 'RPC', 'SafeRedirect', '_PAGE_STATE_EXPR', '_eval_session', 'attachment_path', 'decode_page', 'download_attachment', 'extract_upwork_job', 'select_tab', 'upwork_host']

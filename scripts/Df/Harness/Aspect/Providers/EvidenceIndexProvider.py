# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement EvidenceIndexProvider and atomic ResponseAuditor aspect checks": https://github.com/dmitry-ai/harness/issues/875
from __future__ import annotations
from pathlib import Path
from urllib.parse import urlsplit
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Grounding.EvidenceBundleIngestor import EvidenceBundleIngestor
from Df.Harness.Research.UserUrlPolicy import UserUrlPolicy
from Df.Harness.lib.grounding import dfh_extract_blockquote_quotes, dfh_markdown_parser
from Df.Harness.lib.markdown import dfh_iter_inline_segments
from Df.Harness.lib.research import dfh_bare_urls
from agent_tools.repo_link_gate import hydrate_local_repo_urls
from agent_tools.upwork_data import extract_upwork_job_url_id
import json
import re
class EvidenceIndexProvider:
	# @used-by :meth:`EvidenceIndexProvider.build_from_context()`
	# @used-by :meth:`test_response_auditor_aspect_checks.ResponseAuditorAspectChecksTests.test_05_project_root_key_none_root_guard_and_lazy_prepopulated_index_hydration()`
	def __init__(self, root: Path | None, response: str, *, requests: list | tuple=(), touched_files=None, turn=None, turn_state=None) -> None:
		self.root: Path | None = Path(root).resolve() if None is not root and str(root).strip() else None
		self.response, self.requests, self.touched_files, self.turn, self.turn_state = (response or '', list(requests or ()), touched_files, turn, turn_state)
		self.local_repo_urls, self.authored_links, self.authored_urls, self.attributed_quotes = (set(), [], [], [])
		self.client_urls, self.user_facing_urls, self.working_apex_hosts, self.failed_apex_hosts = (set(), [], set(), set())
		self.observed_urls, self.observed_topics, self.observed_http_urls, self.observed_http_topics = (set(), set(), set(), set())
		self.observed_titles, self.observed_topic_titles, self.observed_anchors, self.observed_texts, self.invalid_observations = ({}, {}, {}, {}, {})
		self.observed_error_probes, self.verified_probe_error_urls, self.observed_error_probe_texts = (set(), set(), {})
		self.__pp, self.__refs_done, self.__ext_done, self.__kb_index, self.__kb_loaded, self.__client_hosts = (None, False, False, None, False, None)
	# @used-by :meth:`EvidenceIndexProvider.hydrate_external()`
	def __collect_client_urls(self, pp) -> None:
		job_ids: set[str] = set()
		for req in self.requests:
			self.__record_client_text_urls(req.get('text', '') if isinstance(req, dict) else str(req), job_ids)
		self.__read_project_job_id(pp.project_json, job_ids)
		for pfile in (pp.project_json, pp.manual_kb_dir / 'Project.md', pp.manual_kb_dir / '.md', pp.kb_dir / 'Project.md'):
			if pfile.is_file():
				try:
					self.__record_client_text_urls(pfile.read_text(encoding='utf-8'), job_ids)
				except OSError:
					pass
		self.__expand_upwork_job_urls(job_ids)
	# @used-by :meth:`EvidenceIndexProvider.hydrate_external()`
	def __expand_client_url_aliases(self) -> None:
		failed = self.failed_apex_hosts - self.working_apex_hosts
		for u in list(self.client_urls):
			alias = UserUrlPolicy.non_www_alias(u)
			if alias and UserUrlPolicy.apex_host(u) not in failed:
				self.client_urls.add(alias)
	# @used-by :meth:`EvidenceIndexProvider.__collect_client_urls()`
	def __expand_upwork_job_urls(self, job_ids: set[str]) -> None:
		for jid in job_ids:
			self.client_urls.add(EvidenceBundleIngestor.norm_url(f'https://upwork.com/jobs/{jid}'))
			self.client_urls.add(EvidenceBundleIngestor.norm_url(f'https://www.upwork.com/jobs/{jid}'))
			for u in self.authored_urls:
				if extract_upwork_job_url_id(u) == jid:
					self.client_urls.add(EvidenceBundleIngestor.norm_url(u))
	# @used-by :meth:`EvidenceIndexProvider.extract_markdown_refs()`
	def __extract_blockquote_refs(self, block, last_para_ext_href: str | None) -> None:
		if 'inline' == block.type and block.content:
			bq_hrefs = [tok.attrGet('href') or '' for tok in (block.children or []) if 'link_open' == tok.type and (tok.attrGet('href') or '').startswith(('http://', 'https://'))]
			target_href = bq_hrefs[-1] if bq_hrefs else last_para_ext_href
			if target_href:
				for gq in dfh_extract_blockquote_quotes(block.content, min_guillemet_len=20, allow_backtick_quotes=True, min_orig_len=20):
					self.attributed_quotes.append((target_href, gq))
	# @used-by :meth:`EvidenceIndexProvider.extract_markdown_refs()`
	def __extract_inline_block_refs(self, block) -> str | None:
		ext_in_block: list[str] = []
		has_local_link = False
		in_g, in_d = (False, False)
		for seg in dfh_iter_inline_segments(block.children, include_images=False):
			if 'link' != seg[0]:
				in_g, in_d = self.__record_text_urls(seg, ext_in_block, in_g, in_d)
			elif seg[1].startswith(('http://', 'https://')):
				self.authored_links.append((' '.join(seg[2].split()), seg[1]))
				self.authored_urls.append(seg[1])
				ext_in_block.append(seg[1])
				if (not in_g) and (not in_d):
					self.user_facing_urls.append(seg[1])
			elif seg[1]:
				has_local_link = True
		r = None if has_local_link or (not ext_in_block) else ext_in_block[-1]
		if None is not r and 1 == len(ext_in_block) and block.content:
			self.__record_single_ext_quotes(ext_in_block[0], block.content)
		return r
	# @used-by :meth:`EvidenceIndexProvider.hydrate_external()`
	def __needs_evidence_scan(self, pp) -> bool:
		link_hit = any((self.is_descriptive_title_label(label, href) or ((urlsplit(href).hostname or '').lower() not in ('localhost', '127.0.0.1', '::1') and EvidenceBundleIngestor.norm_url(href) not in self.client_urls) for label, href in self.authored_links))
		www_hit = any((UserUrlPolicy.is_www_host(u) for u in self.user_facing_urls))
		kb_hit = pp.project_json.is_file() and pp.kb_dir.is_dir() and bool(self.authored_urls)
		return link_hit or www_hit or kb_hit or any((EvidenceBundleIngestor.norm_url(href) not in self.client_urls for href, _ in self.attributed_quotes))
	# @used-by :meth:`EvidenceIndexProvider.__collect_client_urls()`
	@staticmethod
	def __read_project_job_id(pjson: Path, job_ids: set[str]) -> None:
		if pjson.is_file():
			try:
				pdata = json.loads(pjson.read_text(encoding='utf-8-sig'))
				if isinstance(pdata, dict) and isinstance(pdata.get('job_id'), str) and pdata['job_id'].startswith('~0'):
					job_ids.add(pdata['job_id'].strip())
			except (OSError, ValueError):
				pass
	# @used-by :meth:`EvidenceIndexProvider.__collect_client_urls()`
	def __record_client_text_urls(self, text: str, job_ids: set[str]) -> None:
		for u in dfh_bare_urls(text):
			self.client_urls.add(EvidenceBundleIngestor.norm_url(u))
			jid = extract_upwork_job_url_id(u, allow_query_or_fragment=True)
			if jid:
				job_ids.add(jid)
	# @used-by :meth:`EvidenceIndexProvider.kb_membership_index()`
	@staticmethod
	def __record_kb_url(u: str, failed: set[str], kb_urls: set[str], kb_topics: set[tuple[str, str]]) -> None:
		nu = EvidenceBundleIngestor.norm_url(u)
		kb_urls.add(nu)
		tk = EvidenceBundleIngestor.discourse_topic_key(nu)
		if tk:
			kb_topics.add(tk)
		alias = UserUrlPolicy.non_www_alias(nu)
		if alias and UserUrlPolicy.apex_host(nu) not in failed:
			kb_urls.add(alias)
			atk = EvidenceBundleIngestor.discourse_topic_key(alias)
			if atk:
				kb_topics.add(atk)
	# @used-by :meth:`EvidenceIndexProvider.__extract_inline_block_refs()`
	def __record_single_ext_quotes(self, ext_url: str, content: str) -> None:
		for gq in re.findall('\u00ab([^\u00bb]{25,})\u00bb', content):
			self.attributed_quotes.append((ext_url, gq))
		for bq in re.findall('`"([^"\\n]{25,})"`', content):
			self.attributed_quotes.append((ext_url, bq))
	# @used-by :meth:`EvidenceIndexProvider.__extract_inline_block_refs()`
	def __record_text_urls(self, seg, ext_in_block: list[str], in_g: bool, in_d: bool) -> tuple[bool, bool]:
		if 'text' == seg[1].type:
			for raw_u in dfh_bare_urls(seg[2]):
				u = raw_u.rstrip('\u00bb')
				if u.startswith(('http://', 'https://')):
					self.authored_urls.append(u)
					ext_in_block.append(u)
			clean, in_g, in_d = UserUrlPolicy.strip_inline_quotes(seg[2], in_g, in_d)
			for raw_u in dfh_bare_urls(clean):
				u = raw_u.rstrip('\u00bb')
				if u.startswith(('http://', 'https://')):
					self.user_facing_urls.append(u)
		return (in_g, in_d)
	# @used-by :meth:`EvidenceIndexProvider.for_context()`
	@classmethod
	def build_from_context(cls, ctx: StageContext) -> EvidenceIndexProvider:
		ex = ctx.extra
		raw_root = ex.get('root') or ex.get('project_root') or ctx.target.repo_root
		idx = cls(Path(raw_root) if raw_root else None, ctx.raw_text(), requests=ex.get('requests') or (), touched_files=ex.get('touched_files'), turn=ex.get('turn'), turn_state=ex.get('turn_state'))
		idx.hydrate_external()
		return idx
	# @used-by :meth:`Df.Harness.Aspect.Checks.Link5NonWwwPolicyCheck.Link5NonWwwPolicyCheck.evaluate()`
	def client_site_hosts(self) -> frozenset[str]:
		if None is self.__client_hosts:
			self.hydrate_external()
			self.__client_hosts = UserUrlPolicy.collect_client_site_hosts(self.__pp.kb_dir / 'Analysis.json', self.__pp.project_json) if None is not self.__pp else frozenset()
		return self.__client_hosts
	# @used-by :meth:`EvidenceIndexProvider.hydrate_external()`
	def extract_markdown_refs(self) -> None:
		if not self.__refs_done:
			self.__refs_done = True
			quote_depth = 0
			last_para_ext_href: str | None = None
			for block in dfh_markdown_parser().parse(self.response):
				if 'blockquote_open' == block.type:
					quote_depth += 1
				elif 'blockquote_close' == block.type:
					quote_depth -= 1
				elif block.type in ('fence', 'code_block'):
					last_para_ext_href = None
				elif 0 < quote_depth:
					self.__extract_blockquote_refs(block, last_para_ext_href)
				elif block.children:
					last_para_ext_href = self.__extract_inline_block_refs(block)
	# @used-by :meth:`Df.Harness.Aspect.Checks.Kb1UrlMembershipCheck.Kb1UrlMembershipCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Link5NonWwwPolicyCheck.Link5NonWwwPolicyCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.LinkLocalTargetCheck.LinkLocalTargetCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1EvidencePresenceCheck.Verify1EvidencePresenceCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1LinkTitleCheck.Verify1LinkTitleCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1QuoteMatchCheck.Verify1QuoteMatchCheck.evaluate()`
	@classmethod
	def for_context(cls, ctx: StageContext) -> EvidenceIndexProvider:
		pre = ctx.extra.get('evidence_index')
		if isinstance(pre, cls):
			pre.hydrate_external()
			r = pre
		else:
			r = ctx.get_or_compute('evidence_index', lambda: cls.build_from_context(ctx))
		return r
	# @used-by :meth:`Df.Harness.Aspect.Checks.LinkLocalTargetCheck.LinkLocalTargetCheck.__audit_touched_text()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.LinkLocalTargetCheck.LinkLocalTargetCheck.evaluate()`
	def grounding_observed_texts(self) -> dict[str, list[str]]:
		extra = {nu: list(self.observed_texts.get(nu) or ()) + list(self.observed_error_probe_texts.get(nu) or ()) for nu in self.observed_error_probes & self.verified_probe_error_urls if self.observed_error_probe_texts.get(nu)}
		return {**self.observed_texts, **extra} if extra else self.observed_texts
	# @used-by :meth:`EvidenceIndexProvider.build_from_context()`
	# @used-by :meth:`EvidenceIndexProvider.client_site_hosts()`
	# @used-by :meth:`EvidenceIndexProvider.for_context()`
	# @used-by :meth:`EvidenceIndexProvider.kb_membership_index()`
	def hydrate_external(self) -> None:
		self.extract_markdown_refs()
		if (not self.__ext_done) and self.authored_urls and (None is not self.root):
			from agent_tools.path_registry import project_paths
			self.__ext_done = True
			self.__pp = project_paths(self.root, exact_root=True)
			self.__collect_client_urls(self.__pp)
			if self.__needs_evidence_scan(self.__pp):
				EvidenceBundleIngestor(self).ingest()
			self.__expand_client_url_aliases()
			self.local_repo_urls = hydrate_local_repo_urls(self)
	# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1LinkTitleCheck.Verify1LinkTitleCheck.evaluate()`
	# @used-by :meth:`EvidenceIndexProvider.__needs_evidence_scan()`
	@staticmethod
	def is_descriptive_title_label(label: str, href: str) -> bool:
		text = (label or '').strip()
		if not text or text.lower().startswith(('http://', 'https://', 'file:')):
			r = False
		else:
			host = (urlsplit(href).hostname or '').lower()
			if text.lower() in (host, f'www.{host}'):
				r = False
			else:
				words = re.findall('[A-Za-z\\u0410-\\u042f\\u0430-\\u044f\\u0401\\u04510-9]{2,}', text)
				r = not (len(text.split()) < 3 or len(words) < 3 or len(text) < 15)
		return r
	# @used-by :meth:`Df.Harness.Aspect.Checks.Kb1UrlMembershipCheck.Kb1UrlMembershipCheck.evaluate()`
	def kb_membership_index(self) -> tuple[set[str], set[tuple[str, str]]] | None:
		if not self.__kb_loaded:
			self.hydrate_external()
			self.__kb_loaded = True
			pp = self.__pp
			if None is not pp and pp.project_json.is_file() and pp.kb_dir.is_dir():
				kb_urls, kb_topics = (set(self.client_urls) | self.local_repo_urls, set())
				failed = self.failed_apex_hosts - self.working_apex_hosts
				kb_files = list(pp.kb_dir.rglob('*.md')) + (list(pp.manual_kb_dir.rglob('*.md')) if pp.manual_kb_dir.is_dir() else [])
				if (pp.kb_dir / 'Analysis.json').is_file():
					kb_files.append(pp.kb_dir / 'Analysis.json')
				for kb_file in kb_files:
					try:
						txt = kb_file.read_text(encoding='utf-8')
					except OSError:
						continue
					for u in dfh_bare_urls(txt):
						self.__record_kb_url(u, failed, kb_urls, kb_topics)
				self.__kb_index = (kb_urls, kb_topics)
		return self.__kb_index
	# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1LinkTitleCheck.Verify1LinkTitleCheck.evaluate()`
	@staticmethod
	def titles_compatible(claimed: str, observed: str) -> bool:
		c_tokens = [w for w in re.findall('[a-z\\u0430-\\u044f\\u04510-9]+', claimed.lower()) if 3 <= len(w)]
		o_tokens = [w for w in re.findall('[a-z\\u0430-\\u044f\\u04510-9]+', observed.lower()) if 3 <= len(w)]
		if not c_tokens or not o_tokens:
			r = True
		elif ' '.join(c_tokens) in ' '.join(o_tokens) or ' '.join(o_tokens) in ' '.join(c_tokens):
			r = True
		else:
			c_set = set(c_tokens)
			r = 0.6 <= len(c_set & set(o_tokens)) / max(1, len(c_set))
		return r
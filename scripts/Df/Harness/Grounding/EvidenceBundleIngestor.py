# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from urllib.parse import urldefrag, urlsplit
# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
from Df.Harness.Analysis.Claim.PrimaryCapabilities import PrimaryCapabilities
# 2026-11-28 "Enforce non-www user URL policy with KB alias grounding": https://github.com/dmitry-ai/harness/issues/416
from Df.Harness.Research.UserUrlPolicy import UserUrlPolicy
from Df.Harness.lib.research import MAX_BYTES
from agent_tools.evidence_loader import load_observation_bundle
import json
import re
# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
_CLAIM_SECTIONS = ('facts', 'claims', 'identity', 'concerns', 'misconceptions', 'causes', 'methods')
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class EvidenceBundleIngestor:
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.validate()`
	# @used-by :meth:`test_df_harness_s11_wave2c_grounding.DfHarnessS11Wave2CGroundingTests.test_response_auditor_ingestor_and_tier0_index()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_04_bundle_loader_and_ingestor_isolate_error_probes_and_aliases()`
	def __init__(self, auditor) -> None:
		self.__auditor = auditor
	# @used-by :meth:`EvidenceBundleIngestor.ingest()`
	def __evidence_dirs(self) -> list[Path]:
		from agent_tools.path_registry import project_paths
		ev_dirs: list[Path] = []
		pp_ev = project_paths(self.__auditor.root, exact_root=True).evidence_dir
		if pp_ev.is_dir():
			ev_dirs.append(pp_ev.resolve())
		elif (self.__auditor.root / '_/\ua616/KB/Evidence').is_dir():
			ev_dirs.append((self.__auditor.root / '_/\ua616/KB/Evidence').resolve())
		elif (self.__auditor.root / '\ua616/KB/Evidence').is_dir():
			ev_dirs.append((self.__auditor.root / '\ua616/KB/Evidence').resolve())
		return ev_dirs
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceBundleIngestor.__expand_non_www_aliases()`
	def __expand_error_probe_aliases(self, failed: set[str]) -> None:
		probes = getattr(self.__auditor, 'observed_error_probes', None)
		if isinstance(probes, set):
			texts = getattr(self.__auditor, 'observed_error_probe_texts', None)
			for nu in list(probes):
				alias = UserUrlPolicy.non_www_alias(nu)
				if alias and UserUrlPolicy.apex_host(nu) not in failed:
					probes.add(alias)
					if isinstance(texts, dict) and nu in texts:
						texts.setdefault(alias, []).extend(texts[nu])
	# 2026-11-28 "Enforce non-www user URL policy with KB alias grounding": https://github.com/dmitry-ai/harness/issues/416
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceBundleIngestor.ingest()`
	def __expand_non_www_aliases(self) -> set[str]:
		working = getattr(self.__auditor, 'working_apex_hosts', set())
		failed = getattr(self.__auditor, 'failed_apex_hosts', set()) - working
		for nu in list(self.__auditor.observed_urls):
			alias = UserUrlPolicy.non_www_alias(nu)
			if not alias or UserUrlPolicy.apex_host(nu) in failed:
				continue
			self.__auditor.observed_urls.add(alias)
			if hasattr(self.__auditor, 'observed_http_urls') and nu in self.__auditor.observed_http_urls:
				self.__auditor.observed_http_urls.add(alias)
			if nu in self.__auditor.observed_titles:
				self.__auditor.observed_titles.setdefault(alias, self.__auditor.observed_titles[nu])
			if nu in self.__auditor.observed_anchors:
				self.__auditor.observed_anchors.setdefault(alias, set()).update(self.__auditor.observed_anchors[nu])
			if nu in self.__auditor.observed_texts:
				self.__auditor.observed_texts.setdefault(alias, []).extend(self.__auditor.observed_texts[nu])
		self.__expand_topic_aliases(failed)
		self.__expand_error_probe_aliases(failed)
		return failed
	# 2026-11-28 "Enforce non-www user URL policy with KB alias grounding": https://github.com/dmitry-ai/harness/issues/416
	# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
	# @used-by :meth:`EvidenceBundleIngestor.__expand_non_www_aliases()`
	def __expand_topic_aliases(self, failed: set[str]) -> None:
		for host, tid in list(self.__auditor.observed_topics):
			if host.startswith('www.') and '.' in host[4:]:
				apex = UserUrlPolicy.apex_host(host)
				if apex not in failed:
					atk = (apex, tid)
					self.__auditor.observed_topics.add(atk)
					if hasattr(self.__auditor, 'observed_http_topics') and (host, tid) in self.__auditor.observed_http_topics:
						self.__auditor.observed_http_topics.add(atk)
					if (host, tid) in self.__auditor.observed_topic_titles:
						self.__auditor.observed_topic_titles.setdefault(atk, self.__auditor.observed_topic_titles[(host, tid)])
	# @used-by :meth:`EvidenceBundleIngestor.ingest()`
	def __ingest_json_file(self, jfile: Path) -> None:
		try:
			if jfile.stat().st_size <= 4 * 1024 * 1024:
				data = json.loads(jfile.read_text(encoding='utf-8'))
				if isinstance(data, dict):
					if 'observation.json' == jfile.name:
						self.__ingest_observation_bundle(jfile, data)
					else:
						src_u = data.get('url') or data.get('html_url') or data.get('source') or ''
						host = (urlsplit(src_u).hostname or '').lower() if isinstance(src_u, str) and src_u.startswith(('http://', 'https://')) else ''
						self.__ingest_json_observations(data, host)
		except (OSError, ValueError):
			pass
	# @used-by :meth:`EvidenceBundleIngestor.__ingest_json_file()`
	# @used-by :meth:`EvidenceBundleIngestor.__ingest_observation_bundle()`
	def __ingest_json_observations(self, parsed: dict, default_host: str) -> None:
		if isinstance(parsed, dict):
			self.__record_direct_payload(parsed, default_host)
			topics: list = []
			if isinstance(parsed.get('topic_list'), dict) and isinstance(parsed['topic_list'].get('topics'), list):
				topics.extend(parsed['topic_list']['topics'])
			if isinstance(parsed.get('topics'), list):
				topics.extend(parsed['topics'])
			for topic in topics:
				self.__record_topic_entry(topic, default_host)
	# 2026-11-28 "Enforce non-www user URL policy with KB alias grounding": https://github.com/dmitry-ai/harness/issues/416
	# @used-by :meth:`EvidenceBundleIngestor.__ingest_json_file()`
	def __ingest_observation_bundle(self, jfile: Path, data: dict) -> None:
		kind, apex = UserUrlPolicy.classify_observation(data)
		if 'working' == kind and apex and hasattr(self.__auditor, 'working_apex_hosts'):
			self.__auditor.working_apex_hosts.add(apex)
		elif 'failed' == kind and apex and hasattr(self.__auditor, 'failed_apex_hosts'):
			self.__auditor.failed_apex_hosts.add(apex)
		bundle = load_observation_bundle(jfile, data, max_bytes=MAX_BYTES)
		if None is not bundle['json_payload']:
			self.__ingest_json_observations(bundle['json_payload'], bundle['host'])
		if not bundle['valid']:
			# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
			self.__record_invalid_bundle(bundle)
		else:
			self.__record_valid_bundle(bundle, is_http=self.__is_http_evidence_path(jfile))
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceBundleIngestor.ingest()`
	def __ingest_verified_probe_errors(self, failed: set[str]) -> None:
		probes = getattr(self.__auditor, 'observed_error_probes', None)
		target = getattr(self.__auditor, 'verified_probe_error_urls', None)
		if isinstance(probes, set) and probes and isinstance(target, set):
			from agent_tools.path_registry import project_paths
			data = self.__read_json_dict(project_paths(self.__auditor.root, exact_root=True).kb_dir / 'Analysis.json')
			for claim in self.__iter_verified_probe_claims(data):
				for ref in claim.get('evidence') or ():
					nu = self.__verified_probe_ref_url(claim, ref)
					if nu:
						target.add(nu)
						alias = UserUrlPolicy.non_www_alias(nu)
						if alias and UserUrlPolicy.apex_host(nu) not in failed:
							target.add(alias)
	# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
	# @used-by :meth:`EvidenceBundleIngestor.__ingest_observation_bundle()`
	@staticmethod
	def __is_http_evidence_path(jfile: Path) -> bool:
		parts = [p.lower() for p in jfile.parts]
		return any(('evidence' == parts[i] and 'http' == parts[i + 1] for i in range(len(parts) - 1)))
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceBundleIngestor.__ingest_verified_probe_errors()`
	@staticmethod
	def __iter_verified_probe_claims(data: dict) -> list[dict]:
		out: list[dict] = []
		for sec in _CLAIM_SECTIONS:
			items = data.get(sec)
			for claim in items if isinstance(items, list) else ():
				props = claim.get('properties') if isinstance(claim, dict) else None
				if isinstance(claim, dict) and 'verified' == claim.get('verification_status') and 'hypothesis' != claim.get('knowledge_type') and (not claim.get('missing_checks')) and isinstance(props, list) and 'probe_error' in props:
					out.append(claim)
		return out
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceBundleIngestor.__ingest_verified_probe_errors()`
	@staticmethod
	def __read_json_dict(path: Path) -> dict:
		r: dict = {}
		if path.is_file():
			try:
				parsed = json.loads(path.read_text(encoding='utf-8-sig'))
				if isinstance(parsed, dict):
					r = parsed
			except (OSError, ValueError):
				pass
		return r
	# @used-by :meth:`EvidenceBundleIngestor.__ingest_json_observations()`
	def __record_direct_payload(self, parsed: dict, default_host: str) -> None:
		u = parsed.get('url') or parsed.get('html_url')
		if isinstance(u, str) and u.startswith(('http://', 'https://')):
			nu = self.norm_url(u)
			self.__auditor.observed_urls.add(nu)
			if isinstance(parsed.get('title'), str) and parsed['title'].strip():
				self.__auditor.observed_titles.setdefault(nu, ' '.join(parsed['title'].split()))
			for field in ('body', 'text', 'title'):
				val = parsed.get(field)
				if isinstance(val, str) and val.strip():
					self.__auditor.observed_texts.setdefault(nu, []).append(val)
		if isinstance(parsed.get('title'), str) and parsed['title'].strip() and default_host and isinstance(parsed.get('id'), int):
			tk = (default_host.lower(), str(parsed['id']))
			self.__auditor.observed_topics.add(tk)
			self.__auditor.observed_topic_titles.setdefault(tk, ' '.join(parsed['title'].split()))
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceBundleIngestor.__ingest_observation_bundle()`
	def __record_invalid_bundle(self, bundle: dict) -> None:
		is_err = bool(bundle.get('is_error_probe'))
		err_text = bundle.get('error_probe_text') or ''
		has_probes = hasattr(self.__auditor, 'observed_error_probes')
		has_texts = hasattr(self.__auditor, 'observed_error_probe_texts')
		for u in bundle['urls']:
			nu = self.norm_url(u)
			self.__auditor.invalid_observations.setdefault(nu, bundle['reason'])
			if is_err and has_probes:
				self.__auditor.observed_error_probes.add(nu)
				if err_text and has_texts:
					self.__auditor.observed_error_probe_texts.setdefault(nu, []).append(err_text)
	# @used-by :meth:`EvidenceBundleIngestor.__ingest_json_observations()`
	def __record_topic_entry(self, topic, default_host: str) -> None:
		if isinstance(topic, dict) and isinstance(topic.get('id'), int) and isinstance(topic.get('title'), str):
			t, tid, host = (' '.join(topic['title'].split()), str(topic['id']), default_host)
			tu = topic.get('url')
			if isinstance(tu, str) and tu.startswith(('http://', 'https://')):
				nu = self.norm_url(tu)
				self.__auditor.observed_urls.add(nu)
				self.__auditor.observed_titles.setdefault(nu, t)
				host = host or (urlsplit(nu).hostname or '')
			if host:
				self.__record_topic_host_urls(host.lower(), tid, t, topic.get('slug'))
	# @used-by :meth:`EvidenceBundleIngestor.__record_topic_entry()`
	def __record_topic_host_urls(self, host: str, tid: str, title: str, slug: object) -> None:
		tk = (host, tid)
		self.__auditor.observed_topics.add(tk)
		self.__auditor.observed_topic_titles.setdefault(tk, title)
		urls = [f'https://{host}/t/{tid}']
		if isinstance(slug, str) and slug:
			urls.append(f'https://{host}/t/{slug}/{tid}')
		for u in urls:
			self.__auditor.observed_urls.add(u)
			self.__auditor.observed_titles.setdefault(u, title)
	# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
	# @used-by :meth:`EvidenceBundleIngestor.__ingest_observation_bundle()`
	def __record_valid_bundle(self, bundle: dict, *, is_http: bool=False) -> None:
		for u in bundle['urls']:
			nu = self.norm_url(u)
			self.__auditor.observed_urls.add(nu)
			tk = self.discourse_topic_key(nu)
			if tk:
				self.__auditor.observed_topics.add(tk)
			if is_http:
				self.__record_http_credit(nu, tk)
			for t in bundle['titles']:
				self.__auditor.observed_titles.setdefault(nu, t)
				if tk:
					self.__auditor.observed_topic_titles.setdefault(tk, t)
			if bundle['has_html_anchors']:
				self.__auditor.observed_anchors.setdefault(nu, set()).update(bundle['anchors'])
			if bundle['texts']:
				self.__auditor.observed_texts.setdefault(nu, []).extend(bundle['texts'])
	# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
	# @used-by :meth:`EvidenceBundleIngestor.__record_valid_bundle()`
	def __record_http_credit(self, nu: str, tk: tuple[str, str] | None) -> None:
		if hasattr(self.__auditor, 'observed_http_urls'):
			self.__auditor.observed_http_urls.add(nu)
		if tk and hasattr(self.__auditor, 'observed_http_topics'):
			self.__auditor.observed_http_topics.add(tk)
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceBundleIngestor.__ingest_verified_probe_errors()`
	def __verified_probe_ref_url(self, claim: dict, ref) -> str | None:
		r: str | None = None
		if isinstance(ref, dict) and 'observation' == ref.get('kind'):
			try:
				caps, saved = PrimaryCapabilities(self.__auditor.root, ref, claim_properties=claim.get('properties') or ()).resolve()
			except (OSError, ValueError, KeyError, IndexError, TypeError, UnicodeError, ImportError):
				caps, saved = (set(), {})
			if 'probe_error' in caps and True is saved.get('probe_metadata') and isinstance(ref.get('source'), str):
				r = self.norm_url(ref['source'])
		return r
	# @used-by :func:`agent_tools.response_grounding._discourse_topic_key()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__check_kb_membership()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__check_link_observations()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__check_link_titles()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__record_kb_url()`
	# @used-by :meth:`EvidenceBundleIngestor.__record_valid_bundle()`
	@staticmethod
	def discourse_topic_key(url: str) -> tuple[str, str] | None:
		m = re.match('^https?://([^/:?#]+)/t/(?:[^/?#]+/)?(\\d+)(?:$|[/?#])', url.strip(), re.I)
		return (m.group(1).lower(), m.group(2)) if m else None
	# 2026-11-28 "Enforce non-www user URL policy with KB alias grounding": https://github.com/dmitry-ai/harness/issues/416
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.validate()`
	# @used-by :meth:`test_df_harness_s11_wave2c_grounding.DfHarnessS11Wave2CGroundingTests.test_response_auditor_ingestor_and_tier0_index()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_04_bundle_loader_and_ingestor_isolate_error_probes_and_aliases()`
	def ingest(self) -> None:
		for ev_dir in self.__evidence_dirs():
			for jfile in ev_dir.rglob('*.json'):
				if not jfile.name.startswith('extracted-'):
					self.__ingest_json_file(jfile)
		failed = self.__expand_non_www_aliases()
		# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
		self.__ingest_verified_probe_errors(failed)
	# @used-by :func:`agent_tools.response_grounding._norm_url()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__check_external_refs()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__check_kb_membership()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__check_link_observations()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__check_link_titles()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__expand_upwork_job_urls()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__needs_evidence_scan()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__record_client_text_urls()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__record_kb_url()`
	# @used-by :meth:`EvidenceBundleIngestor.__record_direct_payload()`
	# @used-by :meth:`EvidenceBundleIngestor.__record_invalid_bundle()`
	# @used-by :meth:`EvidenceBundleIngestor.__record_topic_entry()`
	# @used-by :meth:`EvidenceBundleIngestor.__record_valid_bundle()`
	# @used-by :meth:`EvidenceBundleIngestor.__verified_probe_ref_url()`
	@staticmethod
	def norm_url(url: str) -> str:
		return urldefrag(url.strip())[0].rstrip('/')
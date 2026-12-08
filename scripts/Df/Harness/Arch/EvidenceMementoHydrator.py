# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
import json
import re
import tempfile
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.Research.EvidenceQuerier import EvidenceQuerier
class EvidenceMementoHydrator:
	MAX_EXCERPT_CHARS = 1500
	MAX_TOTAL_BYTES = 24576
	MAX_URLS = 12
	__FENCE_RE = re.compile(r'```[\s\S]*?```')
	__INLINE_CODE_RE = re.compile(r'`[^`\r\n]+`')
	__LOCAL_HOSTS = frozenset({'127.0.0.1', '::1', 'example.com', 'example.net', 'example.org', 'localhost'})
	__URL_RE = re.compile(r'https?://[^\s<>\]\)"\']+', re.I)
	__WORKSPACE_GITHUB_SEGMENTS = frozenset({'commit', 'compare', 'issues', 'pull', 'releases'})
	# @used-by :meth:`EvidenceMementoHydrator.hydrate()`
	@staticmethod
	def __cap_excerpts(observations: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		total_bytes = 2
		for obs in observations[:EvidenceMementoHydrator.MAX_URLS]:
			item = {'url': obs.get('url'), 'final_url': obs.get('final_url'), 'title': obs.get('title'), 'observation': obs.get('observation'), 'anchors': list((obs.get('anchors') or ())[:40]), 'excerpt': str(obs.get('excerpt') or '')[:EvidenceMementoHydrator.MAX_EXCERPT_CHARS]}
			chunk = len(json.dumps(item, ensure_ascii=False).encode('utf-8')) + 2
			if EvidenceMementoHydrator.MAX_TOTAL_BYTES < total_bytes + chunk:
				break
			out.append(item)
			total_bytes += chunk
		return out
	# @used-by :meth:`EvidenceMementoHydrator.hydrate()`
	@staticmethod
	def __is_in_tempdir(path: Path) -> bool:
		try:
			r = Path(path).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
		except (OSError, ValueError):
			r = False
		return r
	# @used-by :meth:`EvidenceMementoHydrator.__should_include_url()`
	@staticmethod
	def __is_workspace_or_excluded_github(host: str, path: str, excl_slugs: set[str]) -> bool:
		r = False
		if host in ('github.com', 'www.github.com'):
			segs = [s for s in path.strip('/').split('/') if s]
			if 2 > len(segs):
				r = True
			else:
				slug = f'{segs[0]}/{segs[1]}'.lower()
				is_meta = slug.endswith('--meta') or slug in excl_slugs or (slug.startswith('dmitry-ai/') and 2 < len(segs) and 'blob' == segs[2].lower())
				is_non_doc = 2 < len(segs) and segs[2].lower() in EvidenceMementoHydrator.__WORKSPACE_GITHUB_SEGMENTS
				r = is_meta or is_non_doc
		return r
	# @used-by :meth:`EvidenceMementoHydrator.extract_external_doc_urls()`
	@staticmethod
	def __should_include_url(url: str, excl_slugs: set[str]) -> bool:
		if '...' in url or '<' in url or '>' in url:
			r = False
		else:
			parsed = urlsplit(url)
			host = (parsed.hostname or '').lower()
			r = bool(host) and host not in EvidenceMementoHydrator.__LOCAL_HOSTS and (not EvidenceMementoHydrator.__is_workspace_or_excluded_github(host, parsed.path, excl_slugs))
		return r
	# @used-by :meth:`EvidenceMementoHydrator.hydrate()`
	# @used-by :meth:`test_external_spec_memento_and_kb_credit.ExternalSpecMementoAndKbCreditTests.test_02_memento_hydrator_filters_code_spans_caps_payload_and_fails_closed()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_04_executable_contract_locks_roundtrip_subtasks_1_to_4()`
	@staticmethod
	def extract_external_doc_urls(spec_text: str | None, *, exclude_slugs: Sequence[str]=()) -> list[str]:
		cleaned = EvidenceMementoHydrator.__INLINE_CODE_RE.sub(' ', EvidenceMementoHydrator.__FENCE_RE.sub(' ', spec_text or ''))
		excl = {str(s).strip().lower() for s in exclude_slugs if str(s).strip()}
		found: list[str] = []
		for raw in EvidenceMementoHydrator.__URL_RE.findall(cleaned):
			url = raw.rstrip('.,;:')
			if url and EvidenceMementoHydrator.__should_include_url(url, excl) and url not in found:
				found.append(url)
				if EvidenceMementoHydrator.MAX_URLS <= len(found):
					break
		return found
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.prepare_artifacts()`
	# @used-by :meth:`test_external_spec_memento_and_kb_credit.ExternalSpecMementoAndKbCreditTests.test_02_memento_hydrator_filters_code_spans_caps_payload_and_fails_closed()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_04_executable_contract_locks_roundtrip_subtasks_1_to_4()`
	@staticmethod
	def hydrate(root: Path | None, spec_text: str | None, *, repo: Path | None=None, kind: str='design', strict_external_specs: bool | None=None, unified_design: bool=False) -> tuple[list[str], list[dict[str, Any]]]:
		if ('design' != kind and (not unified_design)) or None is root or (not spec_text):
			r: tuple[list[str], list[dict[str, Any]]] = ([], [])
		else:
			slug = RepoReceiptSpecification.repo_slug(repo)
			ext_urls = EvidenceMementoHydrator.extract_external_doc_urls(spec_text, exclude_slugs=(slug,) if slug else ())
			if not ext_urls:
				r = ([], [])
			else:
				qres = EvidenceQuerier(root, urls=ext_urls, include_anchors=True, include_excerpts=True, max_excerpt_chars=EvidenceMementoHydrator.MAX_EXCERPT_CHARS, exact_url_match=True, valid_only=True).query()
				is_strict = (not EvidenceMementoHydrator.__is_in_tempdir(root)) if None is strict_external_specs else bool(strict_external_specs)
				if qres['missing_urls'] and is_strict:
					r = ([f'UNCOLLECTED_EXTERNAL_SPEC: {u}; collect via harness.py collect-http before arch-prepare' for u in qres['missing_urls']], [])
				else:
					r = ([], EvidenceMementoHydrator.__cap_excerpts(qres['observations']))
		return r
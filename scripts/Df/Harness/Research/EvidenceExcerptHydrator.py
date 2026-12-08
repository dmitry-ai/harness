# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
from __future__ import annotations
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urldefrag, urlsplit
from Df.Harness.Research.EvidenceQuerier import EvidenceQuerier
from Df.Harness.Research.UserUrlPolicy import UserUrlPolicy
import json
import re
class EvidenceExcerptHydrator:
	MAX_EXCERPT_CHARS = 1500
	MAX_TOTAL_BYTES = 65536
	MAX_URLS = 40
	__DEFAULT_MISSING_TEMPLATE = 'MISSING_EVIDENCE_URL: {url}'
	__FENCE_RE = re.compile(r'```[\s\S]*?```')
	__INLINE_CODE_RE = re.compile(r'`[^`\r\n]+`')
	__LOCAL_HOSTS = frozenset({'127.0.0.1', '::1', 'example.com', 'example.net', 'example.org', 'localhost'})
	__MIN_SCALED_CHARS = 120
	__URL_RE = re.compile(r'https?://[^\s<>\]\)"\']+', re.I)
	__WORKSPACE_GITHUB_SEGMENTS = frozenset({'commit', 'compare', 'issues', 'pull', 'releases'})
	# @used-by :meth:`EvidenceExcerptHydrator.__select_urls_by_base()`
	# @used-by :meth:`EvidenceExcerptHydrator.preserve_host_bases()`
	@staticmethod
	def __base_and_frag_key(url: str, preserve_host_bases: Collection[str]=()) -> tuple[str, str]:
		base, frag = urldefrag(url)
		raw = base.strip().rstrip('/').lower()
		stripped = UserUrlPolicy.strip_www(raw)
		return (raw if stripped in preserve_host_bases else stripped, frag.lstrip('#').lower())
	# @used-by :meth:`EvidenceExcerptHydrator.__build_anchor_fields()`
	# @used-by :meth:`EvidenceExcerptHydrator.__build_quoted_fields()`
	@staticmethod
	def __bound_anchor_excerpts(raw: Any, max_chars: int) -> dict[str, str]:
		pairs = [(str(k), str(v or '').strip()) for k, v in raw.items() if str(v or '').strip()] if isinstance(raw, dict) else []
		out: dict[str, str] = {}
		rem = max(0, max_chars)
		for idx, (key, text) in enumerate(pairs):
			if 0 >= rem:
				break
			chunk = text[:max(1, rem // (len(pairs) - idx))]
			out[key] = chunk
			rem -= len(chunk)
		return out
	# @used-by :meth:`EvidenceExcerptHydrator.__build_quoted_fields()`
	@staticmethod
	def __bound_quote_windows(raw: Any, max_chars: int) -> list[dict[str, Any]]:
		entries = [e for e in raw if isinstance(e, dict) and str(e.get('window') or '').strip()] if isinstance(raw, list) else []
		out: list[dict[str, Any]] = []
		rem = max(0, max_chars)
		for idx, entry in enumerate(entries):
			if 0 >= rem:
				break
			quote = str(entry.get('quote') or '')[:120]
			win = EvidenceExcerptHydrator.__crop_window(str(entry['window']).strip(), quote, max(1, rem // (len(entries) - idx)))
			out.append({'quote': quote, 'anchor': entry.get('anchor'), 'window': win})
			rem -= len(win)
		return out
	# @used-by :meth:`EvidenceExcerptHydrator.__build_excerpt_item()`
	@staticmethod
	def __build_anchor_fields(raw_ex: str, raw_anc: dict[str, Any], char_budget: int, *, include_details: bool) -> tuple[str, dict[str, str]]:
		overhead = sum((len(str(k)) + 3 for k in raw_anc)) + 3 * max(0, len(raw_anc) - 1)
		if not include_details:
			anc = EvidenceExcerptHydrator.__bound_anchor_excerpts(raw_anc, max(len(raw_anc), char_budget - overhead))
			r: tuple[str, dict[str, str]] = (' | '.join((f'[{k}] {v}' for k, v in anc.items()))[:char_budget] if anc else raw_ex[:char_budget], {})
		else:
			anc_lim = max(1, char_budget // 2)
			anc = EvidenceExcerptHydrator.__bound_anchor_excerpts(raw_anc, anc_lim)
			ex_anc = EvidenceExcerptHydrator.__bound_anchor_excerpts(raw_anc, max(len(raw_anc), char_budget - anc_lim - overhead))
			r = (' | '.join((f'[{k}] {v}' for k, v in ex_anc.items()))[:max(1, char_budget - anc_lim)] if ex_anc else raw_ex[:char_budget], anc)
		return r
	# @used-by :meth:`EvidenceExcerptHydrator.__cap_excerpts()`
	# @used-by :meth:`EvidenceExcerptHydrator.__fit_budget()`
	@staticmethod
	def __build_excerpt_item(obs: dict[str, Any], char_budget: int, *, include_details: bool=True, max_anchors: int=40) -> dict[str, Any]:
		raw_ex = str(obs.get('excerpt') or '')
		raw_anc = obs.get('anchor_excerpts') if isinstance(obs.get('anchor_excerpts'), dict) else {}
		raw_wins = obs.get('quote_windows') if isinstance(obs.get('quote_windows'), list) else []
		item: dict[str, Any] = {'url': obs.get('url'), 'final_url': obs.get('final_url'), 'title': obs.get('title'), 'observation': obs.get('observation'), 'anchors': EvidenceExcerptHydrator.__prioritized_anchors(obs, max_anchors), 'excerpt': raw_ex[:char_budget]}
		wins: list[dict[str, Any]] = []
		anc: dict[str, str] = {}
		if raw_wins and 0 < char_budget:
			item['excerpt'], wins, anc = EvidenceExcerptHydrator.__build_quoted_fields(raw_ex, raw_wins, raw_anc, char_budget, include_details=include_details)
		elif 1 < len(raw_anc) and 0 < char_budget:
			item['excerpt'], anc = EvidenceExcerptHydrator.__build_anchor_fields(raw_ex, raw_anc, char_budget, include_details=include_details)
		if wins:
			item['quote_windows'] = wins
		if anc:
			item['anchor_excerpts'] = anc
		return item
	# @used-by :meth:`EvidenceExcerptHydrator.__build_excerpt_item()`
	@staticmethod
	def __build_quoted_fields(raw_ex: str, raw_wins: list[Any], raw_anc: dict[str, Any], char_budget: int, *, include_details: bool) -> tuple[str, list[dict[str, Any]], dict[str, str]]:
		sep_pad = 5 * max(0, len(raw_wins) - 1)
		if not include_details:
			wins = EvidenceExcerptHydrator.__bound_quote_windows(raw_wins, max(1, char_budget - sep_pad))
			r: tuple[str, list[dict[str, Any]], dict[str, str]] = (' ... '.join((w['window'] for w in wins))[:char_budget] if wins else raw_ex[:char_budget], [], {})
		else:
			win_lim = max(1, int(char_budget * (0.35 if raw_anc else 0.5)))
			wins = EvidenceExcerptHydrator.__bound_quote_windows(raw_wins, max(1, win_lim - sep_pad))
			ex_text = ' ... '.join((w['window'] for w in wins))[:max(1, char_budget - win_lim)] if wins else raw_ex[:char_budget]
			anc_lim = max(0, char_budget - len(ex_text) - sum((len(w['window']) for w in wins)))
			anc = EvidenceExcerptHydrator.__bound_anchor_excerpts(raw_anc, anc_lim) if raw_anc else {}
			r = (ex_text, wins, anc)
		return r
	# @used-by :meth:`EvidenceExcerptHydrator.hydrate()`
	@staticmethod
	def __cap_excerpts(observations: Sequence[dict[str, Any]], *, max_urls: int, max_total_bytes: int, max_excerpt_chars: int) -> list[dict[str, Any]]:
		selected = list(observations[:max(0, int(max_urls))])
		items = [EvidenceExcerptHydrator.__build_excerpt_item(o, max_excerpt_chars) for o in selected]
		if selected and max_total_bytes < EvidenceExcerptHydrator.__json_bytes(items):
			items = EvidenceExcerptHydrator.__compact_items(selected, items, max_total_bytes=max_total_bytes, max_excerpt_chars=max_excerpt_chars)
		return EvidenceExcerptHydrator.__slice_to_byte_limit(items, max_total_bytes)
	# @used-by :meth:`EvidenceExcerptHydrator.__cap_excerpts()`
	@staticmethod
	def __compact_items(selected: list[dict[str, Any]], items: list[dict[str, Any]], *, max_total_bytes: int, max_excerpt_chars: int) -> list[dict[str, Any]]:
		min_useful = min(EvidenceExcerptHydrator.__MIN_SCALED_CHARS, max_excerpt_chars)
		fitted: list[dict[str, Any]] | None = None
		for include_details, max_anchors in ((True, 40), (False, 40), (True, 8), (False, 8)):
			fitted = EvidenceExcerptHydrator.__fit_budget(selected, max_total_bytes=max_total_bytes, min_chars=min_useful, max_chars=max_excerpt_chars, include_details=include_details, max_anchors=max_anchors)
			if None is not fitted:
				break
		return items if None is fitted else fitted
	# @used-by :meth:`EvidenceExcerptHydrator.__bound_quote_windows()`
	@staticmethod
	def __crop_window(win: str, quote: str, slot: int) -> str:
		if slot >= len(win):
			r = win
		else:
			pos = win.lower().find(quote.lower()) if quote else -1
			if 0 <= pos:
				pad = max(0, (slot - len(quote)) // 2)
				start = max(0, min(pos - pad, len(win) - slot))
			else:
				start = max(0, (len(win) - slot) // 2)
			r = win[start:start + slot].strip()
		return r
	# @used-by :meth:`EvidenceExcerptHydrator.__compact_items()`
	@staticmethod
	def __fit_budget(selected: list[dict[str, Any]], *, max_total_bytes: int, min_chars: int, max_chars: int, include_details: bool, max_anchors: int) -> list[dict[str, Any]] | None:
		best = [EvidenceExcerptHydrator.__build_excerpt_item(o, min_chars, include_details=include_details, max_anchors=max_anchors) for o in selected]
		if max_total_bytes < EvidenceExcerptHydrator.__json_bytes(best):
			r: list[dict[str, Any]] | None = None
		else:
			lo, hi = (min_chars, max_chars)
			for _ in range(7):
				if 16 >= hi - lo:
					break
				mid = (lo + hi) // 2
				cand = [EvidenceExcerptHydrator.__build_excerpt_item(o, mid, include_details=include_details, max_anchors=max_anchors) for o in selected]
				if max_total_bytes >= EvidenceExcerptHydrator.__json_bytes(cand):
					lo, best = (mid, cand)
				else:
					hi = mid - 1
			r = best
		return r
	# @used-by :meth:`EvidenceExcerptHydrator.__resolve_urls()`
	# @used-by :meth:`EvidenceExcerptHydrator.__should_include_url()`
	@staticmethod
	def __is_excluded_github(host: str, path: str, excl_slugs: set[str], exclude_workspace_github: bool) -> bool:
		r = False
		if host in ('github.com', 'www.github.com'):
			segs = [s for s in path.strip('/').split('/') if s]
			if 2 > len(segs):
				r = exclude_workspace_github
			else:
				slug = f'{segs[0]}/{segs[1]}'.lower()
				is_ws = exclude_workspace_github and (slug.endswith('--meta') or (slug.startswith('dmitry-ai/') and 2 < len(segs) and 'blob' == segs[2].lower()) or (2 < len(segs) and segs[2].lower() in EvidenceExcerptHydrator.__WORKSPACE_GITHUB_SEGMENTS))
				r = slug in excl_slugs or is_ws
		return r
	# @used-by :meth:`EvidenceExcerptHydrator.__cap_excerpts()`
	# @used-by :meth:`EvidenceExcerptHydrator.__fit_budget()`
	# @used-by :meth:`EvidenceExcerptHydrator.__slice_to_byte_limit()`
	@staticmethod
	def __json_bytes(obj: Any) -> int:
		return len(json.dumps(obj, ensure_ascii=False).encode('utf-8'))
	# @used-by :meth:`EvidenceExcerptHydrator.__build_excerpt_item()`
	@staticmethod
	def __prioritized_anchors(obs: dict[str, Any], max_anchors: int) -> list[str]:
		raw = [str(a) for a in (obs.get('anchors') or ()) if a]
		if max_anchors >= len(raw):
			r = raw
		else:
			cited = [str(k).lstrip('#') for k in (obs.get('anchor_excerpts') or ())]
			cited.extend((str(w.get('anchor') or '').lstrip('#') for w in (obs.get('quote_windows') or ()) if isinstance(w, dict) and w.get('anchor')))
			ordered = [a for a in dict.fromkeys(cited) if a in raw]
			ordered.extend((a for a in raw if a not in ordered))
			r = ordered[:max_anchors]
		return r
	# @used-by :meth:`EvidenceExcerptHydrator.hydrate()`
	@staticmethod
	def __resolve_urls(urls_or_text: str | Sequence[str], *, exclude_slugs: Sequence[str], max_urls: int, exclude_workspace_github: bool, preserve_host_bases: Collection[str]=()) -> list[str]:
		if isinstance(urls_or_text, str):
			r = EvidenceExcerptHydrator.extract_external_doc_urls(urls_or_text, exclude_slugs=exclude_slugs, max_urls=max_urls, exclude_workspace_github=exclude_workspace_github, preserve_host_bases=preserve_host_bases)
		else:
			excl = {str(s).strip().lower() for s in exclude_slugs if str(s).strip()}
			cands: list[str] = []
			for raw in urls_or_text:
				url = str(raw or '').strip()
				if url.lower().startswith(('http://', 'https://')):
					parsed = urlsplit(url)
					if (not excl and (not exclude_workspace_github)) or (not EvidenceExcerptHydrator.__is_excluded_github((parsed.hostname or '').lower(), parsed.path, excl, exclude_workspace_github)):
						cands.append(url)
			r = EvidenceExcerptHydrator.__select_urls_by_base(cands, max_urls=max_urls, preserve_host_bases=preserve_host_bases)
		return r
	# @used-by :meth:`EvidenceExcerptHydrator.__resolve_urls()`
	# @used-by :meth:`EvidenceExcerptHydrator.extract_external_doc_urls()`
	@staticmethod
	def __select_urls_by_base(candidates: Sequence[str], *, max_urls: int, preserve_host_bases: Collection[str]=()) -> list[str]:
		limit = max(0, int(max_urls))
		selected_bases: set[str] = set()
		seen_pairs: set[tuple[str, str]] = set()
		found: list[str] = []
		for url in candidates:
			base, frag = EvidenceExcerptHydrator.__base_and_frag_key(url, preserve_host_bases)
			pair = (base, frag)
			if base and pair not in seen_pairs and (base in selected_bases or limit > len(selected_bases)):
				selected_bases.add(base)
				seen_pairs.add(pair)
				found.append(url)
		return found
	# @used-by :meth:`EvidenceExcerptHydrator.extract_external_doc_urls()`
	@staticmethod
	def __should_include_url(url: str, excl_slugs: set[str], exclude_workspace_github: bool) -> bool:
		if '...' in url or '<' in url or '>' in url:
			r = False
		else:
			parsed = urlsplit(url)
			host = (parsed.hostname or '').lower()
			r = bool(host) and host not in EvidenceExcerptHydrator.__LOCAL_HOSTS and (not EvidenceExcerptHydrator.__is_excluded_github(host, parsed.path, excl_slugs, exclude_workspace_github))
		return r
	# @used-by :meth:`EvidenceExcerptHydrator.__cap_excerpts()`
	@staticmethod
	def __slice_to_byte_limit(items: list[dict[str, Any]], max_total_bytes: int) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		total_bytes = 2
		for item in items:
			chunk = EvidenceExcerptHydrator.__json_bytes(item) + 2
			if max_total_bytes < total_bytes + chunk:
				item = {k: v for k, v in item.items() if k not in ('anchor_excerpts', 'quote_windows')}
				chunk = EvidenceExcerptHydrator.__json_bytes(item) + 2
				if max_total_bytes < total_bytes + chunk:
					break
			out.append(item)
			total_bytes += chunk
		return out
	# @used-by :meth:`Df.Harness.Arch.EvidenceMementoHydrator.EvidenceMementoHydrator.extract_external_doc_urls()`
	# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__hydrate_evidence_memento()`
	# @used-by :meth:`EvidenceExcerptHydrator.__resolve_urls()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_01_extract_external_doc_urls_caps_unique_base_urls_and_preserves_all_fragments()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_07_pre_heading_quote_www_canonicalization_and_third_party_github_policy()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_09_evidence_excerpt_hydrator_preserves_distinct_hosts_for_allowed_error_probes()`
	@staticmethod
	def extract_external_doc_urls(text: str | None, *, exclude_slugs: Sequence[str]=(), max_urls: int=MAX_URLS, exclude_workspace_github: bool=False, preserve_host_bases: Collection[str]=()) -> list[str]:
		cleaned = EvidenceExcerptHydrator.__INLINE_CODE_RE.sub(' ', EvidenceExcerptHydrator.__FENCE_RE.sub(' ', text or ''))
		excl = {str(s).strip().lower() for s in exclude_slugs if str(s).strip()}
		cands = [url for raw in EvidenceExcerptHydrator.__URL_RE.findall(cleaned) if (url := raw.rstrip('.,;:')) and EvidenceExcerptHydrator.__should_include_url(url, excl, exclude_workspace_github)]
		return EvidenceExcerptHydrator.__select_urls_by_base(cands, max_urls=max_urls, preserve_host_bases=preserve_host_bases)
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`Df.Harness.Arch.EvidenceMementoHydrator.EvidenceMementoHydrator.hydrate()`
	# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__hydrate_evidence_memento()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_03_hydrator_byte_budget_strict_mode_and_arch_delegation()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_06_capacity_shared_budget_fits_all_40_review_and_12_arch_urls()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_08_dense_anchor_and_multi_quote_compaction_preserves_centered_quotes()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_06_evidence_querier_and_hydrator_admit_scoped_error_probes_only_when_allowed()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_07_error_probe_querier_ignores_untrusted_body_and_preserves_key_order()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_09_evidence_excerpt_hydrator_preserves_distinct_hosts_for_allowed_error_probes()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_10_failed_apex_valid_isolation_error_probe_metadata_only_and_nondict_locator_fail_closed()`
	@staticmethod
	def hydrate(root: Path | None, urls_or_text: str | Sequence[str] | None, *, per_url_quotes: Mapping[str, Sequence[str]] | None=None, max_urls: int=MAX_URLS, max_total_bytes: int=MAX_TOTAL_BYTES, max_excerpt_chars: int=MAX_EXCERPT_CHARS, exclude_slugs: Sequence[str]=(), strict: bool=False, error_template: str=__DEFAULT_MISSING_TEMPLATE, exclude_workspace_github: bool=False, allowed_error_probe_urls: Collection[str] | None=None) -> tuple[list[str], list[dict[str, Any]]]:
		if None is root or (not urls_or_text):
			r: tuple[list[str], list[dict[str, Any]]] = ([], [])
		else:
			preserve = EvidenceExcerptHydrator.preserve_host_bases(allowed_error_probe_urls)
			ext_urls = EvidenceExcerptHydrator.__resolve_urls(urls_or_text, exclude_slugs=exclude_slugs, max_urls=max_urls, exclude_workspace_github=exclude_workspace_github, preserve_host_bases=preserve)
			if not ext_urls:
				r = ([], [])
			else:
				qres = EvidenceQuerier(root, urls=ext_urls, per_url_quotes=per_url_quotes, include_anchors=True, include_excerpts=True, max_excerpt_chars=max_excerpt_chars, exact_url_match=True, valid_only=True, allowed_error_probe_urls=allowed_error_probe_urls).query()
				if qres['missing_urls'] and strict:
					r = ([error_template.replace('{url}', u) for u in qres['missing_urls']], [])
				else:
					r = ([], EvidenceExcerptHydrator.__cap_excerpts(qres['observations'], max_urls=max_urls, max_total_bytes=max_total_bytes, max_excerpt_chars=max_excerpt_chars))
		return r
	# 2026-12-09 "Implement ReviewerPromptBuilder and verified probe_error evidence_memento hydration in PackagePreparer": https://github.com/dmitry-ai/harness/issues/643
	# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__hydrate_evidence_memento()`
	# @used-by :meth:`EvidenceExcerptHydrator.hydrate()`
	@staticmethod
	def preserve_host_bases(urls: Collection[str] | None) -> set[str]:
		return {EvidenceExcerptHydrator.__base_and_frag_key(str(u or ''))[0] for u in (urls or ()) if str(u or '').strip()}

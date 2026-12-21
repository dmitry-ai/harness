# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from urllib.parse import urldefrag
from Df.Harness.Research.EvidenceGrepper import EvidenceGrepper
from Df.Harness.Research.Extractor import Extractor
from Df.Harness.Research.ObservationBundleScanner import ObservationBundleScanner
# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
from Df.Harness.Research.UserUrlPolicy import UserUrlPolicy
# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
from Df.Harness.lib.research import dfh_is_error_probe
import json
import re
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class EvidenceQuerier:
	# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :func:`agent_tools.research.evidence_query()`
	# @used-by :meth:`Df.Harness.Analysis.CodeOutlineCli.CodeOutlineCli.__query_evidence_by_url()`
	# @used-by :meth:`Df.Harness.Research.EvidenceExcerptHydrator.EvidenceExcerptHydrator.hydrate()`
	# @used-by :meth:`test_df_harness_s11_wave2c_research.DfHarnessS11Wave2CResearchTests.test_evidence_querier_and_grepper()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_02_evidence_querier_multi_anchor_and_per_url_quote_windows()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_07_pre_heading_quote_www_canonicalization_and_third_party_github_policy()`
	# @used-by :meth:`test_external_spec_memento_and_kb_credit.ExternalSpecMementoAndKbCreditTests.test_01_evidence_querier_exact_match_valid_only_and_bounded_excerpts()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_04_executable_contract_locks_roundtrip_subtasks_1_to_4()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_06_evidence_querier_and_hydrator_admit_scoped_error_probes_only_when_allowed()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_07_error_probe_querier_ignores_untrusted_body_and_preserves_key_order()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_08_evidence_querier_enforces_one_way_failed_apex_www_isolation()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_10_failed_apex_valid_isolation_error_probe_metadata_only_and_nondict_locator_fail_closed()`
	def __init__(self, root, *, urls=None, include_anchors: bool=False, grep_pattern: str | None=None, context_lines: int=2, max_matches: int=20, include_excerpts: bool=False, max_excerpt_chars: int=1500, exact_url_match: bool=False, valid_only: bool=False, per_url_quotes: Mapping[str, Sequence[str]] | None=None, allowed_error_probe_urls: Collection[str] | None=None) -> None:
		self.__root, self.__urls, self.__include_anchors, self.__grep_pattern = (root, urls, include_anchors, grep_pattern)
		self.__context_lines, self.__max_matches, self.__include_excerpts = (context_lines, max_matches, include_excerpts)
		self.__max_excerpt_chars, self.__exact_url_match, self.__valid_only = (max(1, int(max_excerpt_chars)), exact_url_match, valid_only)
		self.__per_url_quotes = per_url_quotes
		self.__allowed_error_probe_urls = {self.__norm_url(str(u)).lower() for u in (allowed_error_probe_urls or ()) if str(u or '').strip()}
	# @used-by :meth:`EvidenceQuerier.__summarize_bundle()`
	@staticmethod
	def __attach_anchors(entry: dict, state: dict) -> None:
		semantic: list[str] = []
		for a in sorted(state['raw_anchors']):
			if a in state['ambiguous_anchors'] or re.fullmatch('L(?:C)?\\d+(?:-L?(?:C)?\\d+)?', a):
				continue
			if a.startswith('user-content-') and 13 < len(a) and (a[13:] in state['raw_anchors']):
				continue
			semantic.append(a)
		entry['anchors'] = semantic
		sec_idx = []
		for h in state['headings']:
			sa = [str(x) for x in (h.get('section_anchors') or ()) if x and str(x) not in state['ambiguous_anchors']]
			sec_idx.append({'level': h.get('level'), 'heading': h.get('text'), 'anchor': f'#{sa[0]}' if sa else (f"#{h['anchor']}" if h.get('anchor') else None)})
		entry['sections'] = sec_idx
	# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceQuerier.query()`
	def __attach_excerpt(self, entry: dict, obs_file: Path, data: dict, state: dict, raw_text: str, failed_apex: set[str] | None=None) -> None:
		eff_secs, fallback = self.__excerpt_source(entry, obs_file, data, state, raw_text)
		anchor_map = self.__collect_anchor_excerpts(eff_secs, self.__query_fragments_for_entry(entry, failed_apex))
		if anchor_map:
			entry['anchor_excerpts'] = anchor_map
		quote_wins = self.__collect_quote_windows(eff_secs, fallback, self.__quotes_for_entry(entry, failed_apex))
		if quote_wins:
			entry['quote_windows'] = quote_wins
			entry['excerpt'] = ' ... '.join((w['window'] for w in quote_wins))[:self.__max_excerpt_chars]
		elif anchor_map:
			entry['excerpt'] = self.__format_anchor_excerpt(anchor_map)
		else:
			entry['excerpt'] = ' '.join(fallback.split())[:self.__max_excerpt_chars]
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceQuerier.__attach_excerpt()`
	def __excerpt_source(self, entry: dict, obs_file: Path, data: dict, state: dict, raw_text: str) -> tuple[list[dict], str]:
		if entry.get('is_error_probe') and (not entry.get('valid_for_citation')):
			r: tuple[list[dict], str] = ([], json.dumps(data, ensure_ascii=False))
		else:
			eff_secs, live_text = self.__hydrated_sections(obs_file, data, state, raw_text)
			plain = live_text or str(state.get('plain_text') or '').strip()
			sec_texts = [] if plain else [str(s.get('content') or '').strip() for s in eff_secs if str(s.get('content') or '').strip()]
			r = (eff_secs, plain or '\n'.join(sec_texts) or raw_text or '')
		return r
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# @used-by :meth:`EvidenceQuerier.__collect_quote_windows()`
	@staticmethod
	def __center_window(text: str, rx: re.Pattern[str], limit: int) -> str:
		flat = ' '.join(text.split())
		if limit >= len(flat):
			r = flat
		else:
			m = rx.search(flat)
			if None is m:
				r = flat[:limit]
			else:
				m_start, m_end = m.span()
				pad = max(0, (limit - (m_end - m_start)) // 2)
				start = max(0, min(m_start - pad, len(flat) - limit))
				r = flat[start:start + limit].strip()
		return r
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# @used-by :meth:`EvidenceQuerier.__attach_excerpt()`
	def __collect_anchor_excerpts(self, eff_secs: list[dict], frags: list[str]) -> dict[str, str]:
		hits: list[tuple[str, str]] = []
		for frag in frags:
			sec = next((s for s in eff_secs if self.__section_matches_frag(s, frag)), None)
			if None is not sec:
				hits.append((f'#{frag}', ' '.join(str(sec['content']).split())))
		out: dict[str, str] = {}
		overhead = 0 if 1 >= len(hits) else sum((len(k) + 3 for k, _ in hits)) + 3 * (len(hits) - 1)
		rem = max(len(hits), self.__max_excerpt_chars - overhead)
		for idx, (key, text) in enumerate(hits):
			chunk = text[:max(1, rem // (len(hits) - idx))]
			out[key] = chunk
			rem = max(0, rem - len(chunk))
		return out
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# @used-by :meth:`EvidenceQuerier.__attach_excerpt()`
	def __collect_quote_windows(self, eff_secs: list[dict], fallback: str, quotes: list[str]) -> list[dict[str, str | None]]:
		found: list[tuple[str, re.Pattern[str], str, str | None]] = []
		for quote in quotes:
			rx = self.__quote_regex(quote)
			src, anchor = self.__match_quote_source(eff_secs, fallback, rx)
			if src:
				found.append((quote, rx, src, anchor))
		out: list[dict[str, str | None]] = []
		rem = max(len(found), self.__max_excerpt_chars - 5 * max(0, len(found) - 1))
		for idx, (quote, rx, src, anchor) in enumerate(found):
			win = self.__center_window(src, rx, max(1, rem // (len(found) - idx)))
			out.append({'quote': quote, 'anchor': anchor, 'window': win})
			rem = max(0, rem - len(win))
		return out
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# @used-by :meth:`EvidenceQuerier.__attach_excerpt()`
	def __format_anchor_excerpt(self, anchor_map: dict[str, str]) -> str:
		if 1 == len(anchor_map):
			r = next(iter(anchor_map.values()))[:self.__max_excerpt_chars]
		else:
			r = ' | '.join((f'[{k}] {v}' for k, v in anchor_map.items()))[:self.__max_excerpt_chars]
		return r
	# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# @used-by :meth:`EvidenceQuerier.__attach_grep()`
	# @used-by :meth:`EvidenceQuerier.__excerpt_source()`
	@staticmethod
	def __hydrated_sections(obs_file: Path, data: dict, state: dict, raw_text: str) -> tuple[list[dict], str]:
		eff_secs = list(state['sections'] or ())
		live_text = ''
		resp_bin = obs_file.parent / 'response.bin'
		if eff_secs and all(('content' not in s for s in eff_secs)) and resp_bin.is_file():
			try:
				live = Extractor(resp_bin.read_bytes(), data.get('content_type') or 'text/html', 'html', data.get('charset') or 'utf-8', status=data.get('status')).extract()
				if isinstance(live.get('sections'), list):
					eff_secs = live['sections']
				if isinstance(live.get('text'), str) and live['text'].strip():
					live_text = live['text']
			except Exception:
				pass
		return (eff_secs, live_text)
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# @used-by :meth:`EvidenceQuerier.__collect_quote_windows()`
	def __match_quote_source(self, eff_secs: list[dict], fallback: str, rx: re.Pattern[str]) -> tuple[str, str | None]:
		matches = EvidenceGrepper.grep_sections(eff_secs, fallback, rx, context_lines=self.__context_lines, max_matches=1)
		anchor = matches[0].get('anchor') if matches else None
		cand = str(matches[0].get('verbatim_context') or '') if matches else ''
		if cand and None is not rx.search(cand):
			r = (cand, anchor)
		else:
			flat = ' '.join(fallback.split())
			r = (flat, anchor) if None is not rx.search(flat) else ('', None)
		return r
	# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceQuerier.__attach_excerpt()`
	def __query_fragments_for_entry(self, entry: dict, failed_apex: set[str] | None=None) -> list[str]:
		fa, is_ep = (failed_apex or set(), bool(entry.get('is_error_probe') and (not entry.get('valid_for_citation'))))
		ekeys = self.__url_keys(entry.get('url') or '', fa) | self.__url_keys(entry.get('final_url') or '', fa)
		frags: list[str] = []
		for qu in self.__urls or ():
			base, frag = urldefrag(str(qu or '').strip())
			norm = frag.lstrip('#').lower()
			qkeys = {self.__norm_url(base).lower()} if is_ep else self.__url_keys(base, fa)
			if norm and (qkeys & ekeys) and norm not in frags:
				frags.append(norm)
		return frags
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# @used-by :meth:`EvidenceQuerier.__collect_quote_windows()`
	@staticmethod
	def __quote_regex(quote: str) -> re.Pattern[str]:
		return re.compile('\\s+'.join((re.escape(tok) for tok in quote.split() if tok)), re.IGNORECASE)
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceQuerier.__attach_excerpt()`
	def __quotes_for_entry(self, entry: dict, failed_apex: set[str] | None=None) -> list[str]:
		out: list[str] = []
		if self.__per_url_quotes:
			fa, is_ep = (failed_apex or set(), bool(entry.get('is_error_probe') and (not entry.get('valid_for_citation'))))
			ekeys = self.__url_keys(entry.get('url') or '', fa) | self.__url_keys(entry.get('final_url') or '', fa)
			for q_url, quotes in self.__per_url_quotes.items():
				qkeys = {self.__norm_url(str(q_url or '')).lower()} if is_ep else self.__url_keys(str(q_url or ''), fa)
				if qkeys & ekeys:
					for raw_q in quotes or ():
						q = ' '.join(str(raw_q or '').split())
						if q and q not in out:
							out.append(q)
		return out
	# 2026-12-08 "Implement layer-neutral EvidenceExcerptHydrator and multi-anchor quote Memento": https://github.com/dmitry-ai/harness/issues/636
	# @used-by :meth:`EvidenceQuerier.__collect_anchor_excerpts()`
	@staticmethod
	def __section_matches_frag(sec: dict, frag: str) -> bool:
		anchors = {str(a).lstrip('#').lower() for a in (sec.get('section_anchors') or ()) if a}
		if sec.get('anchor'):
			anchors.add(str(sec['anchor']).lstrip('#').lower())
		return frag in anchors and bool(str(sec.get('content') or '').strip())
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceQuerier.__summarize_bundle()`
	def __attach_grep(self, entry: dict, obs_file: Path, data: dict, state: dict, raw_text: str, blob_lines: list[str], has_lc: bool, rx: re.Pattern) -> None:
		if entry.get('is_error_probe') and (not entry.get('valid_for_citation')):
			matches = EvidenceGrepper.grep_sections([], json.dumps(data, ensure_ascii=False), rx, context_lines=self.__context_lines, max_matches=self.__max_matches)
		elif blob_lines:
			matches = EvidenceGrepper(rx, context_lines=self.__context_lines, max_matches=self.__max_matches).grep_blob(blob_lines, has_lc_anchors=has_lc)
		elif not rx.search(state['plain_text'] or raw_text):
			matches = []
		else:
			eff_secs, _ = self.__hydrated_sections(obs_file, data, state, raw_text)
			matches = EvidenceGrepper.grep_sections(eff_secs, state['plain_text'] or raw_text, rx, context_lines=self.__context_lines, max_matches=self.__max_matches)
		entry['match_count'], entry['matches'] = (len(matches), matches)
	# @used-by :meth:`EvidenceQuerier.__summarize_bundle()`
	@classmethod
	def __build_entry(cls, obs_file: Path, kb_dir: Path, data: dict, state: dict, blob_lines: list[str], valid_status: bool) -> tuple[dict, bool]:
		url = str(data.get('url') or '').strip()
		status = data.get('status')
		h1_first = state['h1_list'][0] if state['h1_list'] else None
		gh_range, has_lc = cls.__github_line_range(state['raw_anchors'], blob_lines)
		valid_cite = bool(valid_status and (not state['is_shell']))
		rel_obs = obs_file.parent.relative_to(kb_dir).as_posix() if obs_file.parent.is_relative_to(kb_dir) else obs_file.parent.as_posix()
		# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
		entry: dict = {'url': url, 'final_url': str(data.get('final_url') or url).strip(), 'observation': rel_obs, 'kind': data.get('kind') or 'get', 'status': status, 'valid_for_citation': valid_cite, 'is_error_probe': bool(dfh_is_error_probe(data)), 'observed_at': data.get('observed_at'), 'title': state['title'] or h1_first, 'h1': h1_first, 'h1_headings': state['h1_list'], 'word_count': state['word_count']}
		if not valid_cite:
			entry['invalid_reason'] = state['invalid_reason'] or f"error={data.get('error')} status={status}"
		if gh_range:
			entry['github_line_range'] = gh_range
			if blob_lines and (not has_lc):
				entry['line_anchor_hint'] = f'#L1-L{len(blob_lines)}'
		return (entry, has_lc)
	# @used-by :meth:`EvidenceQuerier.query()`
	@staticmethod
	def __collect_obs_files(pp) -> list[Path]:
		http_dirs = [d for d in (pp.evidence_dir / 'HTTP', pp.root / '_/\ua616/KB/Evidence/HTTP', pp.root / '\ua616/KB/Evidence/HTTP') if d.is_dir()]
		seen_dirs: set[Path] = set()
		obs_files: list[Path] = []
		for hd in http_dirs:
			hd_res = hd.resolve()
			if hd_res not in seen_dirs:
				seen_dirs.add(hd_res)
				obs_files.extend(sorted(hd_res.rglob('observation.json')))
		return obs_files
	# @used-by :meth:`EvidenceQuerier.query()`
	def __compile_grep(self) -> re.Pattern | None:
		r: re.Pattern | None = None
		if None is not self.__grep_pattern and str(self.__grep_pattern).strip():
			try:
				r = re.compile(str(self.__grep_pattern), re.IGNORECASE)
			except re.error as exc:
				raise ValueError(f'Invalid --grep regular expression: {exc}') from exc
		return r
	# @used-by :meth:`EvidenceQuerier.__build_entry()`
	@staticmethod
	def __github_line_range(raw_anchors: set[str], blob_lines: list[str]) -> tuple[str | None, bool]:
		lc_nums = sorted({int(m.group(1)) for a in raw_anchors if (m := re.fullmatch('LC(\\d+)', a))})
		has_lc = bool(lc_nums)
		gh_range = f'#LC{lc_nums[0]}..#LC{lc_nums[-1]}' if lc_nums else (f'#LC1..#LC{len(blob_lines)}' if blob_lines else None)
		return (gh_range, has_lc)
	# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceQuerier.__select_entries()`
	@classmethod
	def __match_query_url(cls, qu: str, deduped: list[dict], *, exact: bool=False, failed_apex: set[str] | None=None) -> list[dict]:
		q_norm, fa = (cls.__norm_url(qu).lower(), failed_apex or set())
		q_keys = cls.__url_keys(qu, fa)
		exact_hits = [it for it in deduped if (cls.__url_keys(it.get('url') or '', fa) | cls.__url_keys(it.get('final_url') or '', fa)) & ({q_norm} if it.get('is_error_probe') and (not it.get('valid_for_citation')) else q_keys)]
		return exact_hits if exact or exact_hits else [it for it in deduped if q_norm in cls.__norm_url(it.get('url') or '').lower() or q_norm in cls.__norm_url(it.get('final_url') or '').lower()]
	# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceQuerier.__match_query_url()`
	# @used-by :meth:`EvidenceQuerier.__pool_entry_allowed()`
	# @used-by :meth:`EvidenceQuerier.__query_fragments_for_entry()`
	# @used-by :meth:`EvidenceQuerier.__quotes_for_entry()`
	@classmethod
	def __url_keys(cls, url: str, failed_apex: set[str] | None=None) -> set[str]:
		norm = cls.__norm_url(url).lower()
		out = {norm} if norm else set()
		alias = UserUrlPolicy.non_www_alias(norm) if norm else None
		if alias and (not failed_apex or UserUrlPolicy.apex_host(norm) not in failed_apex):
			out.add(alias.lower())
		return out
	# @used-by :meth:`EvidenceQuerier.__init__()`
	# @used-by :meth:`EvidenceQuerier.__match_query_url()`
	# @used-by :meth:`EvidenceQuerier.__query_fragments_for_entry()`
	# @used-by :meth:`EvidenceQuerier.__quotes_for_entry()`
	# @used-by :meth:`EvidenceQuerier.__url_keys()`
	# @used-by :meth:`EvidenceQuerier.query()`
	@staticmethod
	def __norm_url(url: str) -> str:
		return urldefrag(str(url or '').strip())[0].rstrip('/')
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceQuerier.query()`
	def __pool_entry_allowed(self, item: dict, failed_apex: set[str]) -> bool:
		return bool(item.get('valid_for_citation')) or (bool(item.get('is_error_probe')) and bool(self.__allowed_error_probe_urls) and bool((self.__url_keys(item.get('url') or '', failed_apex) | self.__url_keys(item.get('final_url') or '', failed_apex)) & self.__allowed_error_probe_urls))
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceQuerier.__summarize_bundle()`
	@staticmethod
	def __record_apex_status(data: dict, working_apex: set[str], failed_apex: set[str]) -> None:
		kind, apex = UserUrlPolicy.classify_observation(data)
		if 'working' == kind and apex:
			working_apex.add(apex)
		elif 'failed' == kind and apex:
			failed_apex.add(apex)
	# @used-by :meth:`EvidenceQuerier.query()`
	def __select_entries(self, deduped: list[dict], rx: re.Pattern | None, failed_apex: set[str] | None=None) -> tuple[list[dict], list[str]]:
		query_urls = [str(u).strip() for u in (self.__urls or ()) if str(u).strip()]
		missing: list[str] = []
		if not query_urls:
			selected = [it for it in deduped if None is rx or 0 < it.get('match_count', 0)]
		else:
			selected, seen_obs = ([], set())
			for qu in query_urls:
				matched = self.__match_query_url(qu, deduped, exact=self.__exact_url_match, failed_apex=failed_apex)
				if not matched:
					missing.append(qu)
				else:
					for it in matched:
						if it['observation'] not in seen_obs:
							seen_obs.add(it['observation'])
							selected.append(it)
		return (selected, missing)
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`EvidenceQuerier.query()`
	def __summarize_bundle(self, obs_file: Path, kb_dir: Path, rx: re.Pattern | None, working_apex: set[str], failed_apex: set[str]) -> tuple[dict, tuple[Path, dict, dict, str]] | None:
		try:
			data = json.loads(obs_file.read_text(encoding='utf-8'))
		except (OSError, ValueError):
			data = None
		if not isinstance(data, dict):
			r: tuple[dict, tuple[Path, dict, dict, str]] | None = None
		else:
			self.__record_apex_status(data, working_apex, failed_apex)
			valid_status = (not data.get('error')) and ('dom' == (data.get('kind') or 'get') or (isinstance(data.get('status'), int) and 200 <= data['status'] < 300))
			state, raw_text, blob_lines = ({'is_shell': False, 'invalid_reason': None, 'title': None, 'h1_list': [], 'word_count': None, 'raw_anchors': set(), 'ambiguous_anchors': set(), 'sections': [], 'headings': [], 'plain_text': '', 'recheck_challenge': False}, '', []) if dfh_is_error_probe(data) and (not valid_status) else ObservationBundleScanner(obs_file, data, valid_status).scan()
			entry, has_lc = self.__build_entry(obs_file, kb_dir, data, state, blob_lines, valid_status)
			if self.__include_anchors:
				self.__attach_anchors(entry, state)
			if None is not rx:
				self.__attach_grep(entry, obs_file, data, state, raw_text, blob_lines, has_lc, rx)
			r = (entry, (obs_file, data, state, raw_text))
		return r
	# @used-by :func:`agent_tools.research.evidence_query()`
	# @used-by :meth:`Df.Harness.Analysis.CodeOutlineCli.CodeOutlineCli.__query_evidence_by_url()`
	# @used-by :meth:`Df.Harness.Research.EvidenceExcerptHydrator.EvidenceExcerptHydrator.hydrate()`
	# @used-by :meth:`test_df_harness_s11_wave2c_research.DfHarnessS11Wave2CResearchTests.test_evidence_querier_and_grepper()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_02_evidence_querier_multi_anchor_and_per_url_quote_windows()`
	# @used-by :meth:`test_evidence_excerpt_hydrator.EvidenceExcerptHydratorTests.test_07_pre_heading_quote_www_canonicalization_and_third_party_github_policy()`
	# @used-by :meth:`test_external_spec_memento_and_kb_credit.ExternalSpecMementoAndKbCreditTests.test_01_evidence_querier_exact_match_valid_only_and_bounded_excerpts()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_04_executable_contract_locks_roundtrip_subtasks_1_to_4()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_06_evidence_querier_and_hydrator_admit_scoped_error_probes_only_when_allowed()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_07_error_probe_querier_ignores_untrusted_body_and_preserves_key_order()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_08_evidence_querier_enforces_one_way_failed_apex_www_isolation()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_10_failed_apex_valid_isolation_error_probe_metadata_only_and_nondict_locator_fail_closed()`
	def query(self) -> dict:
		from agent_tools.path_registry import project_paths
		pp = project_paths(self.__root, exact_root=True)
		kb_dir, rx, best_by_url, ctx_by_obs = (pp.kb_dir.resolve(), self.__compile_grep(), {}, {})
		working_apex, failed_apex = (set(), set())
		for obs_f in self.__collect_obs_files(pp):
			res = self.__summarize_bundle(obs_f, kb_dir, rx, working_apex, failed_apex)
			if None is not res:
				item, ctx = res
				key = self.__norm_url(item.get('url') or item.get('final_url') or item['observation']).lower()
				prev = best_by_url.get(key)
				# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
				if None is prev or (bool(item.get('valid_for_citation')), bool(item.get('is_error_probe')), str(item.get('observed_at') or '')) > (bool(prev.get('valid_for_citation')), bool(prev.get('is_error_probe')), str(prev.get('observed_at') or '')):
					best_by_url[key], ctx_by_obs[item['observation']] = (item, ctx)
		eff_failed = failed_apex - working_apex
		pool = [it for it in best_by_url.values() if self.__pool_entry_allowed(it, eff_failed)] if self.__valid_only else list(best_by_url.values())
		selected, missing = self.__select_entries(pool, rx, eff_failed)
		if self.__include_excerpts:
			for it in selected:
				self.__attach_excerpt(it, *ctx_by_obs[it['observation']], eff_failed)
		return {'valid': not missing, 'observation_count': len(selected), 'missing_urls': missing, 'observations': selected}
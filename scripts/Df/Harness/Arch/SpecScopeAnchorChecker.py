# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
# 2026-12-27
# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
# https://github.com/dmitry-ai/harness/issues/1093
class SpecScopeAnchorChecker:
	__SEQ_EXCLUSION_TAGS: tuple[tuple[str, ...], ...] = (('follow', 'up'), ('future', 'issue'), ('not', 'unrolled'), ('out', 'of', 'scope'))
	__SINGLE_EXCLUSION_TAGS = frozenset({'deferred', 'excluded', 'orthogonal'})
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeAnchorChecker.__exclusion_tags()`
	@staticmethod
	def __alpha_words(text: str) -> tuple[str, ...]:
		return tuple((''.join((ch if ch.isalnum() or '_' == ch else ' ' for ch in text.lower())).split()))
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeAnchorChecker.extract_section_items()`
	@staticmethod
	def __append_section_line(target: list[str], stripped: str, in_item: bool) -> bool:
		if (not stripped) or stripped.startswith('<!--'):
			r = False
		elif None is not (item := SpecScopeAnchorChecker.__list_item_text(stripped)):
			target.append(' '.join(item.lower().split()))
			r = True
		elif in_item and target:
			target[-1] = ' '.join(f'{target[-1]} {stripped.lower()}'.split())
			r = True
		else:
			target.append(' '.join(stripped.lower().split()))
			r = True
		return r
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeAnchorChecker.unretained_items()`
	@staticmethod
	def __augment_match(r_idx: int, adj: Sequence[Sequence[int]], seen: set[int], match_cur: dict[int, int]) -> bool:
		r = False
		for c_idx in adj[r_idx]:
			if c_idx in seen:
				continue
			seen.add(c_idx)
			prev = match_cur.get(c_idx)
			if None is prev or SpecScopeAnchorChecker.__augment_match(prev, adj, seen, match_cur):
				match_cur[c_idx] = r_idx
				r = True
				break
		return r
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeAnchorChecker.__item_matches()`
	@staticmethod
	def __backtick_spans(text: str) -> frozenset[str]:
		spans, i, n = (set(), 0, len(text))
		while i < n:
			if '`' != text[i]:
				i += 1
				continue
			j = i
			while j < n and '`' == text[j]:
				j += 1
			end = SpecScopeAnchorChecker.__find_closing_ticks(text, j, j - i)
			if -1 == end:
				i = j
				continue
			if (val := ' '.join(text[j:end].strip().lower().split())):
				spans.add(val)
			i = end + (j - i)
		return frozenset(spans)
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeAnchorChecker.__item_matches()`
	@staticmethod
	def __code_tokens(text: str) -> frozenset[str]:
		out: set[str] = set()
		for tok in SpecScopeAnchorChecker.__ident_tokens(text):
			if '_' in tok and 2 <= len(tok.replace('_', '')):
				out.add(tok)
			elif '-' in tok:
				head, _, tail = tok.partition('-')
				if head.isalpha() and tail.isdigit():
					out.add(tok)
		return frozenset(out)
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeAnchorChecker.__item_matches()`
	@staticmethod
	def __exclusion_tags(text: str) -> frozenset[str]:
		words = SpecScopeAnchorChecker.__alpha_words(text)
		found = {w for w in words if w in SpecScopeAnchorChecker.__SINGLE_EXCLUSION_TAGS}
		for seq in SpecScopeAnchorChecker.__SEQ_EXCLUSION_TAGS:
			width = len(seq)
			if any((words[k:k + width] == seq for k in range(len(words) - width + 1))):
				found.add(' '.join(seq))
		return frozenset(found)
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeAnchorChecker.extract_section_items()`
	@staticmethod
	def __fence_toggle(stripped: str, active: tuple[str, int] | None) -> tuple[bool, tuple[str, int] | None]:
		if None is not active:
			ch, n = active
			closed = stripped.startswith(ch * n) and (not stripped.strip(ch))
			r: tuple[bool, tuple[str, int] | None] = (True, None if closed else active)
		elif stripped.startswith(('```', '~~~')):
			ch = stripped[0]
			n = len(stripped) - len(stripped.lstrip(ch))
			r = (True, (ch, n))
		else:
			r = (False, None)
		return r
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeAnchorChecker.__backtick_spans()`
	@staticmethod
	def __find_closing_ticks(text: str, start: int, width: int) -> int:
		i, n, r = (start, len(text), -1)
		while i < n:
			if '`' != text[i]:
				i += 1
				continue
			j = i
			while j < n and '`' == text[j]:
				j += 1
			if width == j - i:
				r = i
				break
			i = j
		return r
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeAnchorChecker.extract_section_items()`
	@staticmethod
	def __heading_section(stripped: str) -> tuple[bool, str | None]:
		hashes = len(stripped) - len(stripped.lstrip('#'))
		if not (1 <= hashes <= 6 and stripped[hashes:hashes + 1] in ('', ' ', '\t')):
			r: tuple[bool, str | None] = (False, None)
		else:
			title = ' '.join(stripped[hashes:].strip().rstrip('#').strip().lower().split())
			head, _, tail = title.partition(' ')
			norm = tail.strip() if head.endswith('.') and head[:-1].isdigit() else title
			sec = next((k for k, pfx in (('problem', ('problem', 'проблема')), ('ac', ('acceptance criteria', 'критерии приёмки', 'критерии приемки'))) if norm.startswith(pfx)), None)
			r = (True, sec)
		return r
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeAnchorChecker.__code_tokens()`
	# @used-by :meth:`SpecScopeAnchorChecker.__item_matches()`
	# @used-by :meth:`SpecScopeAnchorChecker.mentions_module()`
	@staticmethod
	def __ident_tokens(text: str) -> frozenset[str]:
		cleaned = ''.join((ch if ch.isalnum() or ch in ('-', '_') else ' ' for ch in text.lower()))
		return frozenset((tok.strip('-') for tok in cleaned.split() if tok.strip('-')))
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeAnchorChecker.unretained_items()`
	@staticmethod
	def __item_matches(base_item: str, cur_item: str) -> bool:
		if SpecScopeAnchorChecker.__exclusion_tags(cur_item) - SpecScopeAnchorChecker.__exclusion_tags(base_item):
			r = False
		elif base_item in cur_item:
			r = True
		else:
			b_bt, c_bt = (SpecScopeAnchorChecker.__backtick_spans(base_item), SpecScopeAnchorChecker.__backtick_spans(cur_item))
			b_cd, c_cd = (SpecScopeAnchorChecker.__code_tokens(base_item), SpecScopeAnchorChecker.__code_tokens(cur_item))
			r = b_bt.issubset(c_bt) and b_cd.issubset(c_cd) if b_bt else b_cd.issubset(c_cd) and SpecScopeAnchorChecker.__ident_tokens(base_item).issubset(SpecScopeAnchorChecker.__ident_tokens(cur_item))
		return r
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeAnchorChecker.__append_section_line()`
	@staticmethod
	def __list_item_text(stripped: str) -> str | None:
		r: str | None = None
		if stripped.startswith(('- ', '* ', '+ ')):
			r = stripped[2:].strip()
		else:
			head, sep, tail = stripped.partition(' ')
			if sep and 2 <= len(head) and head[-1] in ('.', ')') and head[:-1].isdigit():
				r = tail.strip()
		return r
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeAnchorChecker.has_logged_transfer()`
	@staticmethod
	def __matching_remediation_texts(rel: str, ledger_entry: Mapping[str, Any]) -> list[str]:
		fids = {str(f.get('id') or '').strip().lower() for f in (ledger_entry.get('round1_findings') or ()) if isinstance(f, Mapping) and FindingScopeSpecification.target_matches(f.get('target'), rel) and str(f.get('id') or '').strip()}
		out: list[str] = []
		for it in ledger_entry.get('remediation_log') or ():
			fid, body = SpecScopeAnchorChecker.__parse_remediation_entry(it)
			if (not fids) or (not fid) or fid in fids:
				out.append(body)
		return out
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeAnchorChecker.__matching_remediation_texts()`
	# @used-by :meth:`SpecScopeAnchorChecker.remediation_text()`
	@staticmethod
	def __parse_remediation_entry(item: Any) -> tuple[str, str]:
		if isinstance(item, Mapping):
			r = (str(item.get('finding_id') or item.get('id') or '').strip().lower(), ' '.join((str(item.get(k) or '') for k in ('action', 'change', 'summary'))).strip())
		else:
			raw = str(item or '').strip()
			head, sep, tail = raw.partition('=')
			fid = head.strip()
			is_fid = bool(sep) and bool(fid) and all((ch.isalnum() or ch in ('-', '_') for ch in fid))
			r = (fid.lower(), tail.strip()) if is_fid else ('', raw)
		return r
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`Df.Harness.Arch.SpecScopeShrinkageSpecification.SpecScopeShrinkageSpecification.extract_section_items()`
	@staticmethod
	def extract_section_items(markdown: str | None) -> tuple[list[str], list[str]]:
		buckets: dict[str, list[str]] = {'ac': [], 'problem': []}
		fence: tuple[str, int] | None = None
		sec: str | None = None
		in_item = False
		for raw in (markdown or '').splitlines():
			s = raw.strip()
			in_fence, fence = SpecScopeAnchorChecker.__fence_toggle(s, fence)
			if in_fence:
				continue
			is_hdr, h_sec = SpecScopeAnchorChecker.__heading_section(s)
			if is_hdr:
				sec, in_item = (h_sec, False)
			elif None is not sec:
				in_item = SpecScopeAnchorChecker.__append_section_line(buckets[sec], s, in_item)
		return (buckets['problem'], buckets['ac'])
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`Df.Harness.Arch.SpecScopeShrinkageSpecification.SpecScopeShrinkageSpecification.__check_zero_ast_diff()`
	@staticmethod
	def has_logged_transfer(rel: str, flagged: Sequence[str], changed_prod: Sequence[str], ledger_entry: Mapping[str, Any]) -> bool:
		others = [m for m in changed_prod if m != rel]
		rems = list(ledger_entry.get('remediation_log') or ())
		if not others:
			r = False
		elif 1 == len(flagged) and (not rems):
			r = True
		else:
			texts = SpecScopeAnchorChecker.__matching_remediation_texts(rel, ledger_entry)
			r = any((SpecScopeAnchorChecker.mentions_module(txt, other) for txt in texts for other in others))
		return r
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeAnchorChecker.has_logged_transfer()`
	@staticmethod
	def mentions_module(text: str, rel_path: str) -> bool:
		norm_t = str(text or '').replace('\\', '/').lower()
		norm_p = str(rel_path or '').strip().replace('\\', '/').lstrip('./').lower()
		name = norm_p.rsplit('/', 1)[-1]
		stem = name[:-3] if name.endswith('.py') else name
		words = set(SpecScopeAnchorChecker.__ident_tokens(norm_t))
		return bool(norm_p) and (norm_p in norm_t or name in norm_t or (bool(stem) and (f'`{stem}`' in norm_t or stem in words)))
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`Df.Harness.Arch.SpecScopeShrinkageSpecification.SpecScopeShrinkageSpecification.__extract_issue_refs()`
	@staticmethod
	def remediation_text(item: Any) -> str:
		return SpecScopeAnchorChecker.__parse_remediation_entry(item)[1]
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`Df.Harness.Arch.SpecScopeShrinkageSpecification.SpecScopeShrinkageSpecification.__check_section_shrinkage()`
	# @used-by tests/61–80/70.py::T70::t16
	@staticmethod
	def unretained_items(r1_items: Sequence[str], cur_items: Sequence[str]) -> list[str]:
		adj = [[c_idx for c_idx, cur in enumerate(cur_items) if SpecScopeAnchorChecker.__item_matches(base_it, cur)] for base_it in r1_items]
		match_cur: dict[int, int] = {}
		for r_idx in range(len(r1_items)):
			SpecScopeAnchorChecker.__augment_match(r_idx, adj, set(), match_cur)
		matched = set(match_cur.values())
		return [base_it for r_idx, base_it in enumerate(r1_items) if r_idx not in matched]
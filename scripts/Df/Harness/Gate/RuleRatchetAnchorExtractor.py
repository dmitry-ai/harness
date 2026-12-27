# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
import re
# 2026-12-27
# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
# https://github.com/dmitry-ai/harness/issues/1095
class RuleRatchetAnchorExtractor:
	ANCHOR_KINDS = ('backticks', 'fences', 'links', 'thresholds')
	BACKTICK_DOC_RE = re.compile(r'`((?:references|rules|skills)/[^`\s]+|apps/[^`\s]+/(?:references|rules|skills)/[^`\s]+)`')
	BACKTICK_RE = re.compile(r'`([^`\n]+)`')
	HEADING_ANY_RE = re.compile(r'^(#{1,6})\s+(.+?)\s*$')
	MD_LINK_RE = re.compile(r'\[[^\]]+\]\(\s*<?([^)>\s]+)>?\s*\)')
	OVERLAP_MIN_RATIO = 0.60
	__FRONTMATTER_RE = re.compile(r'^---\r?\n.*?\r?\n---\r?\n?', re.S)
	__HEADING_H2_RE = re.compile(r'^##\s+(.+?)\s*$', re.M)
	__NUM_WORDS = {'eight': '8', 'eighteen': '18', 'eighty': '80', 'eleven': '11', 'fifteen': '15', 'fifty': '50', 'five': '5', 'forty': '40', 'four': '4', 'fourteen': '14', 'hundred': '100', 'nine': '9', 'nineteen': '19', 'ninety': '90', 'one': '1', 'seven': '7', 'seventeen': '17', 'seventy': '70', 'six': '6', 'sixteen': '16', 'sixty': '60', 'ten': '10', 'thirteen': '13', 'thirty': '30', 'three': '3', 'twelve': '12', 'twenty': '20', 'two': '2', 'zero': '0'}
	__OP_MAP = {'at least': '>=', 'at most': '<=', 'fewer than': '<', 'less than': '<', 'more than': '>', 'no fewer than': '>=', 'no more than': '<=', 'over': '>', 'under': '<', 'up to': '<='}
	__PROSE_CMP_RE = re.compile(r'\b(at\s+most|at\s+least|up\s+to|no\s+more\s+than|no\s+fewer\s+than|more\s+than|fewer\s+than|less\s+than|over|under)\s+(\d[\d,._]*|[a-z]+)\b', re.I)
	__QUANT_UNIT_RE = re.compile(r'\b(\d[\d,._]*|[a-z]+)(?:\s+[a-z][a-z0-9_-]{1,15})?\s+(bytes?|chars?|checks?|days?|entr(?:y|ies)|files?|gates?|hours?|items?|layers?|levels?|lines?|minutes?|modules?|months?|params?|retr(?:y|ies)|rounds?|rules?|search(?:es)?|seconds?|sections?|slices?|sloc|steps?|tokens?|units?|weeks?|words?|years?)\b', re.I)
	__SYM_THRESHOLD_RE = re.compile(r'(?:<=|>=|<|>)\s*\d[\d,._]*(?:%|(?:ms|s|kb|mb|b)\b)?', re.I)
	__UNIT_SINGULAR = {'entries': 'entry', 'retries': 'retry', 'searches': 'search'}
	__WORD_RE = re.compile(r'[a-z0-9_]{4,}')
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleRatchetAnchorExtractor.split_prose_and_fences()`
	@staticmethod
	def __collect_blocks(buf: list[str], blocks: set[str]) -> None:
		mark: tuple[str, int] | None = None
		cur: list[str] = []
		for ln in buf:
			if None is mark:
				s = ln.lstrip(' ')
				ch = s[0] if s else ''
				mark = (ch, len(s) - len(s.lstrip(ch))) if ch in ('`', '~') else None
			elif 3 >= (len(ln) - len(ln.lstrip(' '))) and mark[1] <= len(st := ln.strip()) and {mark[0]} == set(st):
				RuleRatchetAnchorExtractor.__flush_cur(cur, blocks)
				mark, cur = (None, [])
			else:
				cur.append(ln)
		RuleRatchetAnchorExtractor.__flush_cur(cur, blocks)
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleRatchetAnchorExtractor.__collect_blocks()`
	@staticmethod
	def __flush_cur(cur: list[str], blocks: set[str]) -> None:
		blk = '\n'.join((x.rstrip() for x in cur if x.strip()))
		if blk:
			blocks.add(blk)
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleRatchetAnchorExtractor.target_refs_in()`
	@staticmethod
	def __line_is_blind(line: str) -> bool:
		from Df.Harness.Gate.RulesAuditChecker import RulesAuditChecker
		norm = re.sub(r'`(?:apps/[^/`\s]+/(?:references|rules|skills)|rules)/([^`\s]+)`', r'`references/\1`', line)
		norm = re.sub(r'\[([^\]]+)\]\(\s*<?(?!\.\./|[a-z]+://|#)([^)>\s]+)>?\s*\)', r'[\1](../\2)', norm, flags=re.I)
		return RulesAuditChecker.is_blind_reference_line(norm)
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleRatchetAnchorExtractor.extract_target_section()`
	@classmethod
	def __matches_target_heading(cls, title: str, want_slug: str, want_hd: str) -> bool:
		return (bool(want_slug) and want_slug == cls.slugify_heading(title)) or ((not want_slug) and bool(want_hd) and want_hd == title.lower())
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleRatchetAnchorExtractor.extract_thresholds()`
	@classmethod
	def __norm_num(cls, raw: str) -> str | None:
		s = raw.strip().lower()
		return s if s and s[0].isdigit() else cls.__NUM_WORDS.get(s)
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleRatchetAnchorExtractor.extract_thresholds()`
	@classmethod
	def __norm_unit(cls, raw: str) -> str:
		low = raw.strip().lower()
		return cls.__UNIT_SINGULAR.get(low, low[:-1] if low.endswith('s') and 'sloc' != low else low)
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleRatchetAnchorExtractor.is_canonical_overlap()`
	# @used-by :meth:`RuleRatchetAnchorExtractor.is_intra_transfer_overlap()`
	@classmethod
	def __prose_words(cls, text: str) -> set[str]:
		prose, _ = cls.split_prose_and_fences(text)
		no_urls = re.sub(r'\[([^\]]+)\]\(\s*<?[^)>\s]+>?\s*\)', r'\1', prose)
		return set(cls.__WORD_RE.findall(no_urls.lower()))
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleRatchetAnchorExtractor.split_sections()`
	@staticmethod
	def __store_section(out: dict[str, str], hd: str, lines: list[str]) -> None:
		body = '\n'.join(lines).strip()
		if hd or body:
			out[hd] = body
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.__anchor_migrated()`
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.__link_migrated()`
	@staticmethod
	def anchor_matches_prose(text: str, token: str) -> bool:
		return 2 <= len(token) and bool(re.search(r'[A-Za-z0-9]', token)) and bool(re.search(rf'(?<![A-Za-z0-9_.-]){re.escape(token)}(?![A-Za-z0-9_.-])', text))
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.__filter_section_losses()`
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.__plan_section_checks()`
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.extract_anchors()`
	@classmethod
	def extract_anchors(cls, text: str) -> dict[str, set[str]]:
		prose, fences = cls.split_prose_and_fences(text)
		headings = {m.group(1).strip() for m in cls.__HEADING_H2_RE.finditer(prose)}
		backticks = {tok for raw in cls.BACKTICK_RE.findall(prose) if (tok := raw.strip())}
		thresholds = cls.extract_thresholds(prose)
		links = {d for raw in cls.MD_LINK_RE.findall(prose) if (d := raw.strip().strip('<>').split('#', 1)[0].strip() or raw.strip().strip('<>'))}
		return {'backticks': backticks, 'fences': fences, 'headings': headings, 'links': links, 'thresholds': thresholds}
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.__extract_target_texts()`
	@classmethod
	def extract_target_section(cls, text: str, fragment: str, heading: str) -> str:
		want_slug, want_hd = (cls.slugify_heading(fragment), heading.strip().lower())
		cap_lvl, out = (0, [])
		for _, raw, fenced in dfh_mask_fenced_lines(cls.strip_frontmatter(text)):
			hm = None if fenced else cls.HEADING_ANY_RE.match(raw)
			if None is not hm:
				lvl = len(hm.group(1))
				if 0 < cap_lvl and lvl <= cap_lvl:
					break
				if 0 == cap_lvl and cls.__matches_target_heading(hm.group(2).strip(), want_slug, want_hd):
					cap_lvl = lvl
			if 0 < cap_lvl:
				out.append(raw)
		return '\n'.join(out).strip()
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.__filter_section_losses()`
	# @used-by :meth:`RuleRatchetAnchorExtractor.extract_anchors()`
	@classmethod
	def extract_thresholds(cls, prose: str) -> set[str]:
		out = {re.sub(r'\s+', ' ', m.group(0).strip()) for m in cls.__SYM_THRESHOLD_RE.finditer(prose)}
		for m in cls.__PROSE_CMP_RE.finditer(prose):
			op = cls.__OP_MAP.get(re.sub(r'\s+', ' ', m.group(1).strip().lower()))
			num = cls.__norm_num(m.group(2))
			if op and num:
				out.add(f'{op} {num}')
		for m in cls.__QUANT_UNIT_RE.finditer(prose):
			num = cls.__norm_num(m.group(1))
			if num:
				out.add(f'{num} {cls.__norm_unit(m.group(2))}')
		return out
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.__target_evidence_entry()`
	@classmethod
	def is_canonical_overlap(cls, old_body: str, new_body: str, target_section: str) -> bool:
		old_w, new_w, tgt_w = (cls.__prose_words(old_body), cls.__prose_words(new_body), cls.__prose_words(target_section))
		rem = old_w - new_w
		focus = rem if 3 <= len(rem) else old_w
		return bool(focus) and cls.OVERLAP_MIN_RATIO <= len(focus & tgt_w) / len(focus)
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.__intra_shrink_transferred()`
	@classmethod
	def is_intra_transfer_overlap(cls, old_body: str, new_body: str, old_other: str, new_other: str) -> bool:
		rem = cls.__prose_words(old_body) - cls.__prose_words(new_body)
		added = cls.__prose_words(new_other) - cls.__prose_words(old_other)
		return bool(rem) and cls.OVERLAP_MIN_RATIO <= len(rem & added) / len(rem)
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.__extract_target_texts()`
	# @used-by :meth:`RuleRatchetAnchorExtractor.__matches_target_heading()`
	# @used-by :meth:`RuleRatchetAnchorExtractor.extract_target_section()`
	@staticmethod
	def slugify_heading(title: str) -> str:
		cleaned = re.sub(r'[^a-z0-9\s-]', '', (title or '').strip().lower()).strip()
		return re.sub(r'\s+', '-', cleaned)
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleRatchetAnchorExtractor.__prose_words()`
	# @used-by :meth:`RuleRatchetAnchorExtractor.extract_anchors()`
	# @used-by :meth:`RuleRatchetAnchorExtractor.target_refs_in()`
	@classmethod
	def split_prose_and_fences(cls, text: str) -> tuple[str, set[str]]:
		prose, blocks, fbuf = ([], set(), [])
		for _, raw, fenced in dfh_mask_fenced_lines(cls.strip_frontmatter(text)):
			if fenced:
				fbuf.append(raw)
			else:
				if fbuf:
					cls.__collect_blocks(fbuf, blocks)
					fbuf = []
				prose.append(raw)
		cls.__collect_blocks(fbuf, blocks)
		return ('\n'.join(prose), blocks)
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.__plan_section_checks()`
	@classmethod
	def split_sections(cls, text: str) -> dict[str, str]:
		body = cls.strip_frontmatter(text)
		out, cur_hd, cur_lines = ({}, '', [])
		for _, raw, fenced in dfh_mask_fenced_lines(body):
			if (not fenced) and raw.startswith('## ') and (hd := raw[3:].strip()):
				cls.__store_section(out, cur_hd, cur_lines)
				cur_hd, cur_lines = (hd, [])
			else:
				cur_lines.append(raw)
		cls.__store_section(out, cur_hd, cur_lines)
		return out
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleRatchetAnchorExtractor.extract_target_section()`
	# @used-by :meth:`RuleRatchetAnchorExtractor.split_prose_and_fences()`
	# @used-by :meth:`RuleRatchetAnchorExtractor.split_sections()`
	@classmethod
	def strip_frontmatter(cls, text: str) -> str:
		return cls.__FRONTMATTER_RE.sub('', text or '', count=1)
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.__linked_targets_in()`
	@classmethod
	def target_refs_in(cls, text: str) -> list[tuple[str, bool]]:
		prose, _ = cls.split_prose_and_fences(text)
		refs: list[tuple[str, bool]] = []
		for line in prose.splitlines():
			if not cls.__line_is_blind(line):
				refs.extend(((raw, False) for raw in cls.MD_LINK_RE.findall(line)))
				refs.extend(((raw, True) for raw in cls.BACKTICK_DOC_RE.findall(line)))
		return refs
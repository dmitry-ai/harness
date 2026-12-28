# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import unquote
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Arch.MarkdownArchProposalSpecification import MarkdownArchProposalSpecification
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Arch.SiblingSupersessionSpecification import SiblingSupersessionSpecification
from Df.Harness.Arch.SpecValidator import SpecValidator
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
from Df.Harness.Issue.RepoLocator import V2_CODE_RELS
from Df.Harness.Meta.TimestampFormatter import TimestampFormatter
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
from Df.Harness.lib.markdown import FILE_URI_RE, dfh_decode_file_uri, dfh_markdown_it_parser
from Df.Harness.lib.path_template import dfh_is_linked
import json
import posixpath
import re
# 2026-12-28
# "Implement AuditReportReceiptLedger proxy for informational audit reports":
# https://github.com/dmitry-ai/harness/issues/1159
class AuditReportReceiptLedger:
	__ATX_HEAD_RE = re.compile(r'^ {0,3}#{1,6}[ \t]+(.+?)[ \t]*$')
	__FORBIDDEN_HEAD_TOKENS = ('implementation plan', 'paradigm matrix', 'proposed architecture', 'solution method', 'system design', 'target architecture', '\u043c\u0435\u0442\u043e\u0434\u044b \u0440\u0435\u0448\u0435\u043d\u0438\u044f', '\u043f\u043b\u0430\u043d \u0440\u0435\u0430\u043b\u0438\u0437\u0430\u0446\u0438\u0438', '\u043f\u0440\u0435\u0434\u043b\u0430\u0433\u0430\u0435\u043c\u0430\u044f \u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440\u0430', '\u0446\u0435\u043b\u0435\u0432\u0430\u044f \u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440\u0430')
	__FORBIDDEN_PROSE_TOKENS = ('architecture_change', 'paradigm matrix', 'proposed architecture', 'target architecture', '\u0446\u0435\u043b\u0435\u0432\u0430\u044f \u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440\u0430')
	__GITHUB_BLOB_RE = re.compile(r'^https?://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/blob/[^/\s]+/(.+)$', re.I)
	__INNER_TITLES = ('arch-auditor', 'architecture audit', 'architecture falsifier', 'architecture review', 'audit disclosure', 'audit report', 'audit round', 'audit summary', 'audit verdict', 'disclosure', 'finding', 'issue #', 'round ', 'scope', 'summary', 'verdict', '\u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440\u043d\u044b\u0439 \u0430\u0443\u0434\u0438\u0442', '\u0432\u0435\u0440\u0434\u0438\u043a\u0442', '\u0437\u0430\u043c\u0435\u0447\u0430\u043d', '\u0438\u0442\u043e\u0433', '\u043d\u0430\u0445\u043e\u0434\u043a', '\u0440\u0430\u0443\u043d\u0434 ', '\u0441\u0432\u043e\u0434\u043a')
	__MD_PARSER: Any = None
	__M_ID_RE = re.compile(r'(?i)\bM-\d+\b')
	__OUTER_TITLES = ('arch-auditor', 'architecture audit', 'architecture falsifier', 'architecture review', 'audit disclosure', 'audit report', 'audit round', 'audit summary', '\u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440\u043d\u044b\u0439 \u0430\u0443\u0434\u0438\u0442', '\u0430\u0443\u0434\u0438\u0442 \u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440\u044b', '\u0440\u0430\u0441\u043a\u0440\u044b\u0442\u0438\u0435 \u0440\u0430\u0443\u043d\u0434\u043e\u0432 \u0430\u0443\u0434\u0438\u0442\u0430', '\u0440\u0430\u0443\u043d\u0434 \u0430\u0443\u0434\u0438\u0442\u0430', '\u0440\u0430\u0443\u043d\u0434\u044b \u0430\u0443\u0434\u0438\u0442\u0430')
	__PATH_TOK_RE = re.compile(r'https?://[^\s<>)\]`"\']+|(?:[A-Za-z]:[\\/])?(?:[A-Za-z0-9_./\\-]|(?<=\d)\u2013(?=\d)|%[0-9A-Fa-f]{2})+')
	__PKG_CACHE: dict[tuple[str, int, int], dict[str, Any]] = {}
	__RAW_HTML_HEAD_RE = re.compile(r'(?i)<h[1-6](?:\s|>|/)')
	__SPACE_RE = re.compile(r'\s+')
	__WORKTREE_PFX_RE = re.compile(r'^\ua616/data/worktrees/[^/]+/')
	__WS_CODE_RE = re.compile(r'^(?:' + '|'.join((re.escape(f'{p}/') for p in ('code', *V2_CODE_RELS))) + ')')
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.covers_unit()`
	@classmethod
	def __build_ledger_ctx(cls, index: Mapping[str, Any], parent_id: str | None, roots: Sequence[Path]) -> dict[str, Any] | None:
		norm_pid = str(parent_id or '').strip().lower()
		r: dict[str, Any] | None = None
		if norm_pid and (not Enforcement.blocking_findings(dict(index), conversation_id=parent_id)):
			owners = index.get('review_owners') or RepoReceiptSpecification.review_owners(dict(index))
			own_subjs = [e for e in (index.get('approved_subjects') or {}).values() if isinstance(e, Mapping) and e.get('kind') in ('code_diff', 'design') and norm_pid == str(e.get('parent_id') or owners.get(str(e.get('review_id') or '')) or '').strip().lower()]
			if own_subjs and (not cls.__has_unsuperseded_pending(index, own_subjs, norm_pid, owners)):
				r = cls.__collect_approved_and_roots(index, own_subjs, roots)
		return r
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.covers_unit()`
	@classmethod
	def __check_headings_and_collect(cls, tokens: Sequence[Any]) -> tuple[bool, list[str]]:
		cands: list[str] = []
		head_idx, ok = (0, True)
		for i, tok in enumerate(tokens):
			if 'heading_open' == tok.type:
				h_txt = cls.__inline_text(tokens[i + 1]) if i + 1 < len(tokens) else ''
				ok = cls.__heading_allowed(h_txt, is_outer=0 == head_idx) and (not cls.__RAW_HTML_HEAD_RE.search(h_txt))
				head_idx += 1
			elif 'inline' == tok.type:
				ok = not cls.__RAW_HTML_HEAD_RE.search(cls.__inline_text(tok))
				cls.__extract_inline_cands(tok, cands)
			elif tok.type in ('fence', 'code_block'):
				cands.extend(cls.__scan_path_tokens(tok.content or ''))
			if not ok:
				break
		return (ok and 0 < head_idx, cands)
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.covers_unit()`
	@classmethod
	def __check_path_covered(cls, raw: str, ctx: Mapping[str, Any]) -> bool:
		bad, slug, rel = cls.__normalize_candidate(raw, ctx['by_rt'])
		r = not bad
		if r and rel:
			parts = [p for p in rel.split('/') if p]
			for k in range(1, len(parts) + 1):
				pref = '/'.join(parts[:k])
				if cls.__is_governed_path(pref) and (not any(((not slug or (not ms) or slug == ms) and (mr == pref or mr.endswith('/' + pref)) for ms, mr in ctx['approved_mods']))):
					r = False
					break
		return r
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.__build_ledger_ctx()`
	@classmethod
	def __collect_approved_and_roots(cls, index: Mapping[str, Any], own_subjs: Sequence[Mapping[str, Any]], roots: Sequence[Path]) -> dict[str, Any] | None:
		app_mods, rt_slugs, mod_idx, ok = (set(), {}, index.get('approved_modules') or {}, True)
		for entry in own_subjs:
			pkg, e_slug = (cls.__load_unlinked_pkg(entry.get('package'), roots), RepoReceiptSpecification.issue_slug(entry.get('issue_url')))
			norm_rt = posixpath.normpath(str(entry.get('target_repo') or (pkg or {}).get('target_repo') or '').strip().replace('\\', '/')).rstrip('/').casefold()
			if norm_rt and '.' != norm_rt:
				rt_slugs.setdefault(norm_rt, set()).update((e_slug,) if e_slug else ())
			if not cls.__collect_subject_mods(entry, pkg, e_slug, {'approved': app_mods, 'mod_idx': mod_idx}):
				ok = False
				break
		by_rt = sorted(((rt, next(iter(s)) if 1 == len(s) else None) for rt, s in rt_slugs.items()), key=lambda kv: (-len(kv[0]), kv[0], kv[1] or ''))
		return {'approved_mods': app_mods, 'by_rt': by_rt} if ok else None
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.__collect_approved_and_roots()`
	@classmethod
	def __collect_subject_mods(cls, entry: Mapping[str, Any], pkg: Mapping[str, Any] | None, slug: str | None, state: dict[str, Any]) -> bool:
		r = True
		if 'code_diff' == entry.get('kind'):
			for raw_rel, sha in ((pkg or {}).get('module_hashes') or {}).items():
				norm = str(raw_rel).replace('\\', '/').lstrip('./')
				if not cls.__digest_matches(state['mod_idx'], slug, norm, str(sha)):
					r = False
					break
				state['approved'].add((slug, norm))
		elif 'design' == entry.get('kind'):
			state['approved'].update(((slug, n) for raw_p in (pkg or {}).get('declared_participants') or () if (n := str(raw_p).strip().replace('\\', '/').lstrip('./')) and ('/' in n or '.' in n)))
		return r
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.__collect_subject_mods()`
	@staticmethod
	def __digest_matches(mod_idx: Mapping[str, Any], slug: str | None, rel: str, expected_sha: str) -> bool:
		scoped, bare = (mod_idx.get(f'{slug}::{rel}') if slug else None, mod_idx.get(rel))
		bare_slug = RepoReceiptSpecification.issue_slug(bare.get('issue_url')) if isinstance(bare, Mapping) else None
		cand = scoped if isinstance(scoped, Mapping) else (bare if isinstance(bare, Mapping) and ((not slug) or (not bare_slug) or bare_slug == slug) else None)
		return None is cand or str(cand.get('sha256') or '') == expected_sha
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.__check_headings_and_collect()`
	@classmethod
	def __extract_inline_cands(cls, tok: Any, out: list[str]) -> None:
		buf: list[str] = []
		children = tok.children or ()
		if not children:
			out.extend(cls.__scan_path_tokens(tok.content or ''))
		for ch in children:
			if 'text' == ch.type:
				buf.append(ch.content or '')
			elif ch.type in ('em_open', 'em_close', 'strong_open', 'strong_close') and '_' in (ch.markup or ''):
				buf.append(ch.markup)
			else:
				if buf:
					out.extend(cls.__scan_path_tokens(''.join(buf)))
					buf.clear()
				cls.__extract_non_text_child(ch, out)
		if buf:
			out.extend(cls.__scan_path_tokens(''.join(buf)))
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.__extract_inline_cands()`
	@classmethod
	def __extract_non_text_child(cls, ch: Any, out: list[str]) -> None:
		if 'link_open' == ch.type and (href := str(ch.attrGet('href') or '').strip()):
			out.append(href)
		elif 'image' == ch.type:
			out.extend((*(s for s in (str(ch.attrGet('src') or '').strip(),) if s), *cls.__scan_path_tokens(ch.content or '')))
		elif 'code_inline' == ch.type:
			out.extend(cls.__scan_path_tokens(ch.content or ''))
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.covers_unit()`
	@classmethod
	def __has_proposal_prose(cls, u_text: str) -> bool:
		prose_lines, r = ([], False)
		for _, ln, fenced in dfh_mask_fenced_lines(u_text):
			if fenced:
				continue
			norm_ln = cls.__SPACE_RE.sub(' ', ln.lower())
			if TriggerClassifier.M_LINE_RE.match(ln) or cls.__RAW_HTML_HEAD_RE.search(ln) or any((tok in norm_ln for tok in cls.__FORBIDDEN_PROSE_TOKENS)):
				r = True
				break
			prose_lines.append(ln)
		if (not r) and prose_lines:
			prose = '\n'.join(prose_lines)
			if MarkdownArchProposalSpecification().is_satisfied_by(prose) or ('class ' in prose or 'interface ' in prose or 'Protocol ' in prose or 'ABC ' in prose):
				sigs = TriggerClassifier.classify_markdown(prose)['signals']
				r = bool(sigs) and MarkdownArchProposalSpecification().is_satisfied_by(prose, sigs)
		return r
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.__build_ledger_ctx()`
	@classmethod
	def __has_unsuperseded_pending(cls, index: Mapping[str, Any], own_subjs: Sequence[Mapping[str, Any]], norm_pid: str, owners: Mapping[str, Any]) -> bool:
		r = False
		for pkg in (index.get('packages') or {}).values():
			if not isinstance(pkg, Mapping) or pkg.get('subject_kind') not in ('code_diff', 'design') or norm_pid != str(pkg.get('parent_id') or '').strip().lower():
				continue
			st = pkg.get('state')
			if st not in (ReviewPackageState.ABORTED, ReviewPackageState.CACHED) and (ReviewPackageState.RECORDED != st or 'approved' != pkg.get('result')) and (not cls.__pkg_superseded(index, pkg, own_subjs, owners)):
				r = True
				break
		return r
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.__check_headings_and_collect()`
	# @used-by :meth:`AuditReportReceiptLedger.is_audit_heading()`
	@classmethod
	def __heading_allowed(cls, title: str, *, is_outer: bool) -> bool:
		norm_all = cls.__SPACE_RE.sub(' ', str(title or '').lower()).strip()
		stripped = cls.__SPACE_RE.sub(' ', HeadingNumberingSpecification.strip_heading_prefix(title or '')[1].strip('*_` ').lower())
		allowed = cls.__OUTER_TITLES if is_outer else cls.__INNER_TITLES
		return bool(stripped) and (not cls.__M_ID_RE.search(norm_all)) and (not any((tok in norm_all for tok in cls.__FORBIDDEN_HEAD_TOKENS))) and any((stripped.startswith(p) for p in allowed))
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.__check_headings_and_collect()`
	@staticmethod
	def __inline_text(tok: Any) -> str:
		parts = [ch.content or '' if ch.type in ('text', 'code_inline', 'image') else ch.markup for ch in (tok.children or ()) if ch.type in ('text', 'code_inline', 'image') or (ch.type in ('em_open', 'em_close', 'strong_open', 'strong_close') and '_' in (ch.markup or ''))]
		return ''.join(parts) if parts else str(tok.content or '')
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.__check_path_covered()`
	@staticmethod
	def __is_governed_path(pref: str) -> bool:
		low = pref.lower()
		return 'production' == CodeClassifier(pref).classify() or any((low.endswith(h) for h in TriggerClassifier.REGISTRY_PATH_HINTS)) or low.endswith('runtime.json')
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.__collect_approved_and_roots()`
	@classmethod
	def __load_unlinked_pkg(cls, pkg_rel: Any, roots: Sequence[Path]) -> dict[str, Any] | None:
		rel, r = (str(pkg_rel or '').strip(), None)
		for rt in roots if rel else ():
			cand = (rt / rel).resolve()
			if (not dfh_is_linked(cand)) and cand.is_file() and cand.is_relative_to(rt.resolve()):
				try:
					st = cand.stat()
					ck = (str(cand), st.st_mtime_ns, st.st_size)
					r = cls.__PKG_CACHE.get(ck)
					if None is r:
						parsed = json.loads(cand.read_text(encoding='utf-8'))
						if isinstance(parsed, dict):
							cls.__PKG_CACHE[ck] = parsed
							r = parsed
				except (OSError, ValueError):
					r = None
				break
		return r
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.__check_path_covered()`
	@classmethod
	def __normalize_candidate(cls, raw: str, by_rt: Sequence[tuple[str, str | None]]) -> tuple[bool, str | None, str | None]:
		bad, slug, path_s = cls.__unwrap_uri(str(raw or '').strip().strip('<>'))
		if (not bad) and path_s:
			path_s = path_s.replace('\\', '/')
			path_s = path_s.rstrip('.') if path_s.endswith('...') else (path_s[:-1] if path_s.endswith('.') and (not path_s.endswith('..')) else path_s)
			while path_s.startswith('./'):
				path_s = path_s[2:]
			if '..' in [p for p in path_s.split('/') if p]:
				bad, path_s = (True, None)
			else:
				slug, path_s = cls.__strip_known_roots(path_s, slug, by_rt)
		return (bad, slug, path_s)
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.__has_unsuperseded_pending()`
	@staticmethod
	def __pkg_superseded(index: Mapping[str, Any], pkg: Mapping[str, Any], own_subjs: Sequence[Mapping[str, Any]], owners: Mapping[str, Any]) -> bool:
		p_kind = str(pkg.get('subject_kind') or '')
		p_scope = ReviewPackageState.scope_key(pkg.get('parent_id'), pkg.get('issue_url'), p_kind)
		p_ts = TimestampFormatter.parse_timestamp(pkg.get('recorded_at') or pkg.get('dispatched_at') or pkg.get('created_at'))
		r = None is not p_ts and any((p_kind == sub.get('kind') and ReviewPackageState.scope_key(sub.get('parent_id') or pkg.get('parent_id'), sub.get('issue_url'), p_kind) == p_scope and None is not (s_ts := TimestampFormatter.parse_timestamp(sub.get('recorded_at'))) and s_ts >= p_ts for sub in own_subjs))
		if (not r) and 'code_diff' == p_kind:
			stub = {'issue_url': pkg.get('issue_url'), 'parent_id': pkg.get('parent_id'), 'recorded_at': pkg.get('recorded_at') or pkg.get('dispatched_at') or pkg.get('created_at'), 'subject_kind': 'code_diff', 'target_repo': pkg.get('target_repo')}
			r = SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(index, stub, owners=owners)
		return r
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.__check_headings_and_collect()`
	# @used-by :meth:`AuditReportReceiptLedger.__extract_inline_cands()`
	# @used-by :meth:`AuditReportReceiptLedger.__extract_non_text_child()`
	@classmethod
	def __scan_path_tokens(cls, text: str) -> list[str]:
		return [*FILE_URI_RE.findall(text), *cls.__PATH_TOK_RE.findall(FILE_URI_RE.sub(' ', text))]
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.__normalize_candidate()`
	@classmethod
	def __strip_known_roots(cls, path_s: str, slug: str | None, by_rt: Sequence[tuple[str, str | None]]) -> tuple[str | None, str]:
		low = path_s.casefold()
		for rt_norm, rt_slug in by_rt:
			if low.startswith(rt_norm + '/'):
				path_s, slug = (path_s[len(rt_norm) + 1:], slug or rt_slug)
				break
		return (slug, cls.__WS_CODE_RE.sub('', cls.__WORKTREE_PFX_RE.sub('', path_s)))
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.__normalize_candidate()`
	@classmethod
	def __unwrap_uri(cls, s: str) -> tuple[bool, str | None, str | None]:
		low, bad, slug, path_s = (s.lower(), False, None, None)
		if low.startswith(('http://', 'https://')):
			m = cls.__GITHUB_BLOB_RE.match(s.split('#', 1)[0].split('?', 1)[0])
			if None is not m:
				slug, path_s = (m.group(1).lower(), unquote(m.group(2)))
		elif low.startswith('file:///'):
			try:
				path_s = dfh_decode_file_uri(s, reject_remote=True)
			except ValueError:
				bad = True
		elif s:
			path_s = unquote(s)
		return (bad, slug, path_s)
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__unit_covered()`
	# @used-by tests/101–120/110.py
	@classmethod
	def covers_unit(cls, unit_detail: Mapping[str, Any], index: Mapping[str, Any], parent_id: str | None, roots: Sequence[Path]) -> bool:
		r = False
		if 'new_problems' != unit_detail.get('section_origin') and cls.is_audit_heading(str(unit_detail.get('heading') or '')):
			u_text = str(unit_detail.get('text') or '').removeprefix('ancestor_slice:')
			if u_text.strip() and (not SpecValidator.extract_specs(u_text)) and (not cls.__has_proposal_prose(u_text)):
				ctx = cls.__build_ledger_ctx(index, parent_id, roots)
				if None is not ctx:
					if None is cls.__MD_PARSER:
						cls.__MD_PARSER = dfh_markdown_it_parser(preserve_links=True, html=False)
					ok, cands = cls.__check_headings_and_collect(cls.__MD_PARSER.parse(u_text))
					r = ok and all((cls.__check_path_covered(c, ctx) for c in cands))
		return r
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`AuditReportReceiptLedger.covers_unit()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__unit_covered()`
	@classmethod
	def is_audit_heading(cls, raw_heading: str) -> bool:
		m = cls.__ATX_HEAD_RE.match(str(raw_heading or '').strip())
		return cls.__heading_allowed(m.group(1) if None is not m else str(raw_heading or '').strip(), is_outer=True)

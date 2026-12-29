# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Gate.IssueCommentScanner import IssueCommentScanner
import difflib
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class IssueCommentChecker:
	__IMPORT_LINE_RE = re.compile(r'^\s*(?:from\s+\S+\s+import\b|import\b|package\b|use\b|#include\b|#pragma\b|using\b|(?:const|let|var)\s+[\w{},\s]+\s*=\s*require\s*\()')
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :func:`agent_tools.issue_comment_gate.check_issue_comment_violations()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedIssueCommentCheck.StagedIssueCommentCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentPreToolGate.IssueCommentPreToolGate.__eval_resolved()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentStagedGate.IssueCommentStagedGate.verify()`
	# @used-by tests/121–140/126.py::T126::t5
	# @used-by tests/1–20/3.py::T3::t1
	# @used-by tests/1–20/3.py::T3::t10
	# @used-by tests/1–20/3.py::T3::t11
	# @used-by tests/1–20/3.py::T3::t2
	# @used-by tests/1–20/3.py::T3::t3
	# @used-by tests/1–20/3.py::T3::t8
	# @used-by tests/1–20/3.py::T3::t9
	# @used-by tests/61–80/72.py::T72::t1
	# @used-by tests/81–100/83.py::T83::t1
	def __init__(self, path: str | Path, source: str, *, baseline_source: str | None=None, require_new_symbol_comment: bool=True) -> None:
		self.__path = Path(path)
		self.__source = source or ''
		self.__baseline_source = baseline_source
		self.__require_new_symbol = bool(require_new_symbol_comment)
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :meth:`IssueCommentChecker.__check_diff_issue_lines()`
	@staticmethod
	def __check_added_issue_line(rel_label: str, ln: int, cur_lines: list[str], cur_scan: dict, diff_info: dict, py_ast: dict, suffix: str) -> str | None:
		r: str | None = None
		changed_code, del_anchors = (diff_info['changed_code'], diff_info['del_anchors'])
		if ln in cur_scan['code_lines']:
			if changed_code and ln not in changed_code:
				r = f'ISSUE-COMMENT-GATE (MISPLACED_ISSUE_COMMENT): Inline issue URL comment in {rel_label}:{ln} sits on an unchanged line; place it at the modified block or function header'
		else:
			nxt = IssueCommentScanner.next_code_line(ln, cur_scan['code_lines'], len(cur_lines))
			if ln <= cur_scan['header_end'] and None is not nxt:
				r = IssueCommentChecker.__check_header_placement(rel_label, ln, nxt, cur_lines, changed_code, del_anchors, py_ast, suffix, comment_only=bool(diff_info.get('comment_only')))
			elif changed_code or del_anchors:
				r = IssueCommentChecker.__check_body_placement(rel_label, ln, nxt, cur_lines, changed_code, del_anchors, py_ast, suffix)
		return r
	# @used-by :meth:`IssueCommentChecker.check()`
	@staticmethod
	def __check_author_headers(rel_label: str, cur_scan: dict, base_scan: dict | None) -> list[str]:
		errs: list[str] = []
		cur_auth = cur_scan['author_lines']
		base_cnt = len(base_scan['author_lines']) if None is not base_scan else 0
		if 1 < len(cur_auth) and (None is base_scan or base_cnt < len(cur_auth)):
			errs.append(f'ISSUE-COMMENT-GATE (DUPLICATE_AUTHOR_HEADER): Author header appears {len(cur_auth)} times in {rel_label} at line(s) {cur_auth[:5]}; write Dmitrii Fediuk once in the file header')
		cur_out = [ln for ln in cur_auth if cur_scan['header_end'] < ln]
		base_out = len([ln for ln in base_scan['author_lines'] if base_scan['header_end'] < ln]) if None is not base_scan else 0
		if cur_out and base_out < len(cur_out):
			errs.append(f'ISSUE-COMMENT-GATE (AUTHOR_OUTSIDE_HEADER): Author line in {rel_label} at line(s) {cur_out[:5]} appears below the file header; keep author line once at the top of the file')
		return errs
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :meth:`IssueCommentChecker.__check_added_issue_line()`
	@staticmethod
	def __check_body_placement(rel_label: str, ln: int, nxt: int | None, cur_lines: list[str], changed_code: set[int], del_anchors: set[int], py_ast: dict, suffix: str) -> str | None:
		r: str | None = None
		if None is nxt:
			if not any((2 >= abs(d - ln) for d in del_anchors)):
				r = f'ISSUE-COMMENT-GATE (MISPLACED_ISSUE_COMMENT): Issue URL comment at {rel_label}:{ln} has no modified code block below it'
		else:
			st, en, kind = IssueCommentScanner.construct_span(cur_lines, nxt, suffix, py_ast['spans'])
			in_span = nxt in changed_code or any((st <= c <= en for c in changed_code)) or any((st - 1 <= d <= en + 1 for d in del_anchors))
			if not in_span:
				nearest = min(changed_code or del_anchors, key=lambda x: abs(x - ln))
				r = f'ISSUE-COMMENT-GATE (MISPLACED_ISSUE_COMMENT): Issue URL comment at {rel_label}:{ln} does not precede modified code (nearest change at line {nearest})'
			elif 'func' == kind:
				r = IssueCommentChecker.__check_func_scope(rel_label, ln, st, en, changed_code, del_anchors, py_ast['func_header_end'])
			elif 'class' == kind and st not in changed_code:
				r = IssueCommentChecker.__check_class_scope(rel_label, ln, st, en, changed_code, del_anchors, py_ast['class_methods'])
		return r
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :meth:`IssueCommentChecker.__check_body_placement()`
	# @used-by :meth:`IssueCommentChecker.__check_header_placement()`
	@staticmethod
	def __check_class_scope(rel_label: str, ln: int, st: int, en: int, changed_code: set[int], del_anchors: set[int], class_methods: dict[int, list[tuple[int, int]]]) -> str | None:
		r: str | None = None
		methods = class_methods.get(st, ())
		touched = [m for m in methods if any((m[0] <= c <= m[1] for c in changed_code)) or any((m[0] <= d <= m[1] + 1 for d in del_anchors))]
		out_c = [c for c in changed_code if st <= c <= en and (not any((m[0] <= c <= m[1] for m in methods)))]
		out_d = [d for d in del_anchors if st <= d <= en and (not any((m[0] <= d <= m[1] + 1 for m in methods)))]
		if 1 <= len(touched) and (not out_c) and (not out_d):
			r = f'ISSUE-COMMENT-GATE (MISPLACED_ISSUE_COMMENT): Issue URL comment at {rel_label}:{ln} sits on class header while only method at line {touched[0][0]} changed; place it at the modified block or method header'
		return r
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :meth:`IssueCommentChecker.check()`
	@staticmethod
	def __check_diff_issue_lines(rel_label: str, source: str, base_lines: list[str], cur_lines: list[str], base_scan: dict, cur_scan: dict, py_ast: dict, suffix: str, diff_info: dict) -> list[str]:
		from Df.Harness.Tdd.CommentDiff import CommentDiff
		errs: list[str] = []
		if CommentDiff.is_comment_only(rel_label, '\n'.join(base_lines), source):
			diff_info = {**diff_info, 'changed_code': set(), 'comment_only': True, 'del_anchors': set()}
		base_urls = {u for urls in base_scan['issue_lines'].values() for u in urls}
		# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
		for ln in sorted(diff_info['added_issue']):
			if any((u not in base_urls for u in cur_scan['issue_lines'][ln])):
				err = IssueCommentChecker.__check_added_issue_line(rel_label, ln, cur_lines, cur_scan, diff_info, py_ast, suffix)
				if None is not err:
					errs.append(err)
		return errs
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :meth:`IssueCommentChecker.__check_body_placement()`
	# @used-by :meth:`IssueCommentChecker.__check_header_placement()`
	@staticmethod
	def __check_func_scope(rel_label: str, ln: int, st: int, en: int, changed_code: set[int], del_anchors: set[int], func_header_end: dict[int, int]) -> str | None:
		hdr_end = func_header_end.get(st, st)
		hdr_changed = any((st <= c <= hdr_end for c in changed_code)) or any((st <= d <= hdr_end for d in del_anchors))
		if hdr_changed:
			r: str | None = None
		else:
			body_hits = sorted((c for c in changed_code if hdr_end < c <= en)) or sorted((d for d in del_anchors if hdr_end < d <= en))
			at = body_hits[0] if body_hits else en
			r = f'ISSUE-COMMENT-GATE (MISPLACED_ISSUE_COMMENT): Issue URL comment at {rel_label}:{ln} sits on unchanged function/method header while only body line(s) at {at} changed; place it immediately before the modified line or block inside the body'
		return r
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :meth:`IssueCommentChecker.__check_added_issue_line()`
	@staticmethod
	def __check_header_placement(rel_label: str, ln: int, nxt: int, cur_lines: list[str], changed_code: set[int], del_anchors: set[int], py_ast: dict, suffix: str, *, comment_only: bool=False) -> str | None:
		r: str | None = None
		st, en, kind = IssueCommentScanner.construct_span(cur_lines, nxt, suffix, py_ast['spans'])
		direct = nxt in changed_code or (kind not in ('func', 'class') and any((1 >= abs(d - nxt) for d in del_anchors)))
		if not direct:
			is_imp = bool(IssueCommentChecker.__IMPORT_LINE_RE.match(cur_lines[nxt - 1]))
			has_hit = any((st <= c <= en for c in changed_code)) or any((st <= d <= en + 1 for d in del_anchors))
			in_unit = (not is_imp) and kind in ('func', 'class', 'block') and (comment_only or has_hit)
			if not in_unit:
				r = f'ISSUE-COMMENT-GATE (HEADER_DUMPED_ISSUE_COMMENT): Issue URL comment at {rel_label}:{ln} is dumped in the file header above unchanged line {nxt}; place it immediately before the modified block or function/method header'
			elif (not comment_only) and 'func' == kind:
				r = IssueCommentChecker.__check_func_scope(rel_label, ln, st, en, changed_code, del_anchors, py_ast['func_header_end'])
			elif (not comment_only) and 'class' == kind and st not in changed_code:
				r = IssueCommentChecker.__check_class_scope(rel_label, ln, st, en, changed_code, del_anchors, py_ast['class_methods'])
		return r
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :meth:`IssueCommentChecker.check()`
	@staticmethod
	def __check_new_symbols(rel_label: str, cur_scan: dict, cur_ast: dict, base_ast: dict | None, diff_info: dict | None) -> list[str]:
		changed_code = diff_info['changed_code'] if None is not diff_info else set()
		auth_set = set(cur_scan['author_lines'])
		errs: list[str] = []
		for qname, st, def_ln, kind in IssueCommentChecker.__select_new_symbol_defs(cur_ast, base_ast, changed_code):
			hdr_lns: list[int] = []
			cand = st - 1
			while 1 <= cand and cand in cur_scan['comment_lines']:
				if cand not in auth_set:
					hdr_lns.append(cand)
				cand -= 1
			# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
			has_date = any((ln in cur_scan['date_lines'] for ln in hdr_lns))
			has_url = any((ln in cur_scan['issue_lines'] for ln in hdr_lns))
			if not (has_date and has_url):
				errs.append(f'ISSUE-COMMENT-GATE (MISSING_NEW_SYMBOL_ISSUE_COMMENT): Newly added {kind} {qname} at {rel_label}:{def_ln} must carry a YYYY-MM-DD and GitHub issue URL comment in its header')
		return errs
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :meth:`IssueCommentChecker.check()`
	@staticmethod
	def __compute_diff(base_lines: list[str] | None, cur_lines: list[str], base_scan: dict | None, cur_scan: dict) -> dict | None:
		return IssueCommentChecker.__diff_changes(base_lines, cur_lines, base_scan, cur_scan) if None is not base_scan and None is not base_lines and base_scan['code_lines'] else None
	# @used-by :meth:`IssueCommentChecker.__compute_diff()`
	@staticmethod
	def __diff_changes(base_lines: list[str], cur_lines: list[str], base_scan: dict, cur_scan: dict) -> dict:
		changed_code: set[int] = set()
		added_issue: set[int] = set()
		del_anchors: set[int] = set()
		for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base_lines, cur_lines).get_opcodes():
			if 'equal' == tag:
				continue
			for ln in range(j1 + 1, j2 + 1):
				if ln in cur_scan['code_lines']:
					changed_code.add(ln)
				if ln in cur_scan['issue_lines']:
					added_issue.add(ln)
			if tag in ('delete', 'replace') and any((bl in base_scan['code_lines'] for bl in range(i1 + 1, i2 + 1))):
				del_anchors.add(min(max(1, j1 + 1), max(1, len(cur_lines))))
		return {'added_issue': added_issue, 'changed_code': changed_code, 'del_anchors': del_anchors}
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :meth:`IssueCommentChecker.__check_new_symbols()`
	@staticmethod
	def __select_new_symbol_defs(cur_ast: dict, base_ast: dict | None, changed_code: set[int]) -> list[tuple[str, int, int, str]]:
		base_syms = base_ast['symbols'] if None is not base_ast else {}
		added: list[tuple[str, int, int, str]] = []
		for qname, defs in cur_ast['symbols'].items():
			base_cnt = len(base_syms.get(qname, ()))
			if 0 == base_cnt:
				picked = defs
			elif len(defs) > base_cnt:
				hits = [d for d in defs if any((d[0] <= c <= d[1] for c in changed_code))]
				picked = hits or defs[base_cnt:]
			else:
				picked = []
			added.extend(((qname, st, def_ln, kind) for st, def_ln, kind in picked))
		return sorted(added, key=lambda x: x[1])
	# 2026-12-29
	# "Exempt upstream Magento core files from CODE-3 and issue-comment style gates":
	# https://github.com/dmitry-ai/harness/issues/1226
	# @used-by :func:`agent_tools.issue_comment_gate.check_issue_comment_violations()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedIssueCommentCheck.StagedIssueCommentCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentPreToolGate.IssueCommentPreToolGate.__eval_resolved()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentStagedGate.IssueCommentStagedGate.verify()`
	# @used-by tests/121–140/126.py::T126::t5
	# @used-by tests/1–20/3.py::T3::t1
	# @used-by tests/1–20/3.py::T3::t10
	# @used-by tests/1–20/3.py::T3::t11
	# @used-by tests/1–20/3.py::T3::t2
	# @used-by tests/1–20/3.py::T3::t3
	# @used-by tests/1–20/3.py::T3::t8
	# @used-by tests/1–20/3.py::T3::t9
	# @used-by tests/61–80/72.py::T72::t1
	# @used-by tests/81–100/83.py::T83::t1
	def check(self, *, allow_hunk_author: bool=False) -> list[str]:
		suffix = df_path_suffix(self.__path)
		errs: list[str] = []
		if suffix in IssueCommentScanner.SUPPORTED_SUFFIXES:
			rel_label = self.__path.as_posix()
			cur_lines = self.__source.splitlines()
			cur_scan = IssueCommentScanner(cur_lines, suffix).scan()
			base_lines = self.__baseline_source.splitlines() if None is not self.__baseline_source else None
			base_scan = IssueCommentScanner(base_lines, suffix).scan() if None is not base_lines else None
			if not allow_hunk_author:
				errs.extend(IssueCommentChecker.__check_author_headers(rel_label, cur_scan, base_scan))
			# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
			# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
			has_syms = suffix in IssueCommentScanner.SYMBOL_SUFFIXES
			cur_ast = IssueCommentScanner.build_symbol_info(rel_label, self.__source, suffix) if has_syms else {'class_methods': {}, 'func_header_end': {}, 'spans': {}, 'symbols': {}}
			diff_info = IssueCommentChecker.__compute_diff(base_lines, cur_lines, base_scan, cur_scan)
			if has_syms and self.__require_new_symbol:
				base_ast = IssueCommentScanner.build_symbol_info(rel_label, self.__baseline_source, suffix) if None is not self.__baseline_source else None
				errs.extend(IssueCommentChecker.__check_new_symbols(rel_label, cur_scan, cur_ast, base_ast, diff_info))
			if None is not diff_info and None is not base_lines and None is not base_scan:
				errs.extend(IssueCommentChecker.__check_diff_issue_lines(rel_label, self.__source, base_lines, cur_lines, base_scan, cur_scan, cur_ast, suffix, diff_info))
		return errs

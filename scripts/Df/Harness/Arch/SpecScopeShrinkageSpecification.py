# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import ast
import hashlib
import json
# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
class SpecScopeShrinkageSpecification:
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__check_zero_ast_diff()`
	@classmethod
	def __all_flagged_unchanged(cls, repo: Path, flagged: Sequence[str], base_texts: Mapping[str, str | None] | None, r1_digests: Mapping[str, Any]) -> bool:
		return all((cls.__is_flagged_unchanged(repo, rel, base_texts, r1_digests) for rel in flagged))
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.extract_section_items()`
	@classmethod
	def __append_section_line(cls, target: list[str], stripped: str, in_item: bool) -> bool:
		if (not stripped) or stripped.startswith('<!--'):
			r = False
		elif None is not (item := cls.__list_item_text(stripped)):
			target.append(' '.join(item.lower().split()))
			r = True
		elif in_item and target:
			target[-1] = ' '.join(f'{target[-1]} {stripped.lower()}'.split())
			r = True
		else:
			target.append(' '.join(stripped.lower().split()))
			r = True
		return r
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__check_zero_ast_diff()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__has_other_exec_remediation()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_verified_open_child()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.capture_round1_baseline()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.evaluate_round2()`
	@staticmethod
	def __as_map(value: Any) -> Mapping[str, Any]:
		return value if isinstance(value, Mapping) else {}
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__check_spec_shrinkage()`
	@classmethod
	def __check_section_shrinkage(cls, label: str, r1_items: Sequence[str], cur_items: Sequence[str]) -> str | None:
		r: str | None = None
		if r1_items:
			dropped = [it for it in r1_items if not cls.__item_retained(it, cur_items)]
			if len(cur_items) < len(r1_items) or dropped:
				r = f'SPEC_SCOPE_SHRINKAGE: Round 2 {label} shrank from {len(r1_items)} to {len(cur_items)} item(s) (unmatched: {len(dropped)}) without scoped_boundary_ruling or open child issue waiver'
		return r
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.evaluate_round2()`
	@classmethod
	def __check_spec_shrinkage(cls, spec_text: str | None, ledger_entry: Mapping[str, Any]) -> list[str]:
		r1_p = [str(x).strip() for x in (ledger_entry.get('round1_problem_items') or ()) if str(x).strip()]
		r1_a = [str(x).strip() for x in (ledger_entry.get('round1_acceptance_items') or ()) if str(x).strip()]
		errs: list[str] = []
		if r1_p or r1_a:
			cur_p, cur_a = cls.extract_section_items(spec_text)
			for label, base_it, cur_it in (('Problem', r1_p, cur_p), ('Acceptance Criteria', r1_a, cur_a)):
				if None is not (err := cls.__check_section_shrinkage(label, base_it, cur_it)):
					errs.append(err)
		return errs
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.evaluate_round2()`
	@classmethod
	def __check_zero_ast_diff(cls, ledger_entry: Mapping[str, Any], context: Mapping[str, Any]) -> list[str]:
		repo_v = context.get('repo')
		flagged = cls.__norm_py_paths(ledger_entry.get('round1_flagged_modules') or ())
		r: list[str] = []
		if flagged and None is not repo_v:
			repo = Path(repo_v).resolve()
			raw_bt = context.get('base_texts')
			base_texts = raw_bt if isinstance(raw_bt, Mapping) else None
			r1_digests = cls.__as_map(ledger_entry.get('round1_flagged_ast_digests'))
			if cls.__all_flagged_unchanged(repo, flagged, base_texts, r1_digests):
				other_py = sorted(set(cls.__norm_py_paths(list(cls.__as_map(context.get('modules'))))) - set(flagged))
				if not cls.__has_other_exec_remediation(repo, other_py, context, ledger_entry):
					r = [f"ZERO_AST_REMEDIATION_DIFF: Round 2 code_diff leaves Round 1 flagged module(s) AST-unchanged ({', '.join(flagged)}) without helper remediation or scope waiver"]
		return r
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__has_scope_waiver()`
	@classmethod
	def __extract_issue_refs(cls, items: Sequence[Any]) -> list[tuple[str, int]]:
		found: list[tuple[str, int]] = []
		seen: set[tuple[str, int]] = set()
		for item in items:
			txt = ' '.join((str(item.get(k) or '') for k in ('action', 'change', 'summary'))) if isinstance(item, Mapping) else str(item or '')
			for ref in cls.__scan_issue_urls(txt):
				if ref not in seen:
					seen.add(ref)
					found.append(ref)
		return found
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.extract_section_items()`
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
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__check_zero_ast_diff()`
	@classmethod
	def __has_other_exec_remediation(cls, repo: Path, other_py: Sequence[str], context: Mapping[str, Any], ledger_entry: Mapping[str, Any]) -> bool:
		raw_bt = context.get('base_texts')
		base_texts = raw_bt if isinstance(raw_bt, Mapping) else None
		mods = cls.__as_map(context.get('modules'))
		r1_digs = cls.__as_map(ledger_entry.get('round1_module_ast_digests'))
		r1_hashes = cls.__as_map(ledger_entry.get('round1_module_hashes'))
		return any((cls.__is_other_exec_changed(repo, rel, base_texts, (cls.__as_map(mods.get(rel)).get('sha256'), r1_digs.get(rel), r1_hashes.get(rel))) for rel in other_py))
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.evaluate_round2()`
	@classmethod
	def __has_scope_waiver(cls, ledger_entry: Mapping[str, Any], root: Path | None, repo: Path | None=None) -> bool:
		ruling = ledger_entry.get('scoped_boundary_ruling')
		if isinstance(ruling, Mapping) and bool(ruling):
			r = True
		elif None is root:
			r = False
		else:
			cur_ref = cls.__parse_issue_url(ledger_entry.get('issue_url'))
			refs = cls.__extract_issue_refs(ledger_entry.get('remediation_log') or ())
			repo_p = Path(repo).resolve() if None is not repo else None
			r = any((cls.__is_verified_open_child(Path(root), ref, cur_ref, repo_p) for ref in refs))
		return r
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.extract_section_items()`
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
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.stripped_ast_digest()`
	@staticmethod
	def __is_docstring_expr(stmt: ast.stmt) -> bool:
		return isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str)
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__all_flagged_unchanged()`
	@classmethod
	def __is_flagged_unchanged(cls, repo: Path, rel: str, base_texts: Mapping[str, str | None] | None, r1_digests: Mapping[str, Any]) -> bool:
		cur_src = cls.__read_file_text(repo, rel)
		cur_dg = cls.stripped_ast_digest(cur_src)
		if bool(r1_digests.get(rel)) and None is not cur_dg and cur_dg == str(r1_digests[rel]):
			r = True
		elif None is not base_texts and rel in base_texts:
			r = cls.__matches_base_ast(cur_src, cur_dg, base_texts[rel])
		else:
			r = False
		return r
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__has_other_exec_remediation()`
	@classmethod
	def __is_other_exec_changed(cls, repo: Path, rel: str, base_texts: Mapping[str, str | None] | None, r1_meta: tuple[Any, Any, Any]) -> bool:
		cur_dg = cls.stripped_ast_digest(cls.__read_file_text(repo, rel))
		cur_sha, r1_dg, r1_hash = r1_meta
		if None is cur_dg:
			r = False
		elif None is not base_texts and rel in base_texts and cur_dg == cls.stripped_ast_digest(base_texts[rel]):
			r = False
		elif r1_dg:
			r = cur_dg != str(r1_dg)
		else:
			r = None is r1_hash or cur_sha != r1_hash
		return r
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__has_scope_waiver()`
	@classmethod
	def __is_verified_open_child(cls, root: Path, ref: tuple[str, int], cur_ref: tuple[str, int] | None, repo: Path | None=None) -> bool:
		r = False
		if None is not cur_ref and ref[0].lower() == cur_ref[0].lower() and ref[1] != cur_ref[1]:
			p_num = cls.__open_child_parent(cls.__read_issue_ev(root, ref[0], ref[1], repo))
			if None is not p_num:
				cur_p = cls.__positive_int(cls.__as_map(cls.__read_issue_ev(root, cur_ref[0], cur_ref[1], repo)).get('parent_number'))
				r = p_num == cur_ref[1] or (None is not cur_p and p_num == cur_p)
		return r
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__check_section_shrinkage()`
	@classmethod
	def __item_retained(cls, base_item: str, cur_items: Sequence[str]) -> bool:
		b_toks = cls.__tokens(base_item)
		r = False
		for cur in cur_items:
			if base_item in cur or (b_toks and len(b_toks & cls.__tokens(cur)) * 2 >= len(b_toks)):
				r = True
				break
		return r
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__append_section_line()`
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
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_flagged_unchanged()`
	@classmethod
	def __matches_base_ast(cls, cur_src: str | None, cur_dg: str | None, base_src: str | None) -> bool:
		return (None is cur_src and None is base_src) or (None is not cur_dg and cur_dg == cls.stripped_ast_digest(base_src))
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__check_zero_ast_diff()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.capture_round1_baseline()`
	@staticmethod
	def __norm_py_paths(items: Sequence[Any]) -> list[str]:
		return sorted({norm for x in items if (norm := str(x or '').strip().replace('\\', '/').lstrip('./')).endswith('.py')})
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_verified_open_child()`
	@classmethod
	def __open_child_parent(cls, iss: Mapping[str, Any] | None) -> int | None:
		ok_open = isinstance(iss, Mapping) and 'open' == str(iss.get('state') or '').strip().lower()
		return cls.__positive_int(iss.get('parent_number')) if ok_open else None
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__read_issue_ev()`
	@staticmethod
	def __parse_issue_json(path: Path) -> dict[str, Any] | None:
		try:
			raw = json.loads(path.read_text(encoding='utf-8', errors='replace'))
		except (OSError, ValueError):
			raw = None
		iss = raw.get('issue') if isinstance(raw, dict) and isinstance(raw.get('issue'), dict) else raw
		return iss if isinstance(iss, dict) and any((k in iss for k in ('issue_number', 'number', 'state'))) else None
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__has_scope_waiver()`
	@classmethod
	def __parse_issue_url(cls, url: str | None) -> tuple[str, int] | None:
		refs = cls.__scan_issue_urls(str(url or ''))
		return refs[0] if refs else None
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_verified_open_child()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__open_child_parent()`
	@staticmethod
	def __positive_int(val: Any) -> int | None:
		return val if int is type(val) and 0 < val else None
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_flagged_unchanged()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_other_exec_changed()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.capture_round1_baseline()`
	@staticmethod
	def __read_file_text(repo: Path, rel: str) -> str | None:
		fp = repo / rel
		return fp.read_text(encoding='utf-8', errors='replace') if fp.is_file() else None
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_verified_open_child()`
	@classmethod
	def __read_issue_ev(cls, root: Path, slug: str, num: int, repo: Path | None=None) -> dict[str, Any] | None:
		safe, fname = (slug.replace('/', '__'), f'issue-{num}.json')
		base = Path(root)
		direct = (base / '_/\ua616/KB/Evidence/GitHub' / safe / fname, base / '\ua616/KB/Evidence/GitHub' / safe / fname)
		r = next((iss for p in direct if p.is_file() and None is not (iss := cls.__parse_issue_json(p))), None)
		if None is r:
			from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
			cands = (repo,) if None is not repo else ()
			r = next((iss for p in EvidenceWorkspace.evidence_issue_files(base, slug, fname, cands) if None is not (iss := cls.__parse_issue_json(p))), None)
		return r
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__extract_issue_refs()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__parse_issue_url()`
	@staticmethod
	def __scan_issue_urls(text: str) -> list[tuple[str, int]]:
		prefix = 'https://github.com/'
		out: list[tuple[str, int]] = []
		pos = 0
		while -1 != (idx := text.find(prefix, pos)):
			pos = idx + len(prefix)
			tail = text[pos:].split(None, 1)[0].rstrip('.,);:]>"\'')
			parts = tail.split('/')
			if 4 <= len(parts) and 'issues' == parts[2] and parts[3].isdigit():
				out.append((f'{parts[0]}/{parts[1]}', int(parts[3])))
		return out
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__item_retained()`
	@staticmethod
	def __tokens(text: str) -> set[str]:
		cleaned = ''.join((ch if ch.isalnum() or '_' == ch else ' ' for ch in text.lower()))
		return {tok for tok in cleaned.split() if tok}
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`Df.Harness.Arch.ConvergenceMetricsEvaluator.ConvergenceMetricsEvaluator.update_cycle_baseline()`
	@classmethod
	def capture_round1_baseline(cls, pkg: Mapping[str, Any], flagged_modules: Sequence[str]) -> dict[str, Any]:
		probs, acs = cls.extract_section_items(pkg.get('spec_text'))
		mod_digs, flag_digs = ({}, {})
		repo_v = pkg.get('target_repo')
		if repo_v:
			repo = Path(str(repo_v)).resolve()
			flagged_set = set(cls.__norm_py_paths(flagged_modules))
			for rel in cls.__norm_py_paths([*cls.__as_map(pkg.get('module_hashes')), *flagged_set]):
				if None is not (dg := cls.stripped_ast_digest(cls.__read_file_text(repo, rel))):
					mod_digs[rel] = dg
					if rel in flagged_set:
						flag_digs[rel] = dg
		return {'round1_acceptance_items': acs, 'round1_flagged_ast_digests': flag_digs, 'round1_module_ast_digests': mod_digs, 'round1_problem_items': probs}
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.prepare_artifacts()`
	# @used-by tests/61–80/70.py::T70::t11
	# @used-by tests/61–80/70.py::T70::t12
	# @used-by tests/61–80/70.py::T70::t4
	# @used-by tests/61–80/70.py::T70::t5
	# @used-by tests/61–80/70.py::T70::t6
	@classmethod
	def evaluate_round2(cls, kind: str, spec_text: str | None, ledger_entry: Mapping[str, Any] | None, context: Mapping[str, Any] | None=None) -> list[str]:
		entry = cls.__as_map(ledger_entry)
		ctx = cls.__as_map(context)
		errs: list[str] = []
		if 1 <= int(entry.get('total_rounds') or 0) and (not cls.__has_scope_waiver(entry, ctx.get('root'), ctx.get('repo'))):
			if kind in ('code_diff', 'design') and None is not spec_text:
				errs.extend(cls.__check_spec_shrinkage(spec_text, entry))
			if 'code_diff' == kind:
				errs.extend(cls.__check_zero_ast_diff(entry, ctx))
		return errs
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__check_spec_shrinkage()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.capture_round1_baseline()`
	# @used-by tests/61–80/70.py::T70::_seed_store_round1
	# @used-by tests/61–80/70.py::T70::t1
	# @used-by tests/61–80/70.py::T70::t4
	@classmethod
	def extract_section_items(cls, markdown: str | None) -> tuple[list[str], list[str]]:
		buckets: dict[str, list[str]] = {'ac': [], 'problem': []}
		fence: tuple[str, int] | None = None
		sec: str | None = None
		in_item = False
		for raw in (markdown or '').splitlines():
			s = raw.strip()
			in_fence, fence = cls.__fence_toggle(s, fence)
			if in_fence:
				continue
			is_hdr, h_sec = cls.__heading_section(s)
			if is_hdr:
				sec, in_item = (h_sec, False)
			elif None is not sec:
				in_item = cls.__append_section_line(buckets[sec], s, in_item)
		return (buckets['problem'], buckets['ac'])
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_flagged_unchanged()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_other_exec_changed()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__matches_base_ast()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.capture_round1_baseline()`
	# @used-by tests/61–80/70.py::T70::t12
	# @used-by tests/61–80/70.py::T70::t2
	# @used-by tests/61–80/70.py::T70::t3
	@classmethod
	def stripped_ast_digest(cls, source: str | None) -> str | None:
		r: str | None = None
		if isinstance(source, str):
			try:
				tree = ast.parse(source)
			except SyntaxError:
				tree = None
			if None is not tree:
				for node in ast.walk(tree):
					if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body and cls.__is_docstring_expr(node.body[0]):
						node.body = node.body[1:]
				r = hashlib.sha256(ast.dump(tree, annotate_fields=True, include_attributes=False).encode('utf-8')).hexdigest()
		return r
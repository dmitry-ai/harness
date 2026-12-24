# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Collection, Mapping, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
from Df.Harness.Tdd.WorktreeScope import WorktreeScope
# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class ReceiptEventAdapter:
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	__CODE_EXTS = frozenset({'.go', '.java', '.js', '.jsx', '.php', '.py', '.rb', '.rs', '.ts', '.tsx'})
	__FLAG_WITH_VAL = frozenset({'-c', '-k', '-m', '-o', '-p', '-w', '--basetemp', '--cwd', '--junitxml', '--repo', '--rootdir', '--scope-root', '--timeout', '--workers'})
	__RUNNER_SKIP = frozenset({'bash', 'cd', 'cmd', 'discover', 'git', 'harness.py', 'powershell', 'pwsh', 'py', 'pytest', 'python', 'python.exe', 'python3', 'run-tests', 'set-location', 'sh', 'test-watchdog', 'unittest', 'worktree-land'})
	__SCRIPT_EXTS = frozenset({'.bat', '.cmd', '.js', '.mjs', '.php', '.ps1', '.py', '.rb', '.sh', '.ts'})
	__SHELL_EXES = frozenset({'bash', 'deno', 'php', 'powershell', 'pwsh', 'ruby', 'sh', 'ts-node', 'tsx'})
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__resolve_same_step_anchor()`
	@staticmethod
	def __best_cmd_in_step(cmds: Sequence[tuple[int, dict[str, Any]]], rec: Mapping[str, Any], used_cmds: set[tuple[int, str]]) -> dict[str, Any]:
		kind = str(rec.get('kind') or '')
		scored = [(ReceiptEventAdapter.__score_cmd_match(ev, rec), pos, ev) for pos, ev in cmds]
		pool = [(sc, pos, ev) for sc, pos, ev in scored if (pos, kind) not in used_cmds and 4 <= sc] or scored
		hi = max((sc for sc, _, _ in pool))
		top = [(pos, ev) for sc, pos, ev in pool if sc == hi]
		best_pos, best_ev = next(((pos, ev) for pos, ev in top if (pos, kind) not in used_cmds), top[0])
		used_cmds.add((best_pos, kind))
		return best_ev
	# @used-by :meth:`ReceiptEventAdapter.load_tdd_receipts()`
	@staticmethod
	def __dedup_tdd_receipts(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
		by_rid, out = ({}, [])
		for rec in rows:
			rid = str(rec.get('run_id') or '').strip()
			if not rid:
				out.append(rec)
			elif rid not in by_rid or 'watchdog' == by_rid[rid].get('runner'):
				by_rid[rid] = rec
		out.extend(by_rid.values())
		out.sort(key=lambda item: str(item.get('started_ts') or item.get('ts') or ''))
		return out
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__matches_receipt_command()`
	@classmethod
	def __ev_matches_target(cls, ev_toks: set[str], ev_names: set[str], t: str) -> bool:
		base, _, node = t.partition('::')
		is_file = Path(base).suffix in cls.__CODE_EXTS
		return t in ev_toks or any((et.endswith('/' + t) for et in ev_toks)) or (is_file and (Path(base).name in ev_names if not node else any((Path(et.partition('::')[0]).name == Path(base).name and et.partition('::')[2] == node for et in ev_toks))))
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__matches_receipt_command()`
	@classmethod
	def __extract_explicit_targets(cls, raw_toks: Sequence[str]) -> list[str]:
		tgts, skip_next = ([], False)
		for raw_t in raw_toks:
			t = raw_t.strip('"\'`,;()').replace('\\', '/').lower()
			if skip_next:
				skip_next = False
			elif t in cls.__FLAG_WITH_VAL:
				skip_next = True
			elif cls.__is_explicit_test_target(t):
				tgts.append(t)
		return tgts
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__wrapper_targets()`
	@classmethod
	def __inv_wrapper_target(cls, inv: Any) -> str:
		from Df.Harness.Command.CommandParser import CommandParser
		exe = cls.__norm_bare_exe(str(inv.executable or ''))
		if None is not CommandParser.classify_invocation(inv):
			cand = ''
		elif inv.is_python:
			cand = Path(inv.python_target.replace('\\', '/')).name.lower() if 'script' == inv.python_target_kind and inv.python_target else ''
		elif exe in cls.__SHELL_EXES:
			cand = cls.__shell_script_arg(inv.args)
		else:
			cand = exe
		return '' if (not cand) or cand in cls.__RUNNER_SKIP or 'build.ps1' == cand or cls.__is_std_runner(cand) else cand
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__extract_explicit_targets()`
	@classmethod
	def __is_explicit_test_target(cls, t: str) -> bool:
		base = t.partition('::')[0]
		return bool(t) and (not t.startswith('-')) and Path(base).name not in cls.__RUNNER_SKIP and (Path(base).suffix in cls.__CODE_EXTS or ('.' in t and '/' not in t and 'test' in t.rsplit('.', 1)[-1]))
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__score_cmd_match()`
	@staticmethod
	def __is_non_test_tool(ev: Mapping[str, Any], invs: Sequence[Any], t_info: Mapping[str, Any]) -> bool:
		from Df.Harness.Command.CommandParser import CommandParser
		return (not t_info.get('is_test_cmd')) and (bool(ev.get('is_git_commit')) or any(('git' == inv.executable or 'harness' == (CommandParser.classify_invocation(inv) or ('', ''))[0] for inv in invs)))
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__inv_wrapper_target()`
	@staticmethod
	@lru_cache(maxsize=256)
	def __is_std_runner(exe: str) -> bool:
		from Df.Harness.Tdd.CommandInspector import CommandInspector
		return ('.' not in exe) and any((CommandInspector(f'{exe} {sub}').classify_test_command().get('is_test_cmd') for sub in ('test', 'run', '--test')))
	# @used-by :meth:`ReceiptEventAdapter.merge_issue_first_events()`
	@staticmethod
	def __issue_action_key(ev: Mapping[str, Any]) -> tuple[str, str, int | None, str]:
		num = ev.get('number')
		return (str(ev.get('action') or '').strip().lower(), str(ev.get('repo') or '').strip().lower(), int(num) if isinstance(num, int) and (not isinstance(num, bool)) else None, str(ev.get('state') or '').strip().lower())
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__score_test_bonuses()`
	@classmethod
	def __matches_receipt_command(cls, invs: Sequence[Any], rec: Mapping[str, Any]) -> bool:
		raw_toks = [str(a or '').strip() for a in (rec.get('argv') or ())[1:]] or [a for iv in cls.__parse_invs(str(rec.get('command_text') or '')) for a in (iv.python_target, *iv.args) if a]
		tgts = cls.__extract_explicit_targets(raw_toks)
		ev_toks = {str(tok).replace('\\', '/').lower() for iv in invs for tok in (iv.python_target, *iv.args) if tok}
		ev_names = {Path(et.partition('::')[0]).name for et in ev_toks}
		return bool(tgts) and all((cls.__ev_matches_target(ev_toks, ev_names, t) for t in tgts))
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__inv_wrapper_target()`
	@staticmethod
	def __norm_bare_exe(raw: str) -> str:
		base = raw.lower()
		return next((base[:-len(s)] for s in ('.bat', '.cmd', '.exe', '.phar') if base.endswith(s)), base)
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__matches_receipt_command()`
	# @used-by :meth:`ReceiptEventAdapter.__score_cmd_match()`
	@staticmethod
	def __parse_invs(cmd: str) -> tuple[Any, ...]:
		from Df.Harness.Command.CommandParser import CommandParser
		return tuple(CommandParser.parse_all(cmd)) if cmd.strip() else ()
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__resolve_subagent_step()`
	# @used-by :meth:`ReceiptEventAdapter.__resolve_tdd_step()`
	@classmethod
	def __pick_tied_step(cls, earlier: list[tuple[int, float]], rec: Mapping[str, Any], merged: Sequence[dict[str, Any]], used_counts: dict[tuple[float, tuple[int, ...]], int], *, self_actor_id: str | None=None) -> int:
		max_ts, tied = (earlier[-1][1], [st for st, ts in earlier if ts == earlier[-1][1]])
		if 1 == len(tied):
			r = tied[0]
		else:
			scores = {st: cls.__score_step_match(st, rec, merged, self_actor_id=self_actor_id) for st in tied}
			pool = tuple((st for st in tied if scores[st] == max(scores.values())))
			used = used_counts.get((max_ts, pool), 0)
			r = pool[min(used, len(pool) - 1)]
			used_counts[(max_ts, pool)] = used + 1
		return r
	# @used-by :meth:`ReceiptEventAdapter.merge_issue_first_events()`
	@staticmethod
	def __project_issue_receipt(rec: Mapping[str, Any], step: int, sub_step: int | None=None) -> dict[str, Any] | None:
		act, repo, num = (str(rec.get('action') or '').strip().lower(), str(rec.get('repo') or '').strip(), rec.get('number'))
		r: dict[str, Any] | None = None
		if act and repo and isinstance(num, int) and (not isinstance(num, bool)) and 0 == int(rec.get('exit_code', 0)):
			actor, is_sub = ReceiptEventAdapter.receipt_actor(rec)
			r = {'kind': 'issue_action', 'step': int(step), 'action': act, 'repo': repo, 'number': int(num), 'url': str(rec.get('url') or f'https://github.com/{repo}/issues/{int(num)}'), 'state': rec.get('state'), 'from_receipt': True, **({'parent_number': int(pnum)} if isinstance((pnum := rec.get('parent_number')), int) and (not isinstance(pnum, bool)) else {}), **({'sub_step': int(sub_step)} if None is not sub_step else {}), **({'subagent_id': actor} if is_sub else {})}
		return r
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.merge_tdd_events()`
	@classmethod
	def __project_tdd_receipt(cls, rec: Mapping[str, Any], step: int, sub_step: int, *, merged: Sequence[dict[str, Any]], used_cmds: set[tuple[int, str]], self_actor_id: str | None=None) -> dict[str, Any] | None:
		kind, (actor, is_sub), r = (str(rec.get('kind') or ''), cls.receipt_actor(rec, self_actor_id=self_actor_id), None)
		if kind in ('test_run', 'worktree_land'):
			is_conc, conc_sub = cls.__resolve_same_step_anchor(step, actor, is_sub, rec, merged, used_cmds)
			r = {**(cls.__project_worktree_land if 'worktree_land' == kind else cls.__project_test_run)(rec, step, sub_step, same_step_concurrent=is_conc, concurrent_sub_step=conc_sub), **({'subagent_id': actor} if is_sub else {})}
		return r
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__project_tdd_receipt()`
	@staticmethod
	def __project_test_run(rec: Mapping[str, Any], step: int, sub_step: int, *, same_step_concurrent: bool=False, concurrent_sub_step: int=0) -> dict[str, Any]:
		rc, passed, failed = (int(rec.get('exit_code', 1)), rec.get('passed'), rec.get('failed'))
		if isinstance(passed, int) or isinstance(failed, int):
			is_pass, is_fail = ((0 == rc) and (0 == int(failed or 0)) and (0 < int(passed or 0) or None is passed), (0 != rc) and (5 != rc) and (0 < int(failed or 0) or 0 == int(passed or 0)))
		else:
			is_pass, is_fail = ((0 == rc) and (not bool(rec.get('timed_out'))), (0 != rc) and (5 != rc))
		is_full, targets = (bool(rec.get('is_full_suite')), [str(t) for t in (rec.get('targets') or ()) if str(t).strip()])
		cmd_s = str(rec.get('command_text') or ' '.join((str(a) for a in (rec.get('argv') or ()))) or str(rec.get('runner') or 'test'))
		return {'cmd': cmd_s, 'commit_scope': None, 'cwd': ReceiptEventAdapter.__resolve_receipt_cwd(rec, targets), 'from_receipt': True, 'is_git_commit': False, 'kind': 'command', 'outcome': {'exit_code': rc, 'has_fail_log': is_fail, 'is_failure': is_fail, 'is_pass': is_pass, 'status': 'pass' if is_pass else ('fail' if is_fail else 'unknown')}, 'same_step_concurrent': same_step_concurrent, 'step': int(step), 'sub_step': int(concurrent_sub_step) if same_step_concurrent else int(sub_step), 'test_info': {'has_ordinary_test': True, 'has_worktree_land': False, 'is_full_suite': is_full, 'is_test_cmd': True, 'ordinary_full_suite': is_full, 'rigged_failure': False, 'target_paths': targets, 'worktree_land_only': False}}
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :meth:`ReceiptEventAdapter.__project_tdd_receipt()`
	@staticmethod
	def __project_worktree_land(rec: Mapping[str, Any], step: int, sub_step: int, *, same_step_concurrent: bool=False, concurrent_sub_step: int=0) -> dict[str, Any]:
		ok = bool(rec.get('ok')) and 0 == int(rec.get('exit_code', 0)) and OutcomeParser.is_valid_land_selection(rec.get('selection_mode'), rec.get('impact_proof_sha256'))
		main_r, wt_p = (str(rec.get('main_repo') or ''), str(rec.get('worktree_path') or ''))
		return {'cmd': f'harness.py worktree-land {wt_p or main_r}', 'commit_scope': None, 'cwd': main_r or wt_p, 'from_receipt': True, 'is_git_commit': False, 'kind': 'command', 'outcome': {'exit_code': 0 if ok else 1, 'has_fail_log': not ok, 'is_failure': not ok, 'is_pass': ok, 'status': 'pass' if ok else 'fail', 'worktree_land_failed': not ok, 'worktree_land_full_green': ok, 'worktree_land_main_repo': main_r or None}, 'same_step_concurrent': same_step_concurrent, 'step': int(step), 'sub_step': int(concurrent_sub_step) if same_step_concurrent else int(sub_step), 'test_info': {'has_ordinary_test': False, 'has_worktree_land': True, 'is_full_suite': ok, 'is_test_cmd': True, 'ordinary_full_suite': False, 'rigged_failure': False, 'target_paths': [t for t in (wt_p, main_r) if t], 'worktree_land_only': True}}
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__score_test_bonuses()`
	@staticmethod
	def __receipt_runner_tokens(rec: Mapping[str, Any]) -> set[str]:
		runner = str(rec.get('runner') or '').strip().lower()
		toks = {runner} if runner and 'watchdog' != runner else set()
		toks.update((a_name for raw_a in (rec.get('argv') or ())[:4] if (a_name := Path(str(raw_a or '').strip()).name.lower()) in ('pytest', 'run-tests', 'test-watchdog', 'unittest', 'worktree-land')))
		return toks
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__score_targets_and_rc()`
	@staticmethod
	def __receipt_target_stems(rec: Mapping[str, Any]) -> set[str]:
		return {stem for tgt in (*(rec.get('targets') or ()), rec.get('worktree_path')) if 2 < len((stem := Path(str(tgt or '')).stem.lower()))}
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__project_test_run()`
	@staticmethod
	def __resolve_receipt_cwd(rec: Mapping[str, Any], targets: Sequence[str]) -> str:
		cwd_s = str(rec.get('scope_root') or '')
		if None is WorktreeScope.extract_worktree_scope_id(cwd_s):
			toks = (str(t or '').strip() for t in (*(rec.get('argv') or ()), *(rec.get('orig_argv') or ()), *targets))
			wt_root = next((w for s in toks if s and (not WorktreeScope.is_runner_script(s)) and None is not (w := WorktreeScope.extract_worktree_root(s, cwd=cwd_s or None))), None)
			if None is not wt_root:
				cwd_s = str(wt_root)
		return cwd_s
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__project_tdd_receipt()`
	@classmethod
	def __resolve_same_step_anchor(cls, step: int, actor: str, is_sub: bool, rec: Mapping[str, Any], merged: Sequence[dict[str, Any]], used_cmds: set[tuple[int, str]]) -> tuple[bool, int]:
		w_subs = [cls.__sub_int(ev) for ev in merged if 'file_write' == ev.get('kind') and step == int(ev.get('step', 0)) and cls.same_actor(ev, actor, is_sub)]
		cmds = [(pos, ev) for pos, ev in enumerate(merged) if 'command' == ev.get('kind') and (not ev.get('from_receipt')) and step == int(ev.get('step', 0)) and cls.same_actor(ev, actor, is_sub)] if w_subs else []
		return (False, 0) if not w_subs else ((True, cls.__sub_int(cls.__best_cmd_in_step(cmds, rec, used_cmds))) if cmds else (True, min(w_subs)))
	# @used-by :meth:`ReceiptEventAdapter.merge_issue_first_events()`
	@staticmethod
	def __resolve_step_for_receipt(rec_ts: float | None, step_ts_pairs: list[tuple[int, float]], default_step: int) -> int:
		earlier = [st for st, ts in step_ts_pairs if ts <= rec_ts] if None is not rec_ts and step_ts_pairs else None
		return default_step if None is earlier else (earlier[-1] if earlier else max(0, step_ts_pairs[0][0] - 1))
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__resolve_tdd_step()`
	@classmethod
	def __resolve_subagent_step(cls, actor: str, rec: Mapping[str, Any], ts_pairs: list[tuple[int, float]], merged: Sequence[dict[str, Any]], used_counts: dict[tuple[float, tuple[int, ...]], int], *, self_actor_id: str | None=None) -> int | None:
		sub_steps = sorted({int(ev.get('step', 0)) for ev in merged if (not ev.get('from_receipt')) and cls.same_actor(ev, actor, True)})
		if 2 > len(sub_steps):
			r = sub_steps[0] if sub_steps else None
		else:
			cands = sorted({int(ev.get('step', 0)) for ev in merged if 'command' == ev.get('kind') and (not ev.get('from_receipt')) and cls.same_actor(ev, actor, True)}) or sub_steps
			rec_ts = ExecutionReceiptRepository.parse_iso_ts(rec.get('started_ts')) or ExecutionReceiptRepository.parse_iso_ts(rec.get('ts'))
			earlier = [(st, ts) for st, ts in ts_pairs if st in cands and None is not rec_ts and ts <= rec_ts]
			r = cls.__pick_tied_step(earlier, rec, merged, used_counts, self_actor_id=self_actor_id) if earlier else max(cands, key=lambda st: cls.__score_step_match(st, rec, merged, self_actor_id=self_actor_id))
		return r
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.merge_tdd_events()`
	@classmethod
	def __resolve_tdd_step(cls, rec: Mapping[str, Any], cmd_pairs: list[tuple[int, float]], non_wo_pairs: list[tuple[int, float]], sub_pairs: list[tuple[int, float]], ts_pairs: list[tuple[int, float]], default_step: int, merged: Sequence[dict[str, Any]], used_counts: dict[tuple[float, tuple[int, ...]], int], *, self_actor_id: str | None=None) -> int:
		actor, is_sub = cls.receipt_actor(rec, self_actor_id=self_actor_id)
		if is_sub and None is not (sub_st := cls.__resolve_subagent_step(actor, rec, ts_pairs, merged, used_counts, self_actor_id=self_actor_id)):
			r = sub_st
		else:
			eff_pairs = sub_pairs if is_sub else (non_wo_pairs if 'opencode' == str(rec.get('platform') or '').strip().lower() and 'worktree_land' != str(rec.get('kind') or '') else cmd_pairs)
			rec_ts = ExecutionReceiptRepository.parse_iso_ts(rec.get('started_ts')) or ExecutionReceiptRepository.parse_iso_ts(rec.get('ts'))
			if None is rec_ts or (not eff_pairs):
				r = default_step
			else:
				earlier = [(st, ts) for st, ts in eff_pairs if ts <= rec_ts]
				r = cls.__pick_tied_step(earlier, rec, merged, used_counts, self_actor_id=self_actor_id) if earlier else max(0, eff_pairs[0][0] - 1)
		return r
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__score_cmd_match()`
	@staticmethod
	def __score_cmd_kind(t_info: Mapping[str, Any], is_land_rec: bool, rec_full: bool, is_non_test: bool) -> int:
		if is_land_rec:
			r = 8 if t_info.get('has_worktree_land') else -4
		elif t_info.get('worktree_land_only'):
			r = 4 if rec_full else -2
		else:
			r = 4 if t_info.get('is_test_cmd') else (-6 if is_non_test else 1)
		return r
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__best_cmd_in_step()`
	# @used-by :meth:`ReceiptEventAdapter.__score_step_match()`
	@classmethod
	def __score_cmd_match(cls, ev: Mapping[str, Any], rec: Mapping[str, Any]) -> int:
		t_info, cmd_s = (ev.get('test_info') or {}, str(ev.get('cmd') or ''))
		cmd_low, invs = (cmd_s.lower(), cls.__parse_invs(cmd_s))
		is_land_rec, rec_full = ('worktree_land' == str(rec.get('kind') or ''), bool(rec.get('is_full_suite')))
		is_non_test = cls.__is_non_test_tool(ev, invs, t_info)
		outer_w = set() if is_land_rec else cls.__wrapper_targets(cls.__parse_invs(str(rec.get('command_text') or '')))
		if outer_w:
			score = 20 if cls.__wrapper_targets(invs) & outer_w else (-6 if is_non_test else 1)
		else:
			score = cls.__score_cmd_kind(t_info, is_land_rec, rec_full, is_non_test) + cls.__score_test_bonuses(invs, rec, cmd_low, t_info, is_land_rec, rec_full)
		return score + cls.__score_targets_and_rc(ev, rec, cmd_low, t_info, check_stems=(not outer_w) and bool(t_info.get('is_test_cmd')) and (is_land_rec or (not rec_full)))
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__pick_tied_step()`
	# @used-by :meth:`ReceiptEventAdapter.__resolve_subagent_step()`
	@classmethod
	def __score_step_match(cls, step: int, rec: Mapping[str, Any], merged: Sequence[dict[str, Any]], *, self_actor_id: str | None=None) -> int:
		actor, is_sub = cls.receipt_actor(rec, self_actor_id=self_actor_id)
		cmds = [ev for ev in merged if 'command' == ev.get('kind') and (not ev.get('from_receipt')) and step == int(ev.get('step', 0)) and cls.same_actor(ev, actor, is_sub)]
		return max((cls.__score_cmd_match(ev, rec) for ev in cmds), default=0)
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__score_cmd_match()`
	@classmethod
	def __score_targets_and_rc(cls, ev: Mapping[str, Any], rec: Mapping[str, Any], cmd_low: str, t_info: Mapping[str, Any], *, check_stems: bool=True) -> int:
		stems = cls.__receipt_target_stems(rec) if check_stems else set()
		ev_rc = (ev.get('outcome') or {}).get('exit_code')
		s_delta = (8 if any((s in cmd_low for s in stems)) else (-3 if t_info.get('target_paths') else 0)) if stems else 0
		return s_delta + ((2 if int(ev_rc) == int(rec.get('exit_code', -999)) else -6) if int is type(ev_rc) else 0)
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__score_cmd_match()`
	@classmethod
	def __score_test_bonuses(cls, invs: Sequence[Any], rec: Mapping[str, Any], cmd_low: str, t_info: Mapping[str, Any], is_land_rec: bool, rec_full: bool) -> int:
		r_b = 4 if t_info.get('is_test_cmd') and any((tok in cmd_low for tok in cls.__receipt_runner_tokens(rec))) else 0
		m_b = (10 if cls.__matches_receipt_command(invs, rec) else (6 if bool(t_info.get('is_full_suite')) == rec_full else -10)) if (not is_land_rec) and t_info.get('is_test_cmd') else 0
		return r_b + m_b
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__inv_wrapper_target()`
	@classmethod
	def __shell_script_arg(cls, raw_args: Sequence[Any]) -> str:
		args = tuple((str(a or '').strip() for a in raw_args))
		f_idx = next((i + 1 for i, a in enumerate(args[:-1]) if a.lower() in ('-file', '-f')), None)
		raw_a = args[f_idx] if None is not f_idx else next((a for a in args if a and (not a.startswith('-')) and Path(a.replace('\\', '/')).suffix.lower() in cls.__SCRIPT_EXTS), '')
		return Path(raw_a.replace('\\', '/')).name.lower() if raw_a else ''
	# @used-by :meth:`ReceiptEventAdapter.merge_issue_first_events()`
	# @used-by :meth:`ReceiptEventAdapter.merge_tdd_events()`
	@staticmethod
	def __sorted_step_ts(step_timestamps: Mapping[Any, Any] | None) -> list[tuple[int, float]]:
		pairs = [(int(k), ts) for k, v in (step_timestamps or {}).items() if str(k).lstrip('-').isdigit() and None is not (ts := ExecutionReceiptRepository.parse_iso_ts(v))]
		pairs.sort(key=lambda item: (item[1], item[0]))
		return pairs
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__resolve_same_step_anchor()`
	@staticmethod
	def __sub_int(ev: Mapping[str, Any]) -> int:
		return int(ev['sub_step']) if isinstance(ev.get('sub_step'), int) and (not isinstance(ev.get('sub_step'), bool)) else 0
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`ReceiptEventAdapter.__score_cmd_match()`
	@classmethod
	def __wrapper_targets(cls, invs: Sequence[Any]) -> set[str]:
		return {tgt for inv in invs if (tgt := cls.__inv_wrapper_target(inv))}
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.merge_aux_receipts()`
	# @used-by :meth:`ReceiptEventAdapter.merge_tdd_events()`
	@staticmethod
	def candidate_step_pairs(merged: Sequence[dict[str, Any]], ts_pairs: list[tuple[int, float]], subagent_steps: Collection[int] | None=None) -> tuple[list[tuple[int, float]], list[tuple[int, float]], list[tuple[int, float]]]:
		sub_set = {int(s) for s in (subagent_steps or ())}
		prim_cmds = {int(ev.get('step', 0)) for ev in merged if 'command' == ev.get('kind') and (not ev.get('from_receipt')) and (not ev.get('subagent_id'))}
		write_only = {int(ev.get('step', 0)) for ev in merged if 'file_write' == ev.get('kind') and (not ev.get('subagent_id'))} - prim_cmds - sub_set
		non_wo = [(st, ts) for st, ts in ts_pairs if st not in write_only] or ts_pairs
		cmd_only = [(st, ts) for st, ts in ts_pairs if st in prim_cmds] or non_wo
		sub_only = [(st, ts) for st, ts in ts_pairs if st in sub_set] or non_wo
		return (cmd_only, non_wo, sub_only)
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_issue_first_status()`
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._merge_oc_receipts()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__merge_receipts()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_02_scoped_receipt_cache_reads_jsonl_once_and_invalidates_on_append()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_06_f2_receipt_cache_invalidates_when_backup_file_changes()`
	@staticmethod
	def load_issue_receipts(*, target_path: Path | None=None, turns_dir: Path | None=None, conversation_id: str | None=None, actor_conversation_id: str | None=None, turn_key: str | None=None, start_ts: str | float | None=None, end_ts: str | float | None=None) -> list[dict[str, Any]]:
		return ExecutionReceiptRepository.query(turns_dir=turns_dir, target_path=target_path, kind='issue_action', conversation_id=conversation_id, actor_conversation_id=actor_conversation_id, turn_key=turn_key, start_ts=start_ts, end_ts=end_ts) if conversation_id or actor_conversation_id or turn_key else []
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_tdd_status()`
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._merge_oc_receipts()`
	# @used-by :meth:`Df.Harness.Tdd.EventsExtractor.EventsExtractor.__merge_receipts()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__load_receipts()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__extract_events()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_02_scoped_receipt_cache_reads_jsonl_once_and_invalidates_on_append()`
	# @used-by :meth:`test_tdd_same_step_and_retired_worktree.TddSameStepAndRetiredWorktreeTests.test_05_unmerged_worktree_cleanup_retires_scope_and_replacement_worktree_lands_cleanly()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_03_worktree_cleanup_retires_unmerged_scope_while_merged_land_does_not_retire()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_04_write_only_turn_merges_write_classification_receipts()`
	@classmethod
	def load_tdd_receipts(cls, *, target_path: Path | None=None, turns_dir: Path | None=None, conversation_id: str | None=None, actor_conversation_id: str | None=None, turn_key: str | None=None, start_ts: str | float | None=None, end_ts: str | float | None=None) -> list[dict[str, Any]]:
		# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
		rows = ExecutionReceiptRepository.query(turns_dir=turns_dir, target_path=target_path, kinds=('test_run', 'worktree_cleanup', 'worktree_land', 'write_classification'), conversation_id=conversation_id, actor_conversation_id=actor_conversation_id, turn_key=turn_key, start_ts=start_ts, end_ts=end_ts) if conversation_id or actor_conversation_id or turn_key else []
		q_ids = {s for s in (str(conversation_id or '').strip().lower(), str(actor_conversation_id or '').strip().lower()) if s}
		return [{**rec, '_local_actor': True} if q_ids and str(rec.get('actor_conversation_id') or '').strip().lower() in q_ids and str(rec.get('actor_conversation_id') or '').strip().lower() != str(rec.get('conversation_id') or '').strip().lower() else rec for rec in cls.__dedup_tdd_receipts(rows)]
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_issue_first_status()`
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._merge_oc_receipts()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.__merge_receipts()`
	@classmethod
	def merge_issue_first_events(cls, events: Sequence[dict[str, Any]], receipts: Sequence[Mapping[str, Any]], *, step_timestamps: Mapping[Any, Any] | None=None, has_run_command: bool=True, default_step: int=0) -> list[dict[str, Any]]:
		merged = list(events or ())
		if receipts and has_run_command:
			seen, ts_pairs = ({cls.__issue_action_key(ev) for ev in merged if 'issue_action' == ev.get('kind')}, cls.__sorted_step_ts(step_timestamps))
			for rec in receipts:
				if (key := cls.__issue_action_key(rec)) not in seen and None is not (ev := cls.__project_issue_receipt(rec, cls.__resolve_step_for_receipt(ExecutionReceiptRepository.parse_iso_ts(rec.get('ts')), ts_pairs, default_step))):
					seen.add(key)
					merged.append(ev)
			merged.sort(key=lambda item: (int(item.get('step', 0)), int(item.get('sub_step', -1)), 0 if 'issue_action' == item.get('kind') else 1))
		return merged
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_tdd_status()`
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._merge_oc_receipts()`
	# @used-by :meth:`Df.Harness.Tdd.EventsExtractor.EventsExtractor.__merge_receipts()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__merge_delta_receipts()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__extract_events()`
	# @used-by :meth:`test_arch_m92_wt5_code_worker_role.ArchM92Wt5CodeWorkerRoleTests.test_03_opencode_turn_scanner_and_receipt_adapter_handle_code_worker_cleanly()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_02_receipt_adapter_preserves_subsecond_step_boundary_and_blocks_same_step_race()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_04_same_second_non_test_command_does_not_capture_test_receipt()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_06_f2_f3_f4_wrapper_opencode_subagent_race_and_same_second_tie_break()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_07_r2_opencode_pretool_start_ts_subagent_multirow_and_dirty_tail()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_08_r2_same_second_attribute_matching_without_blind_bijection()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_09_r3_opencode_creation_ts_consumed_cmds_worktree_land_anchor_and_scoring()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_10_r3_target_stem_and_exit_code_contradiction_scoring()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_11_r4_generic_rows_full_suite_targets_and_multi_receipt_land_dirty_tail()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_12_r4_subagent_anchor_step_and_events_extractor_skips_generic_timestamps()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_13_r5_pretool_subagent_spawn_run_tests_argv_and_custom_wrapper_penalty()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_14_r6_local_subagent_actor_nontest_guard_and_watchdog_single_file_promotion()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_15_r7_dir_argv_opencode_primary_subagent_and_custom_wrapper_compat()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_16_r8_command_parser_wrappers_and_receipt_enrichment()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_17_r8_subagent_steps_opencode_isolation_and_child_trace_generic_skip()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_18_r9_standard_runners_compound_wrapper_and_classify_invocation()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_03_worktree_cleanup_retires_unmerged_scope_while_merged_land_does_not_retire()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_05_live_worktree_land_suppresses_cleanup_receipt_and_retire_resets_scope_and_main_repo()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_06_causal_window_1s_ties_denied_write_barriers_and_heuristic_override()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_07_opencode_write_only_cleanup_anchor_mixed_case_subagent_and_skip_lookup()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_09_r2_f1_f2_f3_denied_steal_cleanup_future_and_handoff_turns_dir()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_10_r3_f1_f2_opencode_failed_cleanup_exit_and_unmapped_future_denied()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_11_r5_f1_f2_long_earlier_denied_step_and_write_only_cleanup_fallback()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_12_opencode_denied_write_scanner_and_cleanup_main_repo_fallback()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_06_outcome_parser_and_receipt_adapter_fail_closed_on_impact_proof()`
	@classmethod
	def merge_tdd_events(cls, events: Sequence[dict[str, Any]], receipts: Sequence[Mapping[str, Any]], *, step_timestamps: Mapping[Any, Any] | None=None, has_run_command: bool=True, default_step: int=0, self_actor_id: str | None=None, subagent_steps: Collection[int] | None=None, denied_writes: Any=None) -> list[dict[str, Any]]:
		merged = list(events or ())
		if receipts:
			ts_pairs = cls.__sorted_step_ts(step_timestamps)
			if has_run_command:
				cmd_pairs, non_wo_pairs, sub_pairs = cls.candidate_step_pairs(merged, ts_pairs, subagent_steps)
				used_counts, used_cmds = ({}, set())
				for idx, rec in enumerate((r for r in receipts if r.get('kind') in ('test_run', 'worktree_land'))):
					step = cls.__resolve_tdd_step(rec, cmd_pairs, non_wo_pairs, sub_pairs, ts_pairs, default_step, merged, used_counts, self_actor_id=self_actor_id)
					if None is not (ev := cls.__project_tdd_receipt(rec, step, 900 + idx, merged=merged, used_cmds=used_cmds, self_actor_id=self_actor_id)):
						merged.append(ev)
			# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
			if any((r.get('kind') in ('worktree_cleanup', 'write_classification') for r in receipts)):
				from Df.Harness.Receipt.AuxTddReceiptAdapter import AuxTddReceiptAdapter
				AuxTddReceiptAdapter.merge_aux_receipts(merged, receipts, ts_pairs=ts_pairs, default_step=default_step, self_actor_id=self_actor_id, subagent_steps=subagent_steps, denied_writes=denied_writes)
		return merged
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__merge_write_classifications()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__project_cleanup_receipt()`
	# @used-by :meth:`ReceiptEventAdapter.__project_issue_receipt()`
	# @used-by :meth:`ReceiptEventAdapter.__project_tdd_receipt()`
	# @used-by :meth:`ReceiptEventAdapter.__resolve_tdd_step()`
	# @used-by :meth:`ReceiptEventAdapter.__score_step_match()`
	@staticmethod
	def receipt_actor(rec: Mapping[str, Any], *, self_actor_id: str | None=None) -> tuple[str, bool]:
		actor, prim, self_low = (str(rec.get('actor_conversation_id') or '').strip(), str(rec.get('conversation_id') or '').strip(), str(self_actor_id or '').strip().lower())
		eff = actor or prim
		return (eff, bool(eff) and eff.lower() != self_low) if self_low else (actor, bool(actor and prim and actor.lower() != prim.lower() and (not rec.get('_local_actor'))))
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__match_cleanup_cmd()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__resolve_cleanup_step()`
	# @used-by :meth:`ReceiptEventAdapter.__resolve_same_step_anchor()`
	# @used-by :meth:`ReceiptEventAdapter.__resolve_subagent_step()`
	# @used-by :meth:`ReceiptEventAdapter.__score_step_match()`
	@staticmethod
	def same_actor(ev: Mapping[str, Any], actor: str, is_sub: bool) -> bool:
		ev_sub = str(ev.get('subagent_id') or '').strip().lower()
		return ev_sub == actor.lower() if is_sub else (not ev_sub)
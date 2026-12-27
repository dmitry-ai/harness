# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.lib.worktree import dfh_git_exec, dfh_prepare_worktrees_base_dir
import re
_SAFE_TASK_RE = re.compile(r'[^A-Za-z0-9_.-]+')
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class WorktreeCreator:
	# @used-by :func:`agent_tools.worktree_flow.worktree_begin()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__stage_and_verify()`
	def __init__(self, repo: Path | str, task_id: str, *, base_ref: str='main', worktrees_dir: Path | str | None=None, git_exec_fn=None) -> None:
		self.__repo = Path(repo).resolve()
		self.__task_id = task_id
		self.__base_ref = base_ref
		self.__worktrees_dir = worktrees_dir
		self.__git_exec = git_exec_fn if None is not git_exec_fn else dfh_git_exec
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`WorktreeCreator.__precredit_code_rule()`
	@staticmethod
	def __build_precredit_binding(ptr: dict, turns_dir: Path, tk: str, cid: str) -> dict:
		canon_raw, tp_raw, db_raw = (str(ptr.get('canon_root') or '').strip(), str(ptr.get('t_path') or '').strip(), str(ptr.get('db_path') or '').strip())
		return {'canon_root': Path(canon_raw).resolve() if canon_raw else None, 'db_path': Path(db_raw).resolve() if db_raw else None, 'log_file': Path(tp_raw).resolve() if tp_raw else None, 'native_start_step': ptr.get('native_start_step'), 'platform': str(ptr.get('platform') or '').strip().lower(), 'rows': [], 'session_id': str(ptr.get('session_id') or ptr.get('conversation_id') or cid).strip() or cid, 'turn_key': tk, 'turns_dir': turns_dir}
	# @used-by :meth:`WorktreeCreator.begin()`
	@staticmethod
	def __current_branch(repo: Path) -> str:
		proc = RepoGate(repo).run_read(['rev-parse', '--abbrev-ref', 'HEAD'], check=False)
		return proc.stdout.decode('utf-8', errors='replace').strip() if 0 == proc.returncode else ''
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`WorktreeCreator.__precredit_code_rule()`
	@staticmethod
	def __find_active_pointer(main_repo: Path, cid: str) -> tuple[dict, Path] | None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		r: tuple[dict, Path] | None = None
		for root in (main_repo, Path.cwd()):
			found = HookWorkspaceLocator.fast_turns_dir(root)
			ptr = ActiveTurnPointer.read(found[1], cid) if None is not found else None
			if isinstance(ptr, dict) and None is not found:
				r = (ptr, found[1])
				break
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`WorktreeCreator.__precredit_code_rule()`
	@staticmethod
	def __follow_handoff_ptr(ptr: dict, src_dir: Path, cid: str) -> tuple[dict, Path]:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		h_raw = str(ptr.get('handoff_target_root') or '').strip()
		t_found = HookWorkspaceLocator.fast_turns_dir(Path(h_raw).resolve()) if h_raw else None
		if None is t_found:
			r = (ptr, Path(str(ptr.get('turns_dir') or src_dir)))
		else:
			t_ptr = ActiveTurnPointer.read(t_found[1], cid) if t_found[1].resolve() != src_dir.resolve() else None
			if isinstance(t_ptr, dict) and str(t_ptr.get('turn_key') or '').strip():
				merged = {k: t_ptr.get(k) if None is not t_ptr.get(k) else ptr.get(k) for k in set(ptr) | set(t_ptr)}
				r = (merged, Path(str(t_ptr.get('turns_dir') or t_found[1])))
			else:
				r = (ptr, t_found[1])
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`WorktreeCreator.attach_code_rules()`
	@staticmethod
	def __precredit_code_rule(main_repo: Path, conversation_id: str | None) -> bool:
		from Df.Harness.Gate.OnDemandRuleReadGate import OnDemandRuleReadGate
		import os
		cid = str(conversation_id or '').strip() or next((str(os.environ.get(k) or '').strip() for k in ('ANTIGRAVITY_CONVERSATION_ID', 'ANTIGRAVITY_TRAJECTORY_ID', 'CODEX_THREAD_ID', 'OPENCODE_SESSION_ID') if str(os.environ.get(k) or '').strip()), '')
		located = WorktreeCreator.__find_active_pointer(main_repo, cid) if cid else None
		r = False
		if None is not located:
			eff_ptr, eff_tdir = WorktreeCreator.__follow_handoff_ptr(located[0], located[1], cid)
			tk = str(eff_ptr.get('turn_key') or '').strip()
			if tk:
				binding = WorktreeCreator.__build_precredit_binding(eff_ptr, eff_tdir, tk, cid)
				wm = OnDemandRuleReadGate.current_watermark(eff_tdir, tk, binding=binding)
				r = OnDemandRuleReadGate.record_rule_read(eff_tdir, tk, OnDemandRuleReadGate.CODE_RULE_ID, watermark=wm)
		return r
	# @used-by :meth:`WorktreeCreator.begin()`
	def __safe_task_id(self) -> str:
		clean = _SAFE_TASK_RE.sub('-', str(self.__task_id or '').strip()).strip('-.')
		if not clean:
			raise ValueError('A non-empty task identifier is required')
		return clean[:48]
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_worktree_begin()`
	# @used-by tests/41–60/55.py::T55::t5
	# @used-by tests/41–60/55.py::T55::t8
	@staticmethod
	def attach_code_rules(result: dict, *, include_code_rules: bool=False, primary: Path | str | None=None, conversation_id: str | None=None) -> dict:
		out = dict(result)
		if include_code_rules and out.get('valid'):
			from Df.Harness.Gate.OnDemandRuleReadGate import OnDemandRuleReadGate
			main_p = Path(str(out.get('main_repo') or '.')).resolve()
			prim = Path(primary).resolve() if None is not primary else (main_p if (main_p / OnDemandRuleReadGate.CODE_RULE_ID).is_file() else OnDemandRuleReadGate.resolve_primary())
			rule_f = prim / OnDemandRuleReadGate.CODE_RULE_ID
			if rule_f.is_file():
				out['code_rules_digest'] = {'content': rule_f.read_text(encoding='utf-8'), 'path': rule_f.as_posix(), 'rule_id': OnDemandRuleReadGate.CODE_RULE_ID}
				out['code_rules_precredited'] = WorktreeCreator.__precredit_code_rule(main_p, conversation_id)
		return out
	# @used-by :func:`agent_tools.worktree_flow.worktree_begin()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__stage_and_verify()`
	def begin(self) -> dict:
		main_repo = RepoGate(self.__repo).main_repo()
		safe_id = self.__safe_task_id()
		branch = f'task/{safe_id}'
		base_dir, ignore_info = dfh_prepare_worktrees_base_dir(main_repo, worktrees_dir=self.__worktrees_dir)
		wt_path = (base_dir / safe_id).resolve()
		if not (wt_path / '.git').exists():
			proc = self.__git_exec(main_repo, 'worktree', 'add', '-b', branch, str(wt_path), self.__base_ref)
			if 0 != proc.returncode:
				raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or f'git worktree add failed for {wt_path}')
		head = RepoGate(wt_path).git('rev-parse', 'HEAD').decode('utf-8', errors='replace').strip()
		return {'valid': True, 'main_repo': main_repo.as_posix(), 'worktree': wt_path.as_posix(), 'branch': self.__current_branch(wt_path) or branch, 'base_ref': self.__base_ref, 'head': head, 'enclosing_ignore': ignore_info}
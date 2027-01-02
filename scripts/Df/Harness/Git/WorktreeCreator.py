# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-27
# "Extend WorktreeCreator code-rule pre-credit for active apps and calling actors":
# https://github.com/dmitry-ai/harness/issues/1137
from collections.abc import Sequence
from pathlib import Path
from Df.Harness.Git.RepoGate import RepoGate
# 2026-12-29
# "Serialize git worktree registry mutations with WorktreeRegistryLock":
# https://github.com/dmitry-ai/harness/issues/1267
from Df.Harness.Git.WorktreeRegistryLock import WorktreeRegistryLock
from Df.Harness.lib.worktree import dfh_git_exec, dfh_prepare_worktrees_base_dir
import re
_SAFE_TASK_RE = re.compile(r'[^A-Za-z0-9_.-]+')
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class WorktreeCreator:
	OWNER_FILE = '.harness-owner.json'
	# @used-by :func:`agent_tools.worktree_flow.worktree_begin()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__stage_and_verify()`
	# @used-by tests/241–260/259.py::T259::t5
	# @used-by tests/41–60/55.py::T55::t12
	def __init__(self, repo: Path | str, task_id: str, *, base_ref: str='main', worktrees_dir: Path | str | None=None, git_exec_fn=None) -> None:
		self.__repo = Path(repo).resolve()
		self.__task_id = task_id
		self.__base_ref = base_ref
		self.__worktrees_dir = worktrees_dir
		self.__git_exec = git_exec_fn if None is not git_exec_fn else dfh_git_exec
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :meth:`WorktreeCreator.begin()`
	def __create_and_lock(self, main_repo: Path, wt_path: Path, branch: str, safe_id: str) -> None:
		with WorktreeRegistryLock(main_repo).hold():
			existed = (wt_path / '.git').exists()
			branch_existed = True if existed else (0 == self.__git_exec(main_repo, 'show-ref', '--verify', '--quiet', f'refs/heads/{branch}').returncode)
			try:
				if not existed:
					proc = self.__git_exec(main_repo, 'worktree', 'add', '-b', branch, str(wt_path), self.__base_ref)
					if 0 != proc.returncode:
						raise RuntimeError((proc.stderr or proc.stdout or '').strip() or f'git worktree add failed for {wt_path}')
				lk = self.__git_exec(main_repo, 'worktree', 'lock', '--reason', f'harness:{safe_id}', str(wt_path))
				err_txt = (lk.stderr or lk.stdout or '').strip()
				if 0 != lk.returncode and 'already locked' not in err_txt.lower():
					raise RuntimeError(err_txt or f'git worktree lock failed for {wt_path}')
			except BaseException:
				if not existed:
					self.__rollback_created(main_repo, wt_path, branch, delete_branch=not branch_existed)
				raise
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :meth:`WorktreeCreator.__create_and_lock()`
	def __rollback_created(self, main_repo: Path, wt_path: Path, branch: str, *, delete_branch: bool=True) -> None:
		cmds: list[tuple[str, ...]] = [('worktree', 'unlock', str(wt_path)), ('worktree', 'remove', '--force', '--force', str(wt_path)), ('worktree', 'prune')]
		if delete_branch:
			cmds.append(('branch', '-D', branch))
		for args in cmds:
			try:
				self.__git_exec(main_repo, *args)
			except Exception:
				pass
	# @used-by :meth:`WorktreeCreator.begin()`
	def __safe_task_id(self) -> str:
		clean = _SAFE_TASK_RE.sub('-', str(self.__task_id or '').strip()).strip('-.')
		if not clean:
			raise ValueError('A non-empty task identifier is required')
		return clean[:48]
	# @used-by :func:`agent_tools.worktree_flow.worktree_begin()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__stage_and_verify()`
	# @used-by tests/241–260/259.py::T259::t5
	# @used-by tests/41–60/55.py::T55::t12
	def begin(self) -> dict:
		main_repo = RepoGate(self.__repo).main_repo()
		safe_id = self.__safe_task_id()
		branch = f'task/{safe_id}'
		base_dir, ignore_info = dfh_prepare_worktrees_base_dir(main_repo, worktrees_dir=self.__worktrees_dir)
		wt_path = (base_dir / safe_id).resolve()
		# 2026-12-29
		# "Serialize git worktree registry mutations with WorktreeRegistryLock":
		# https://github.com/dmitry-ai/harness/issues/1267
		self.__create_and_lock(main_repo, wt_path, branch, safe_id)
		# 2027-01-02
		# "Persist locally excluded .harness-owner.json passport in WorktreeCreator.begin() (Slice S6)":
		# https://github.com/dmitry-ai/harness/issues/1688
		WorktreeCreator.__persist_owner_passport(main_repo, wt_path)
		head = RepoGate(wt_path).git('rev-parse', 'HEAD').decode('utf-8', errors='replace').strip()
		return {'valid': True, 'main_repo': main_repo.as_posix(), 'worktree': wt_path.as_posix(), 'branch': self.__current_branch(wt_path) or branch, 'base_ref': self.__base_ref, 'head': head, 'enclosing_ignore': ignore_info}
	# 2026-12-27
	# "Extend WorktreeCreator code-rule pre-credit for active apps and calling actors":
	# https://github.com/dmitry-ai/harness/issues/1137
	# @used-by :meth:`WorktreeCreator.__collect_code_rule_entries()`
	@staticmethod
	def __app_code_rule_entries(main_repo: Path, primary: Path, seen: set[str]) -> list[dict[str, str]]:
		from Df.Harness.App.AppRegistry import AppRegistry
		from Df.Harness.Gate.OnDemandRuleReadGate import OnDemandRuleReadGate
		out: list[dict[str, str]] = []
		apps, app_root, _ = AppRegistry.resolve_apps_and_root_for_paths([main_repo])
		if apps and None is not app_root:
			deploy_set = {p.resolve() for p in AppRegistry.deploy_rule_files_for_root(app_root, primary)}
			for fp in AppRegistry.rule_files_for_root(app_root, primary):
				rid = OnDemandRuleReadGate.canonical_rule_id(fp) if fp.is_file() and fp.resolve() not in deploy_set else None
				if None is not rid and rid not in seen:
					seen.add(rid)
					out.append({'content': fp.read_text(encoding='utf-8'), 'path': fp.as_posix(), 'rule_id': rid})
		return out
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`WorktreeCreator.__resolve_precredit_binding()`
	@staticmethod
	def __build_precredit_binding(ptr: dict, turns_dir: Path, tk: str, cid: str) -> dict:
		canon_raw, tp_raw, db_raw = (str(ptr.get('canon_root') or '').strip(), str(ptr.get('t_path') or '').strip(), str(ptr.get('db_path') or '').strip())
		# 2026-12-27
		# "Extend WorktreeCreator code-rule pre-credit for active apps and calling actors":
		# https://github.com/dmitry-ai/harness/issues/1137
		return {'actor_id': cid, 'canon_root': Path(canon_raw).resolve() if canon_raw else None, 'db_path': Path(db_raw).resolve() if db_raw else None, 'is_child': False, 'log_file': Path(tp_raw).resolve() if tp_raw else None, 'native_start_step': ptr.get('native_start_step'), 'platform': str(ptr.get('platform') or '').strip().lower(), 'rows': [], 'session_id': str(ptr.get('session_id') or ptr.get('conversation_id') or cid).strip() or cid, 'turn_key': tk, 'turns_dir': turns_dir}
	# 2026-12-27
	# "Extend WorktreeCreator code-rule pre-credit for active apps and calling actors":
	# https://github.com/dmitry-ai/harness/issues/1137
	# @used-by :meth:`WorktreeCreator.__resolve_precredit_binding()`
	@staticmethod
	def __child_actor_binding(main_repo: Path, cid: str, child_ptr: dict | None, is_codex: bool) -> dict | None:
		from Df.Harness.Gate.RuleReadWindowStore import RuleReadWindowStore
		import os
		ptr = child_ptr or {}
		db = str(os.environ.get('OPENCODE_DB_PATH') or ptr.get('db_path') or '').strip()
		tp = str(os.environ.get('ANTIGRAVITY_TRANSCRIPT_PATH') or ptr.get('t_path') or '').strip()
		base_pay: dict[str, str] = {'sessionId' if is_codex or cid.startswith('ses_') else 'conversationId': cid}
		if db:
			base_pay['dbPath'] = db
		if tp and (not is_codex):
			base_pay['transcriptPath'] = tp
		r: dict | None = None
		for root in dict.fromkeys((main_repo, Path.cwd())):
			cand = RuleReadWindowStore.resolve_actor_binding({**base_pay, 'cwd': str(root)})
			if None is not cand:
				r = cand
				break
		return r
	# 2026-12-27
	# "Extend WorktreeCreator code-rule pre-credit for active apps and calling actors":
	# https://github.com/dmitry-ai/harness/issues/1137
	# @used-by :meth:`WorktreeCreator.attach_code_rules()`
	@staticmethod
	def __collect_code_rule_entries(main_repo: Path, primary: Path) -> list[dict[str, str]]:
		from Df.Harness.Gate.OnDemandRuleReadGate import OnDemandRuleReadGate
		entries: list[dict[str, str]] = []
		rule_f = primary / OnDemandRuleReadGate.CODE_RULE_ID
		if rule_f.is_file():
			entries.append({'content': rule_f.read_text(encoding='utf-8'), 'path': rule_f.as_posix(), 'rule_id': OnDemandRuleReadGate.CODE_RULE_ID})
			entries.extend(WorktreeCreator.__app_code_rule_entries(main_repo, primary, {OnDemandRuleReadGate.CODE_RULE_ID}))
		return entries
	# @used-by :meth:`WorktreeCreator.begin()`
	@staticmethod
	def __current_branch(repo: Path) -> str:
		proc = RepoGate(repo).run_read(['rev-parse', '--abbrev-ref', 'HEAD'], check=False)
		return proc.stdout.decode('utf-8', errors='replace').strip() if 0 == proc.returncode else ''
	# 2027-01-02
	# "Persist locally excluded .harness-owner.json passport in WorktreeCreator.begin() (Slice S6)":
	# https://github.com/dmitry-ai/harness/issues/1688
	# @used-by :meth:`WorktreeCreator.__persist_owner_passport()`
	@staticmethod
	def __ensure_owner_excluded(main_repo: Path) -> None:
		from Df.Harness.lib.storage import dfh_replace_bytes
		dot = main_repo / '.git'
		excl = dot / 'info/exclude' if dot.is_dir() else None
		if None is not excl:
			excl.parent.mkdir(parents=True, exist_ok=True)
			pat = f'/{WorktreeCreator.OWNER_FILE}'
			cur = excl.read_text(encoding='utf-8', errors='replace') if excl.is_file() else ''
			if pat not in {ln.strip() for ln in cur.splitlines()}:
				sep = '' if (not cur) or cur.endswith('\n') else '\n'
				dfh_replace_bytes(excl, (cur + sep + pat + '\n').encode('utf-8'))
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`WorktreeCreator.__persist_owner_passport()`
	# @used-by :meth:`WorktreeCreator.__resolve_precredit_binding()`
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
	# @used-by :meth:`WorktreeCreator.__persist_owner_passport()`
	# @used-by :meth:`WorktreeCreator.__resolve_precredit_binding()`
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
	# 2027-01-02
	# "Persist locally excluded .harness-owner.json passport in WorktreeCreator.begin() (Slice S6)":
	# https://github.com/dmitry-ai/harness/issues/1688
	# @used-by :meth:`WorktreeCreator.begin()`
	@staticmethod
	def __persist_owner_passport(main_repo: Path, wt_path: Path) -> None:
		from Df.Harness.lib.storage import dfh_replace_bytes
		import json
		WorktreeCreator.__ensure_owner_excluded(main_repo)
		if wt_path.is_dir():
			cid, is_codex = WorktreeCreator.__resolve_actor_id(None)
			loc = WorktreeCreator.__find_active_pointer(main_repo, cid) if cid else None
			ptr = WorktreeCreator.__follow_handoff_ptr(loc[0], loc[1], cid)[0] if None is not loc else {}
			plat = str(ptr.get('platform') or ('codex' if is_codex else '')).strip().lower()
			doc = {'instance': str(ptr.get('instance') or '').strip(), 'owner_conversation_id': str(ptr.get('conversation_id') or cid).strip(), 'owner_turn_key': str(ptr.get('turn_key') or '').strip(), 'platform': plat}
			dfh_replace_bytes(wt_path / WorktreeCreator.OWNER_FILE, (json.dumps(doc, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
	# 2026-12-27
	# "Extend WorktreeCreator code-rule pre-credit for active apps and calling actors":
	# https://github.com/dmitry-ai/harness/issues/1137
	# @used-by :meth:`WorktreeCreator.attach_code_rules()`
	@staticmethod
	def __precredit_code_rules(main_repo: Path, conversation_id: str | None, rule_ids: Sequence[str]) -> bool:
		from Df.Harness.Gate.RuleReadWindowStore import RuleReadWindowStore
		cid, is_codex = WorktreeCreator.__resolve_actor_id(conversation_id)
		binding = WorktreeCreator.__resolve_precredit_binding(main_repo, cid, is_codex=is_codex) if cid and rule_ids else None
		r = False
		if None is not binding:
			store = RuleReadWindowStore.from_binding(binding)
			wm = store.watermark(binding)
			r = all((store.record_read(rid, watermark=wm) for rid in rule_ids))
		return r
	# 2026-12-27
	# "Extend WorktreeCreator code-rule pre-credit for active apps and calling actors":
	# https://github.com/dmitry-ai/harness/issues/1137
	# @used-by :meth:`WorktreeCreator.__persist_owner_passport()`
	# @used-by :meth:`WorktreeCreator.__precredit_code_rules()`
	@staticmethod
	def __resolve_actor_id(conversation_id: str | None) -> tuple[str, bool]:
		import os
		raw = str(conversation_id or '').strip()
		ag = str(os.environ.get('ANTIGRAVITY_CONVERSATION_ID') or os.environ.get('ANTIGRAVITY_TRAJECTORY_ID') or '').strip()
		cx = str(os.environ.get('CODEX_THREAD_ID') or '').strip()
		oc = str(os.environ.get('OPENCODE_SESSION_ID') or '').strip()
		if raw:
			r = (raw, bool(cx) and (not ag) and (not raw.startswith('ses_')))
		elif ag:
			r = (ag, False)
		elif cx:
			r = (cx, True)
		else:
			r = (oc, False)
		return r
	# 2026-12-27
	# "Extend WorktreeCreator code-rule pre-credit for active apps and calling actors":
	# https://github.com/dmitry-ai/harness/issues/1137
	# @used-by :meth:`WorktreeCreator.__precredit_code_rules()`
	@staticmethod
	def __resolve_precredit_binding(main_repo: Path, cid: str, *, is_codex: bool=False) -> dict | None:
		located = WorktreeCreator.__find_active_pointer(main_repo, cid)
		child_ptr: dict | None = None
		r: dict | None = None
		if None is not located:
			if 'child' == str(located[0].get('role') or '').strip().lower():
				child_ptr = located[0]
			else:
				eff_ptr, eff_tdir = WorktreeCreator.__follow_handoff_ptr(located[0], located[1], cid)
				tk = str(eff_ptr.get('turn_key') or '').strip()
				if tk:
					r = WorktreeCreator.__build_precredit_binding(eff_ptr, eff_tdir, tk, cid)
		if None is r:
			r = WorktreeCreator.__child_actor_binding(main_repo, cid, child_ptr, is_codex)
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_worktree_begin()`
	# @used-by tests/41–60/55.py::T55::t5
	# @used-by tests/41–60/55.py::T55::t8
	# @used-by tests/81–100/98.py::T98::t10
	# @used-by tests/81–100/98.py::T98::t9
	@staticmethod
	def attach_code_rules(result: dict, *, include_code_rules: bool=False, primary: Path | str | None=None, conversation_id: str | None=None) -> dict:
		out = dict(result)
		if include_code_rules and out.get('valid'):
			from Df.Harness.Gate.OnDemandRuleReadGate import OnDemandRuleReadGate
			main_p = Path(str(out.get('main_repo') or '.')).resolve()
			prim = Path(primary).resolve() if None is not primary else (main_p if (main_p / OnDemandRuleReadGate.CODE_RULE_ID).is_file() else OnDemandRuleReadGate.resolve_primary())
			# 2026-12-27
			# "Extend WorktreeCreator code-rule pre-credit for active apps and calling actors":
			# https://github.com/dmitry-ai/harness/issues/1137
			entries = WorktreeCreator.__collect_code_rule_entries(main_p, prim)
			if entries:
				out['code_rules_digest'] = {**entries[0], 'rules': entries}
				out['code_rules_precredited'] = WorktreeCreator.__precredit_code_rules(main_p, conversation_id, [e['rule_id'] for e in entries])
		return out
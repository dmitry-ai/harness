# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Enforce TDD land parity and verified worktree_land receipts in WorktreeLander": https://github.com/dmitry-ai/harness/issues/741
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Git.RepoGate import RepoGate
# 2026-12-27
# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
# https://github.com/dmitry-ai/harness/issues/1129
from Df.Harness.Git.WorktreeDiffBaseSpecification import WorktreeDiffBaseSpecification
from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
from Df.Harness.Tdd.DiffExecutability import DiffExecutability
from Df.Harness.Tdd.Evaluator import Evaluator
from Df.Harness.Tdd.WorktreeScope import WorktreeScope
from agent_tools.path_registry import project_paths
import json
import os
class WorktreeLandParityChecker:
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.verify_worktree_land_parity()`
	# @used-by tests/101–120/119.py::T119::t13
	# @used-by tests/61–80/78.py::T78::t12
	# @used-by tests/61–80/78.py::T78::t6
	def __init__(self, main_repo: Path, wt_path: Path, *, project_root: Path | None=None, target_branch: str='main', env: Mapping[str, str] | None=None) -> None:
		self.__main_repo = Path(main_repo).resolve()
		self.__wt_path = Path(wt_path).resolve()
		self.__project_root = Path(project_root).resolve() if None is not project_root else None
		self.__target_branch = target_branch
		self.__env = dict(os.environ) if None is env else dict(env)
	# @used-by :meth:`WorktreeLandParityChecker.verify()`
	# @used-by tests/101–120/119.py::T119::t13
	def __extract_events(self, proj: Path, plat: str, cid: str, turn_key: str, state: dict[str, Any]) -> list[dict[str, Any]]:
		from Df.Harness.lib.completion_core import dfh_native_scan
		backend_raw = str(state.get('native_backend') or '').strip()
		backend = Path(backend_raw).resolve() if backend_raw else None
		r: list[dict[str, Any]] = []
		try:
			native = dfh_native_scan(proj, conversation=cid, platform=plat or None, backend=backend)
			turn = self.__select_turn(native, state)
		except (OSError, ValueError):
			turn = None
		if isinstance(turn, dict):
			events = list(turn.get('tdd_events') or ())
			# 2026-12-28
			# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
			# https://github.com/dmitry-ai/harness/issues/1107
			tgts = (*ReceiptEventAdapter.collect_target_paths(proj, events), self.__wt_path, self.__main_repo)
			receipts = ReceiptEventAdapter.load_tdd_receipts(target_path=tgts, conversation_id=cid, turn_key=turn_key, start_ts=turn.get('request_timestamp'), end_ts=turn.get('response_timestamp'))
			# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
			r = ReceiptEventAdapter.merge_tdd_events(events, receipts, step_timestamps=turn.get('step_timestamps'), default_step=int(turn.get('start_step') or 0), denied_writes=turn.get('denied_writes')) if receipts else events
		return r
	# @used-by :meth:`WorktreeLandParityChecker.verify()`
	def __find_active_turn(self, proj: Path) -> tuple[str, str, str, dict[str, Any]] | None:
		from Df.Harness.Issue.SessionDetector import SessionDetector
		from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
		plat, active_cid = SessionDetector(env=self.__env).detect()
		primary_cid = (TurnScopeResolver.resolve_primary_cid(plat, active_cid, env=self.__env) or active_cid) if active_cid else ''
		turns_dir = project_paths(proj).turns_dir
		r: tuple[str, str, str, dict[str, Any]] | None = None
		if primary_cid and turns_dir.is_dir():
			found = self.__scan_open_turn(turns_dir, primary_cid.lower())
			if None is not found:
				state_cid = str(found[1].get('conversation_id') or '').strip() or primary_cid
				state_plat = str(found[1].get('platform') or '').strip().lower() or plat
				r = (state_plat, state_cid, found[0], found[1])
		return r
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`WorktreeLandParityChecker.verify()`
	def __match_worktree_violations(self, violations: list[str]) -> list[str]:
		return WorktreeScope.match_worktree_violations(violations, self.__wt_path, main_repo=self.__main_repo)
	# @used-by :meth:`WorktreeLandParityChecker.verify()`
	# @used-by tests/61–80/78.py::T78::t6
	def __merge_base_ref(self) -> str:
		# 2026-12-27
		# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
		# https://github.com/dmitry-ai/harness/issues/1129
		base = WorktreeDiffBaseSpecification(self.__wt_path, self.__target_branch).resolve()
		proc = RepoGate(self.__wt_path).run_read(['merge-base', base, 'HEAD'], check=False)
		cand = proc.stdout.decode('utf-8', errors='replace').strip() if 0 == proc.returncode else ''
		return cand or base
	# @used-by :meth:`WorktreeLandParityChecker.verify()`
	# @used-by tests/61–80/78.py::T78::t12
	def __resolve_project_root(self) -> Path:
		if None is not self.__project_root:
			r = self.__project_root
		else:
			r = project_paths(self.__main_repo).root.resolve()
			parts = self.__wt_path.parts
			for idx in range(len(parts) - 3):
				# 2027-01-02
				# "Route worktree and parity runtime lookups to V3 contours (Slice B3)":
				# https://github.com/dmitry-ai/harness/issues/1712
				if (parts[idx], parts[idx + 1].lower(), parts[idx + 2].lower()) in (('ꘖ', '♺', 'worktrees'), ('ꘖ', 'data', 'worktrees')):
					cand = Path(*parts[:idx]).resolve()
					if (cand / 'ꘖ/Ⰿ/♕/turns').is_dir() or (cand / 'ꘖ/data/turns').is_dir():
						r = HookWorkspaceLocator.unwrap_project_root(cand) or cand
						break
		return r
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.verify_worktree_land_parity()`
	def verify(self) -> dict[str, Any]:
		proj = self.__resolve_project_root()
		diff_info = DiffExecutability.classify_git_range(self.__wt_path, self.__merge_base_ref(), 'HEAD', project_root=proj)
		active = self.__find_active_turn(proj) if diff_info.get('is_executable') else None
		if None is active:
			r: dict[str, Any] = {'checked': False, 'verified': True, 'violations': []}
		else:
			plat, cid, turn_key, state = active
			events = self.__extract_events(proj, plat, cid, turn_key, state)
			res = Evaluator(events, require_final_full_green=False, project_root=proj).evaluate()
			matched = self.__match_worktree_violations(list(res.get('violations') or ()))
			r = {'checked': True, 'verified': not matched, 'violations': matched}
		return r
	# @used-by :meth:`WorktreeLandParityChecker.__find_active_turn()`
	@staticmethod
	def __scan_open_turn(turns_dir: Path, cid_low: str) -> tuple[str, dict[str, Any]] | None:
		from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
		r: tuple[str, dict[str, Any]] | None = None
		for tf in sorted(turns_dir.glob('*.json'), key=lambda p: p.stat().st_mtime_ns, reverse=True):
			if tf.name.endswith(AUX_TURN_SUFFIXES):
				continue
			try:
				obj = json.loads(tf.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				continue
			if isinstance(obj, dict) and 'open' == obj.get('status') and str(obj.get('conversation_id') or '').strip().lower() == cid_low:
				r = (str(obj.get('key') or tf.stem), obj)
				break
		return r
	# @used-by :meth:`WorktreeLandParityChecker.__extract_events()`
	@staticmethod
	def __select_turn(native: dict[str, Any], state: dict[str, Any]) -> dict[str, Any] | None:
		from Df.Harness.lib.completion_core import dfh_active_turn
		turns = [t for t in (native.get('turns') or ()) if isinstance(t, dict)]
		want_tid = str(state.get('native_turn_id') or '').strip()
		r = next((t for t in turns if want_tid and t.get('turn_id') == want_tid), None)
		if None is r:
			try:
				r = dfh_active_turn(native)
			except ValueError:
				r = turns[-1] if turns else None
		return r

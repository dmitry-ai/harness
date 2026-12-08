# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path
from typing import Any
from agent_tools.path_registry import project_paths
from agent_tools.research import json_data
from agent_tools.storage import locked, replace_bytes
import json
class ReviewIndexRepository:
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__load_dispatched_target()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.register_package_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__load_verified_package()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.read_review_input()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.record_review()`
	# @used-by :meth:`ReviewIndexRepository.index_path()`
	@staticmethod
	def arch_dir(root: Path) -> Path:
		return project_paths(root, exact_root=True).data_dir / 'arch-reviews'
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__merged_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.mark_packages_dispatched()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__check_prepare_cmd()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__resolve_root_from_refs()`
	# @used-by :meth:`ReviewIndexRepository.load()`
	# @used-by :meth:`ReviewIndexRepository.locked_update()`
	@staticmethod
	def index_path(root: Path) -> Path:
		return ReviewIndexRepository.arch_dir(root) / 'index.json'
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__load_dispatched_target()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__prepare_convergence_guard()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_status()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__check_prepare_cmd()`
	# @used-by :meth:`ReviewIndexRepository.locked_update()`
	@staticmethod
	def load(root: Path) -> dict[str, Any]:
		path = ReviewIndexRepository.index_path(root)
		if path.is_file():
			r = json.loads(path.read_text(encoding='utf-8'))
		else:
			r = {'schema_version': 1, 'packages': {}, 'reviews': [], 'approved_modules': {}, 'approved_subjects': {}, 'open_findings': []}
		return r
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__commit_abort()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.persist_review_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.register_package_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.mark_packages_dispatched()`
	@staticmethod
	def locked_update(root: Path, mutator: Callable[[dict[str, Any]], tuple[Any, bool]]) -> Any:
		idx_path = ReviewIndexRepository.index_path(root)
		idx_path.parent.mkdir(parents=True, exist_ok=True)
		with locked(idx_path.with_suffix('.lock')):
			index = ReviewIndexRepository.load(root)
			r, mutated = mutator(index)
			if mutated:
				replace_bytes(idx_path, json_data(index))
		return r
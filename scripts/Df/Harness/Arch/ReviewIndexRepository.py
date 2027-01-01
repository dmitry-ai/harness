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
	# @used-by :meth:`Df.Harness.Arch.ModuleBlobStore.ModuleBlobStore.__blob_dir()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.register_package_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__resolve_unlinked_pkg_path()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.record_review()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__freeze_pivot_payload()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__persist_report_bytes()`
	# @used-by :meth:`Df.Harness.Arch.WorktreePivotResetter.WorktreePivotResetter.__archive_and_reset()`
	# @used-by :meth:`ReviewIndexRepository.index_path()`
	# @used-by tests/241–260/257.py::T257::t4
	@staticmethod
	def arch_dir(root: Path) -> Path:
		# 2027-01-02
		# "Route ReviewIndexRepository arch_dir and temp_arch_dir for V3 (Slice S4)":
		# https://github.com/dmitry-ai/harness/issues/1680
		pp = project_paths(root, exact_root=True)
		return (pp.tracked_dir if getattr(pp, 'is_v3', False) else pp.data_dir) / 'arch-reviews'
	# @used-by :meth:`Df.Harness.Arch.NotPlannedArchiver.NotPlannedArchiver.__select_unlinked_index_root()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__find_indexed_entry()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__merged_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.mark_packages_dispatched()`
	# @used-by :meth:`Df.Harness.Arch.SpecScopeShrinkageSpecification.SpecScopeShrinkageSpecification.__load_adr_precedents()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__find_pivot_record()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__load_store_index()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__check_sibling_read()`
	# @used-by :meth:`Df.Harness.Gate.ReviewerIsolationPreToolGate.ReviewerIsolationPreToolGate.__active_package_target_roots()`
	# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.__is_governed_workspace()`
	# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.__select_unlinked_store()`
	# @used-by :meth:`ReviewIndexRepository.load()`
	# @used-by :meth:`ReviewIndexRepository.locked_update()`
	# @used-by tests/61–80/70.py::T70::t10
	# @used-by tests/61–80/70.py::T70::t7
	@staticmethod
	def index_path(root: Path) -> Path:
		return ReviewIndexRepository.arch_dir(root) / 'index.json'
	# @used-by :meth:`Df.Harness.Arch.DeadDispatchReaper.DeadDispatchReaper.enforce_pending_dispatched()`
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_abort_eligibility()`
	# @used-by :meth:`Df.Harness.Arch.NotPlannedArchiver.NotPlannedArchiver.check_close_preflight()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__find_indexed_entry()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__build_auth_kwargs()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__prepare_convergence_guard()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__remediation_errors()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_status()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package()`
	# @used-by :meth:`Df.Harness.Arch.SpecScopeShrinkageSpecification.SpecScopeShrinkageSpecification.__load_adr_precedents()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.prepare_with_options()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__find_pivot_record()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.record_with_options()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__load_store_index()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__check_sibling_read()`
	# @used-by :meth:`Df.Harness.Gate.ReviewerIsolationPreToolGate.ReviewerIsolationPreToolGate.__active_package_target_roots()`
	# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.check_not_planned_overlap()`
	# @used-by :meth:`ReviewIndexRepository.locked_update()`
	# @used-by tests/141–160/158.py::T158::t4
	# @used-by tests/221–240/234.py::T234::t1
	# @used-by tests/221–240/234.py::T234::t2
	# @used-by tests/221–240/234.py::T234::t3
	# @used-by tests/221–240/234.py::T234::t5
	# @used-by tests/221–240/235.py::T235::t2
	@staticmethod
	def load(root: Path) -> dict[str, Any]:
		path = ReviewIndexRepository.index_path(root)
		if path.is_file():
			r = json.loads(path.read_text(encoding='utf-8'))
			# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
			if isinstance(r, dict):
				r.setdefault('accepted_adr_precedents', {})
		else:
			r = {'schema_version': 1, 'packages': {}, 'reviews': [], 'approved_modules': {}, 'approved_subjects': {}, 'open_findings': [], 'accepted_adr_precedents': {}}
		return r
	# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.record_precedent()`
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__commit_abort()`
	# @used-by :meth:`Df.Harness.Arch.ModuleBlobStore.ModuleBlobStore.gc_unreferenced()`
	# @used-by :meth:`Df.Harness.Arch.NotPlannedArchiver.NotPlannedArchiver.archive_on_not_planned_close()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.persist_review_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.register_package_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.mark_packages_dispatched()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__register_pivot_package()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__apply_advisory_commit()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__apply_pivot_commit()`
	# @used-by tests/141–160/158.py::T158::t2
	# @used-by tests/141–160/158.py::T158::t4
	# @used-by tests/181–200/189.py::T189::__seed_env
	# @used-by tests/21–40/24.py::T24::t4
	# @used-by tests/221–240/234.py::T234::__seed_case
	# @used-by tests/221–240/235.py::T235::__seed_pkg
	# @used-by tests/61–80/70.py::T70::_seed_store_round1
	# @used-by tests/61–80/70.py::T70::t14
	# @used-by tests/61–80/70.py::T70::t16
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
	# 2027-01-02
	# "Route ReviewIndexRepository arch_dir and temp_arch_dir for V3 (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1680
	# @used-by tests/241–260/257.py::T257::t4
	@staticmethod
	def temp_arch_dir(root: Path) -> Path:
		pp = project_paths(root, exact_root=True)
		return (pp.temp_dir if getattr(pp, 'is_v3', False) else pp.data_dir) / 'arch-reviews'
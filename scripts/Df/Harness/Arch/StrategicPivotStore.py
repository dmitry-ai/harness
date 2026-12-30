# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement sterile strategic pivot packaging and atomic worktree rollback": https://github.com/dmitry-ai/harness/issues/826
from __future__ import annotations
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import hashlib
import json
import re
from Df.Harness.Arch.PivotSupersessionSpecification import PivotSupersessionSpecification
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
from Df.Harness.Arch.ScopedBoundaryRulingSpecification import ScopedBoundaryRulingSpecification
from Df.Harness.Arch.StrategicPivotPackager import StrategicPivotPackager
from Df.Harness.Arch.StrategicPivotValidator import StrategicPivotValidator
from Df.Harness.Arch.StrategistTracePolicy import StrategistTracePolicy
from Df.Harness.Arch.VerdictDecoder import VerdictDecoder
from Df.Harness.Arch.WorktreePivotResetter import WorktreePivotResetter
from Df.Harness.lib.path_template import dfh_is_linked
from agent_tools.path_registry import project_paths
from agent_tools.storage import write_immutable_bytes
class StrategicPivotStore:
	MAX_AUTO_PIVOTS_PER_ARTIFACT = 1
	PIVOT_BUILDER_REQUIRED = 'PIVOT_BUILDER_REQUIRED'
	PIVOT_ESCALATION_READY = 'PIVOT_ESCALATION_READY'
	__CYCLE_RESET_FIELDS: dict[str, Any] = {'base_approved_sha256': None, 'clean_module_hashes': {}, 'cycle_flagged_modules': [], 'cycle_open_sigs': [], 'effective_rounds': 0, 'last_module_hashes': {}, 'last_signatures': [], 'repeat_streak': 0, 'resolved_signatures': [], 'round1_findings': [], 'round1_flagged_modules': [], 'round1_module_hashes': {}, 'round1_package_sha256': None, 'thrash_reasons': [], 'total_rounds': 0}
	__SAFE_ID_RE = re.compile(r'[^A-Za-z0-9._-]+')
	# 2026-12-30
	# "Extend strategic pivot workflow with advisory consultations and canonical authentication":
	# https://github.com/dmitry-ai/harness/issues/1311
	# @used-by :meth:`StrategicPivotStore.record_with_options()`
	@staticmethod
	def __apply_advisory_commit(store_root: Path, meta: Mapping[str, Any]) -> dict[str, Any]:
		pkg_sha, pivot_id = (str(meta['pkg_sha']), str(meta['pivot_id']))
		pkg, report = (meta['pkg'], meta['report'])
		akey, rep_rel, now_iso = (str(meta['akey']), str(meta['report_rel']), str(meta['now_iso']))
		# @used-by :meth:`StrategicPivotStore.__apply_advisory_commit()`
		def _apply(idx: dict[str, Any]) -> tuple[dict[str, Any], bool]:
			pkgs = idx.setdefault('packages', {})
			if isinstance(pkgs.get(pkg_sha), dict):
				pkgs[pkg_sha]['state'] = ReviewPackageState.RECORDED
			entry = StrategicPivotStore.__build_pivot_entry(pivot_id, akey, pkg_sha, pkg, report, rep_rel, None, None, now_iso)
			entry['advisory'] = True
			idx.setdefault('advisory_pivots', {})[pivot_id] = entry
			return ({'ledger': {'state': 'ADVISORY_RECORDED'}, 'rollback': None, 'ruling': None, 'superseded': []}, True)
		return ReviewIndexRepository.locked_update(store_root, _apply)
	# @used-by :meth:`StrategicPivotStore.record_with_options()`
	@staticmethod
	def __apply_pivot_commit(store_root: Path, *, pkg_sha: str, pkg: Mapping[str, Any], report: Mapping[str, Any], pivot_id: str, report_rel: str, raw_repo: Path | None, pivot_reset_step: int | None, now_iso: str) -> dict[str, Any]:
		akey = str(pkg.get('artifact_key') or '').strip()
		pivot_kind = str(report['pivot_kind']).strip()
		next_state = StrategicPivotStore.PIVOT_ESCALATION_READY if 'TRUE_NORM_CONFLICT' == pivot_kind else StrategicPivotStore.PIVOT_BUILDER_REQUIRED
		art_kind = str(pkg.get('artifact_kind') or ('code_diff' if pkg.get('target_repo') else 'design')).strip()
		# @used-by :meth:`StrategicPivotStore.__apply_pivot_commit()`
		def _apply(idx: dict[str, Any]) -> tuple[dict[str, Any], bool]:
			StrategicPivotStore.__validate_commit_preconditions(idx, akey, report)
			reset_res = StrategicPivotStore.__maybe_reset_worktree(store_root, raw_repo, pkg, report, pivot_id)
			pkgs = idx.setdefault('packages', {})
			if isinstance(pkgs.get(pkg_sha), dict):
				pkgs[pkg_sha]['state'] = ReviewPackageState.RECORDED
			superseded = PivotSupersessionSpecification.apply_pivot_supersession(idx, artifact_key=akey, issue_url=pkg.get('issue_url'), target_repo=pkg.get('target_repo'), removed_modules=(reset_res or {}).get('removed_modules') or (), reset_modules=(reset_res or {}).get('reset_modules') or (), pivot_id=pivot_id)
			ruling_rec = ScopedBoundaryRulingSpecification.record_ruling(idx, {**dict(report['scoped_boundary_ruling']), 'pivot_id': pivot_id, 'issue_url': pkg.get('issue_url')}) if isinstance(report.get('scoped_boundary_ruling'), Mapping) else None
			idx.setdefault('pivots', {})[pivot_id] = StrategicPivotStore.__build_pivot_entry(pivot_id, akey, pkg_sha, pkg, report, report_rel, reset_res, pivot_reset_step, now_iso)
			led = StrategicPivotStore.__update_ledger_for_pivot(idx, akey=akey, art_kind=art_kind, next_state=next_state, pivot_kind=pivot_kind, pivot_id=pivot_id, pkg=pkg, report=report, pivot_reset_step=pivot_reset_step, now_iso=now_iso)
			return ({'superseded': superseded, 'ruling': ruling_rec, 'rollback': reset_res, 'ledger': dict(led)}, True)
		return ReviewIndexRepository.locked_update(store_root, _apply)
	# @used-by :meth:`StrategicPivotStore.__apply_advisory_commit()`
	# @used-by :meth:`StrategicPivotStore.__apply_pivot_commit()`
	@staticmethod
	def __build_pivot_entry(pivot_id: str, akey: str, pkg_sha: str, pkg: Mapping[str, Any], report: Mapping[str, Any], report_rel: str, reset_res: Mapping[str, Any] | None, pivot_reset_step: int | None, now_iso: str) -> dict[str, Any]:
		return {'pivot_id': pivot_id, 'artifact_key': akey, 'issue_url': pkg.get('issue_url'), 'target_repo': pkg.get('target_repo'), 'package_sha256': pkg_sha, 'pivot_kind': str(report['pivot_kind']).strip(), 'report': report_rel, 'updated_spec_markdown': report.get('updated_spec_markdown'), 'reuse_primitives': list(report.get('reuse_primitives') or ()), 'banned_tactics': list(report.get('banned_tactics') or ()), 'banned_boundary_classes': list(report.get('banned_boundary_classes') or ()), 'target_sloc_cap': report.get('target_sloc_cap'), 'rollback_required': bool(report.get('rollback_required')), 'archive_patch': (reset_res or {}).get('archive_patch'), 'pivot_reset_step': pivot_reset_step, 'recorded_at': now_iso}
	# 2026-12-30
	# "Extend strategic pivot workflow with advisory consultations and canonical authentication":
	# https://github.com/dmitry-ai/harness/issues/1311
	# @used-by :meth:`StrategicPivotStore.__matches_authenticated_report()`
	# @used-by :meth:`StrategicPivotStore.record_with_options()`
	@staticmethod
	def __decode_report_object(raw_text: str) -> dict[str, Any]:
		parsed = json.loads(VerdictDecoder.strip_fence_if_present(raw_text))
		if not isinstance(parsed, dict):
			raise ValueError('StrategicPivotReport must decode to a JSON object')
		return parsed
	# @used-by :meth:`StrategicPivotStore.build_builder_prompt()`
	@staticmethod
	def __find_pivot_record(root: Path, pivot_id: str, repo: Path | None) -> tuple[Path, dict[str, Any]]:
		found: tuple[Path, dict[str, Any]] | None = None
		for cand in ReviewStorageRouter.iter_candidate_storage_roots(root, repo=repo):
			if ReviewIndexRepository.index_path(cand).is_file():
				rec = (ReviewIndexRepository.load(cand).get('pivots') or {}).get(pivot_id)
				if isinstance(rec, Mapping):
					found = (cand, dict(rec))
					break
		if None is found:
			raise ValueError(f'Recorded strategic pivot not found: {pivot_id}')
		return found
	# @used-by :meth:`StrategicPivotStore.build_builder_prompt()`
	@staticmethod
	def __format_builder_prompt(rec: Mapping[str, Any]) -> str:
		reuse_lines = [f"- `{it.get('file')}`: `{it.get('symbol')}`" if isinstance(it, Mapping) else f'- `{it}`' for it in (rec.get('reuse_primitives') or ())]
		banned_lines = [f'- {t}' for t in (rec.get('banned_tactics') or ())]
		parts = [f"Implement clean-slate pivot `{rec['pivot_id']}` for issue `{rec.get('issue_url') or 'local'}` in `{rec.get('target_repo') or 'workspace'}`.", 'Follow strict Red-First TDD (write failing test -> observe Red -> implement -> observe Green -> run xref-sync).', f"Executable SLOC cap: <= {rec.get('target_sloc_cap')} SLOC.", '## Reuse Primitives', *(reuse_lines or ('- None',)), '## Banned Tactics', *(banned_lines or ('- None',)), '## Updated Architecture Specification', str(rec.get('updated_spec_markdown') or '').strip()]
		return '\n'.join(parts) + '\n'
	# 2026-12-30
	# "Extend strategic pivot workflow with advisory consultations and canonical authentication":
	# https://github.com/dmitry-ai/harness/issues/1311
	# @used-by :meth:`StrategicPivotStore.authenticate_strategist_report()`
	@staticmethod
	def __matches_authenticated_report(report_bytes: bytes, proof: Mapping[str, Any]) -> bool:
		exp_sha = proof.get('final_response_sha256')
		r = hashlib.sha256(report_bytes).hexdigest() == exp_sha
		if (not r) and isinstance(proof.get('final_response'), str) and proof['final_response']:
			fin_raw = proof['final_response']
			if hashlib.sha256(fin_raw.encode('utf-8')).hexdigest() == exp_sha:
				try:
					r = StrategicPivotStore.__decode_report_object(report_bytes.decode('utf-8')) == StrategicPivotStore.__decode_report_object(fin_raw)
				except (UnicodeDecodeError, ValueError):
					r = False
		return r
	# @used-by :meth:`StrategicPivotStore.__apply_pivot_commit()`
	@staticmethod
	def __maybe_reset_worktree(store_root: Path, repo_p: Path | None, pkg: Mapping[str, Any], report: Mapping[str, Any], pivot_id: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if True is report.get('rollback_required') and 'TRUE_NORM_CONFLICT' != report.get('pivot_kind') and None is not repo_p:
			base_sha = str(pkg.get('initial_base_commit_sha') or WorktreePivotResetter.merge_base_sha(repo_p) or '').strip()
			if not base_sha:
				raise ValueError('Cannot roll back worktree without initial_base_commit_sha')
			r = WorktreePivotResetter.reset_worktree(store_root, repo_p, base_commit_sha=base_sha, pivot_id=pivot_id)
		return r
	# @used-by :meth:`StrategicPivotStore.record_with_options()`
	@staticmethod
	def __persist_report_bytes(store_root: Path, reviewer_id: str, report_bytes: bytes, *, advisory: bool=False) -> tuple[str, str]:
		rep_sha = hashlib.sha256(report_bytes).hexdigest()
		pivot_id = f'{reviewer_id}:{rep_sha[:12]}'
		safe_id = StrategicPivotStore.__SAFE_ID_RE.sub('-', pivot_id).strip('-')
		root_p = project_paths(store_root, exact_root=True).root.resolve()
		# 2026-12-30
		# "Extend strategic pivot workflow with advisory consultations and canonical authentication":
		# https://github.com/dmitry-ai/harness/issues/1311
		prefix = 'advisory-' if advisory else ''
		rep_p = ReviewIndexRepository.arch_dir(store_root) / 'pivots' / f'{prefix}{safe_id}-report.json'
		write_immutable_bytes(rep_p, report_bytes, diff_error='Immutable strategist report differs')
		return (pivot_id, rep_p.resolve().relative_to(root_p).as_posix())
	# @used-by :meth:`StrategicPivotStore.record_with_options()`
	@staticmethod
	def __resolve_raw_repo(pkg: Mapping[str, Any], repo: Path | None) -> tuple[Path | None, Path | None]:
		raw_p = Path(pkg['target_repo']) if pkg.get('target_repo') else (Path(repo) if None is not repo else None)
		if None is not raw_p and dfh_is_linked(raw_p):
			raise ValueError(f'StrategicPivotStore refuses symlinked or junction repository: {raw_p}')
		return (raw_p, raw_p.resolve() if None is not raw_p else None)
	# @used-by :meth:`StrategicPivotStore.__apply_pivot_commit()`
	@staticmethod
	def __update_ledger_for_pivot(idx: dict[str, Any], *, akey: str, art_kind: str, next_state: str, pivot_kind: str, pivot_id: str, pkg: Mapping[str, Any], report: Mapping[str, Any], pivot_reset_step: int | None, now_iso: str) -> dict[str, Any]:
		led = idx.setdefault('convergence_ledgers', {}).setdefault(akey, {'artifact_key': akey, 'issue_url': pkg.get('issue_url'), 'subject_kind': art_kind, 'target_repo': pkg.get('target_repo')})
		banned = sorted(set(led.get('banned_boundary_classes') or ()) | set(report.get('banned_boundary_classes') or ()) | ({pkg['failed_boundary_class']} if pkg.get('failed_boundary_class') else set()))
		if 'TRUE_NORM_CONFLICT' != pivot_kind:
			led.update({k: dict(v) if isinstance(v, dict) else (list(v) if isinstance(v, list) else v) for k, v in StrategicPivotStore.__CYCLE_RESET_FIELDS.items()})
		led.update({'subject_kind': art_kind, 'state': next_state, 'pivot_count': int(led.get('pivot_count') or 0) + 1, 'rounds_since_pivot': 0, 'active_pivot_id': pivot_id, 'pivot_recorded_at': now_iso, 'pivot_reset_step': pivot_reset_step, 'pivot_target_sloc_cap': report.get('target_sloc_cap'), 'banned_boundary_classes': banned, 'active_reviewer_id': None, 'last_reviewer_final_step': None, 'warm_rounds_used': 0, 'last_verdict_at': None, 'reviewer_compacted': False, 'remediation': None, 'updated_at': now_iso})
		if report.get('updated_spec_markdown'):
			led['last_spec_text'] = str(report['updated_spec_markdown'])
		return led
	# @used-by :meth:`StrategicPivotStore.__apply_pivot_commit()`
	# @used-by :meth:`StrategicPivotStore.record_with_options()`
	@staticmethod
	def __validate_commit_preconditions(idx: Mapping[str, Any], akey: str, report: Mapping[str, Any]) -> None:
		cur_led = (idx.get('convergence_ledgers') or {}).get(akey) or {}
		if StrategicPivotStore.MAX_AUTO_PIVOTS_PER_ARTIFACT <= int(cur_led.get('pivot_count') or 0):
			raise ValueError(f'MAX_AUTO_PIVOTS_PER_ARTIFACT ({StrategicPivotStore.MAX_AUTO_PIVOTS_PER_ARTIFACT}) reached for {akey}; escalate instead of pivoting again')
		if isinstance(report.get('scoped_boundary_ruling'), Mapping) and akey in (idx.get('scoped_boundary_rulings') or {}):
			raise ValueError(f'Scoped boundary ruling already exists for {akey} (at most {ScopedBoundaryRulingSpecification.MAX_RULINGS_PER_ARTIFACT} per artifact_key)')
	# @used-by :meth:`StrategicPivotStore.record_with_options()`
	# @used-by tests/141–160/158.py::T158::t3
	@staticmethod
	def authenticate_strategist_report(root: Path, parent_id: str, reviewer_id: str, report_bytes: bytes, pkg_name: str, *, native_evidence: Path | None=None, wait_timeout: float=0.0, platform: str | None=None, instance: str | None=None, storage_root: Path | None=None, expected_package_sha256: str | None=None) -> dict[str, Any]:
		from agent_tools import metrics
		s_kw = {'storage_root': storage_root} if None is not storage_root and str(storage_root).strip() else {}
		if None is not native_evidence:
			raw_ev = json.loads(Path(native_evidence).read_text(encoding='utf-8'))
			proof = metrics.verify_native_proof(root, raw_ev, package=pkg_name, **s_kw)
			if expected_package_sha256 and (not any((it.get('package_sha256') == expected_package_sha256 for it in (proof.get('review_inputs') or ())))):
				raise ValueError('Strategist native evidence lacks verified arch-pivot-input for this pivot package')
			if not StrategistTracePolicy.is_strategist(StrategistTracePolicy.infer_role(proof)):
				raise ValueError('Native evidence does not belong to STRATEGIST role')
		else:
			proof = metrics.native_review_proof(root, parent_id, reviewer_id, write=True, platform=platform, instance=instance, wait_timeout=wait_timeout, role='STRATEGIST', expected_package_sha256=expected_package_sha256, **s_kw)
		# 2026-12-30
		# "Extend strategic pivot workflow with advisory consultations and canonical authentication":
		# https://github.com/dmitry-ai/harness/issues/1311
		if not StrategicPivotStore.__matches_authenticated_report(report_bytes, proof):
			raise ValueError(VerdictDecoder.diagnose_digest_mismatch(report_bytes, proof.get('final_response_sha256')))
		return proof
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_pivot_builder_prompt()`
	@staticmethod
	def build_builder_prompt(root: Path, *, pivot_id: str, repo: Path | None=None) -> dict[str, Any]:
		store_root, rec = StrategicPivotStore.__find_pivot_record(root, pivot_id, repo)
		if 'TRUE_NORM_CONFLICT' == rec.get('pivot_kind'):
			raise ValueError(f'Pivot {pivot_id} is TRUE_NORM_CONFLICT (escalation only; no BUILDER prompt)')
		return {'valid': True, 'storage_root': store_root.as_posix(), 'pivot_id': pivot_id, 'artifact_key': rec.get('artifact_key'), 'target_sloc_cap': rec.get('target_sloc_cap'), 'prompt': StrategicPivotStore.__format_builder_prompt(rec)}
	# @used-by tests/141–160/158.py::T158::t5
	@staticmethod
	def prepare_pivot(root: Path, parent_id: str, *, issue_url: str | None=None, kind: str='code_diff', repo: Path | None=None, artifact_key: str | None=None, turn_request: str | None=None, platform: str | None=None, instance: str | None=None) -> dict[str, Any]:
		return StrategicPivotPackager.prepare_pivot(root, parent_id, issue_url=issue_url, kind=kind, repo=repo, artifact_key=artifact_key, turn_request=turn_request, platform=platform, instance=instance)
	# 2026-12-30
	# "Extend strategic pivot workflow with advisory consultations and canonical authentication":
	# https://github.com/dmitry-ai/harness/issues/1311
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_prepare_pivot()`
	# @used-by tests/141–160/158.py::T158::t4
	@staticmethod
	def prepare_with_options(root: Path, parent_id: str, options: Mapping[str, Any] | None=None) -> dict[str, Any]:
		return StrategicPivotPackager.prepare_with_options(root, parent_id, options)
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_pivot_input()`
	@staticmethod
	def read_pivot_input(root: Path, package_ref: str, *, parent_id: str | None=None, reviewer_id: str | None=None, repo: Path | None=None) -> dict[str, Any]:
		return StrategicPivotPackager.read_pivot_input(root, package_ref, parent_id=parent_id, reviewer_id=reviewer_id, repo=repo)
	# @used-by tests/141–160/158.py::T158::t5
	@staticmethod
	def record_pivot(root: Path, report_bytes: bytes, *, parent_id: str, reviewer_id: str, repo: Path | None=None, native_evidence: Path | None=None, wait_timeout: float=0.0, platform: str | None=None, instance: str | None=None, pivot_reset_step: int | None=None, auth_fn: Callable[..., dict[str, Any]] | None=None) -> dict[str, Any]:
		# 2026-12-30
		# "Extend strategic pivot workflow with advisory consultations and canonical authentication":
		# https://github.com/dmitry-ai/harness/issues/1311
		return StrategicPivotStore.record_with_options(root, report_bytes, {'advisory': False, 'auth_fn': auth_fn, 'instance': instance, 'native_evidence': native_evidence, 'parent_id': parent_id, 'pivot_reset_step': pivot_reset_step, 'platform': platform, 'repo': repo, 'reviewer_id': reviewer_id, 'wait_timeout': wait_timeout})
	# 2026-12-30
	# "Extend strategic pivot workflow with advisory consultations and canonical authentication":
	# https://github.com/dmitry-ai/harness/issues/1311
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_record_pivot()`
	# @used-by :meth:`StrategicPivotStore.record_pivot()`
	# @used-by tests/141–160/158.py::T158::t4
	@staticmethod
	def record_with_options(root: Path, report_bytes: bytes, options: Mapping[str, Any] | None=None) -> dict[str, Any]:
		opts = options if isinstance(options, Mapping) else {}
		advisory, parent_id, reviewer_id = (bool(opts.get('advisory')), str(opts['parent_id']), str(opts['reviewer_id']))
		report = StrategicPivotStore.__decode_report_object(report_bytes.decode('utf-8'))
		store_root, sess_root, _pkg_p, pkg_rel, pkg_sha, pkg = ReviewStorageRouter.locate_package(root, str(report.get('package') or ''), repo=opts.get('repo'), expected_sha=str(report.get('package_sha256') or ''), parent_id=parent_id)
		if 'pivot' != pkg.get('subject_kind') or advisory != bool(pkg.get('advisory')):
			raise ValueError(f'Package mode mismatch or non-pivot package: {pkg_rel}')
		akey = str(pkg.get('artifact_key') or '').strip()
		if not advisory:
			StrategicPivotStore.__validate_commit_preconditions(ReviewIndexRepository.load(store_root), akey, report)
		raw_repo, repo_p = StrategicPivotStore.__resolve_raw_repo(pkg, opts.get('repo'))
		val = StrategicPivotValidator.validate(report, pkg=pkg, pkg_sha=pkg_sha, repo=repo_p)
		if not val['valid']:
			raise ValueError('Invalid StrategicPivotReport: ' + '; '.join(val['errors']))
		eff_auth = opts.get('auth_fn') or StrategicPivotStore.authenticate_strategist_report
		proof = eff_auth(sess_root, parent_id, reviewer_id, report_bytes, Path(pkg_rel).name, native_evidence=opts.get('native_evidence'), wait_timeout=float(opts.get('wait_timeout') or 0.0), platform=opts.get('platform'), instance=opts.get('instance'), storage_root=store_root, expected_package_sha256=pkg_sha)
		pivot_id, rep_rel = StrategicPivotStore.__persist_report_bytes(store_root, reviewer_id, report_bytes, advisory=advisory)
		now_iso = datetime.now(timezone.utc).isoformat()
		commit = StrategicPivotStore.__apply_advisory_commit(store_root, {'akey': akey, 'now_iso': now_iso, 'pivot_id': pivot_id, 'pkg': pkg, 'pkg_sha': pkg_sha, 'report': report, 'report_rel': rep_rel}) if advisory else StrategicPivotStore.__apply_pivot_commit(store_root, pkg_sha=pkg_sha, pkg=pkg, report=report, pivot_id=pivot_id, report_rel=rep_rel, raw_repo=raw_repo, pivot_reset_step=opts.get('pivot_reset_step'), now_iso=now_iso)
		return {'valid': True, 'advisory': advisory, 'pivot_id': pivot_id, 'pivot_kind': report['pivot_kind'], 'state': commit['ledger']['state'], 'artifact_key': akey, 'superseded_findings': commit['superseded'], 'scoped_boundary_ruling': commit['ruling'], 'rollback': commit['rollback'], 'report': rep_rel, 'native_proof': proof.get('proof'), 'storage_root': store_root.as_posix()}

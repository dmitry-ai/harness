# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement sterile strategic pivot packaging and atomic worktree rollback": https://github.com/dmitry-ai/harness/issues/826
from __future__ import annotations
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import difflib
import hashlib
import json
import re
from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
from Df.Harness.Arch.IssueSpecHydrator import IssueSpecHydrator
from Df.Harness.Arch.ModuleBlobStore import ModuleBlobStore
from Df.Harness.Arch.PivotPromptEnvelopeSpecification import PivotPromptEnvelopeSpecification
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
from Df.Harness.Arch.WorktreePivotResetter import WorktreePivotResetter
from Df.Harness.lib.path_template import dfh_is_linked
from agent_tools.path_registry import project_paths
from agent_tools.research import inside, json_data
from agent_tools.storage import write_immutable_bytes
class StrategicPivotPackager:
	__ISSUE_URL_RE = re.compile(r'https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/(\d+)\b', re.I)
	# 2026-12-30
	# "Extend strategic pivot workflow with advisory consultations and canonical authentication":
	# https://github.com/dmitry-ai/harness/issues/1311
	__MAX_DIFF_LINES = 400
	__MAX_FINDING_CHARS = 1200
	__MAX_REQUEST_CHARS = 8000
	__SELECTED_ALT_RE = re.compile(r'(?i)^\s*(?:(?:[-*+]|\d+[.)])\s+)?(?:\*\*|__)?(?:(?:selected|выбран\w*)(?:\*\*|__)?\s*[:—–(-]|[^:\n]{1,80}\((?!not\s+)(?:selected|выбран\w*)\))')
	# @used-by :meth:`StrategicPivotPackager.prepare_with_options()`
	@staticmethod
	def __build_inter_round_diffs(store_root: Path, entry: Mapping[str, Any], repo_p: Path | None) -> dict[str, str]:
		r1_h = entry.get('round1_module_hashes') if isinstance(entry.get('round1_module_hashes'), Mapping) else {}
		last_h = entry.get('last_module_hashes') if isinstance(entry.get('last_module_hashes'), Mapping) else {}
		diffs: dict[str, str] = {}
		for rel in sorted(set(r1_h) | set(last_h)):
			old_s = ModuleBlobStore.read_blob_text(store_root, str(r1_h.get(rel) or '')) if r1_h.get(rel) else ''
			new_s = ModuleBlobStore.read_blob_text(store_root, str(last_h.get(rel) or '')) if last_h.get(rel) else None
			if None is new_s and None is not repo_p and (repo_p / rel).is_file():
				new_s = inside(repo_p, rel).read_text(encoding='utf-8', errors='replace')
			if None is not old_s and None is not new_s and old_s != new_s:
				lines = list(difflib.unified_diff(old_s.splitlines(), new_s.splitlines(), fromfile=f'r1/{rel}', tofile=f'cur/{rel}', lineterm=''))
				diffs[rel] = '\n'.join(lines[:StrategicPivotPackager.__MAX_DIFF_LINES])
		return diffs
	# @used-by :meth:`StrategicPivotPackager.prepare_with_options()`
	@staticmethod
	def __compact_prior_findings(index: Mapping[str, Any], artifact_key: str) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		low_key = artifact_key.casefold()
		for item in index.get('open_findings') or ():
			if not isinstance(item, Mapping) or 'open' != item.get('status'):
				continue
			fk = ConvergenceLedger.artifact_key(item.get('issue_url'), str(item.get('subject_kind') or 'design'), target_repo=item.get('target_repo'))
			if fk.casefold() == low_key:
				# 2026-12-30
				# "Extend strategic pivot workflow with advisory consultations and canonical authentication":
				# https://github.com/dmitry-ai/harness/issues/1311
				out.append({'id': item.get('id'), 'target': item.get('target'), 'symbol': item.get('symbol'), 'rule_id': item.get('rule_id'), 'violation_class': item.get('violation_class'), 'severity': item.get('severity'), 'description': str(item.get('description') or '')[:StrategicPivotPackager.__MAX_FINDING_CHARS]})
		return out
	# @used-by :meth:`StrategicPivotPackager.__load_primary_request()`
	@staticmethod
	def __extract_turn_request(fp: Path, want_parent: str | None) -> str | None:
		r: str | None = None
		if (not dfh_is_linked(fp)) and (not fp.name.endswith(('-active-context.json', '-checkpoint-recovery.json', '-trace-index.json'))):
			try:
				data = json.loads(fp.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				data = None
			if isinstance(data, dict):
				cid = str(data.get('conversation_id') or '').strip().lower()
				if None is want_parent or cid == want_parent:
					reqs = data.get('requests')
					if isinstance(reqs, list) and reqs and isinstance(reqs[-1], dict) and str(reqs[-1].get('text') or '').strip():
						# 2026-12-30
						# "Extend strategic pivot workflow with advisory consultations and canonical authentication":
						# https://github.com/dmitry-ai/harness/issues/1311
						r = str(reqs[-1]['text']).strip()[:StrategicPivotPackager.__MAX_REQUEST_CHARS]
		return r
	# @used-by :meth:`StrategicPivotPackager.prepare_with_options()`
	@staticmethod
	def __failed_boundary_class(entry: Mapping[str, Any], store_root: Path, index: Mapping[str, Any], artifact_key: str) -> str | None:
		r = str(entry.get('failed_boundary_class') or '').strip() or None
		if None is r:
			root_p = project_paths(store_root, exact_root=True).root.resolve()
			low_key = artifact_key.casefold()
			for pe in reversed(list((index.get('packages') or {}).values())):
				if not isinstance(pe, Mapping) or 'pivot' == pe.get('subject_kind') or (not pe.get('package')):
					continue
				pk = ConvergenceLedger.artifact_key(pe.get('issue_url'), str(pe.get('subject_kind') or 'design'), target_repo=pe.get('target_repo')).casefold()
				if pk != low_key:
					continue
				data = StrategicPivotPackager.__read_safe_json(root_p, str(pe['package']))
				sel = StrategicPivotPackager.__selected_alternative_class(data.get('declared_alternatives') if isinstance(data, Mapping) else None)
				if sel:
					r = sel
					break
		return r
	# @used-by :meth:`StrategicPivotPackager.prepare_with_options()`
	@staticmethod
	def __freeze_pivot_payload(store_root: Path, sess_root: Path, payload: dict[str, Any]) -> tuple[Path, str, str]:
		if sess_root != store_root:
			payload['session_root'] = sess_root.as_posix()
			payload['storage_root'] = store_root.as_posix()
		raw = json_data(payload)
		pkg_sha = hashlib.sha256(raw).hexdigest()
		root_p = project_paths(store_root, exact_root=True).root.resolve()
		pkg_path = ReviewIndexRepository.arch_dir(store_root) / 'packages' / f'pivot-{pkg_sha[:12]}.json'
		write_immutable_bytes(pkg_path, raw, diff_error='Immutable pivot package differs')
		return (pkg_path, pkg_path.resolve().relative_to(root_p).as_posix(), pkg_sha)
	# @used-by :meth:`StrategicPivotPackager.prepare_with_options()`
	# @used-by tests/241–260/259.py::T259::t9
	@staticmethod
	def __load_issue_body(issue_url: str | None, roots: tuple[Path, Path], repo_p: Path | None) -> str:
		r = str(IssueSpecHydrator.hydrate(issue_url, roots, repo_p) or '') if issue_url else ''
		if (not r) and issue_url and (m := StrategicPivotPackager.__ISSUE_URL_RE.search(issue_url)):
			slug, num = (m.group(1).replace('/', '__'), int(m.group(2)))
			# 2027-01-02
			# "Route compaction recovery and arch review lookups to V3 contours (Slice B4)":
			# https://github.com/dmitry-ai/harness/issues/1713
			cands = [(rt.resolve(), rel) for rt in dict.fromkeys(roots) for rel in (f'ꘖ/Ⰿ/♕/KB/Evidence/GitHub/{slug}/issue-{num}.json', f'ꘖ/KB/Evidence/GitHub/{slug}/issue-{num}.json', f'_/ꘖ/KB/Evidence/GitHub/{slug}/issue-{num}.json')]
			for root_p, rel in cands:
				data = StrategicPivotPackager.__read_safe_json(root_p, rel)
				nested = data.get('issue') if isinstance(data, Mapping) and isinstance(data.get('issue'), Mapping) else data
				if isinstance(nested, Mapping) and str(nested.get('body') or '').strip():
					r = str(nested['body']).strip()
					break
		return r
	# @used-by :meth:`StrategicPivotPackager.prepare_with_options()`
	@staticmethod
	def __load_primary_request(sess_root: Path, turn_request: str | None, parent_id: str) -> str:
		if isinstance(turn_request, str) and turn_request.strip():
			# 2026-12-30
			# "Extend strategic pivot workflow with advisory consultations and canonical authentication":
			# https://github.com/dmitry-ai/harness/issues/1311
			r = turn_request.strip()[:StrategicPivotPackager.__MAX_REQUEST_CHARS]
		else:
			tdir = project_paths(sess_root, exact_root=True).data_dir / 'turns'
			files = sorted(tdir.glob('*.json'), key=lambda p: p.stat().st_mtime, reverse=True) if tdir.is_dir() else []
			want = str(parent_id or '').strip().lower() or None
			r = next((txt for fp in files if None is not (txt := StrategicPivotPackager.__extract_turn_request(fp, want))), '') if want else ''
			if not r:
				r = next((txt for fp in files if None is not (txt := StrategicPivotPackager.__extract_turn_request(fp, None))), '')
		return r
	# @used-by :meth:`StrategicPivotPackager.__failed_boundary_class()`
	# @used-by :meth:`StrategicPivotPackager.__load_issue_body()`
	@staticmethod
	def __read_safe_json(root_p: Path, rel: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		try:
			cand = inside(root_p, rel)
			if (not dfh_is_linked(cand)) and cand.is_file():
				parsed = json.loads(cand.read_text(encoding='utf-8'))
				if isinstance(parsed, dict):
					r = parsed
		except (OSError, ValueError):
			r = None
		return r
	# @used-by :meth:`StrategicPivotPackager.__failed_boundary_class()`
	@staticmethod
	def __selected_alternative_class(alts: Any) -> str | None:
		r: str | None = None
		for alt in alts or ():
			if isinstance(alt, Mapping) and alt.get('boundary_class'):
				txt = str(alt.get('title') or alt.get('text') or '')
				if True is alt.get('selected') or StrategicPivotPackager.__SELECTED_ALT_RE.search(txt):
					r = str(alt['boundary_class']).strip()
					break
		return r
	# @used-by :meth:`StrategicPivotPackager.prepare_with_options()`
	@staticmethod
	def __register_pivot_package(store_root: Path, pkg_sha: str, pkg_rel: str, meta: Mapping[str, Any]) -> None:
		now_iso = datetime.now(timezone.utc).isoformat()
		# @used-by :meth:`StrategicPivotPackager.__register_pivot_package()`
		def _apply(idx: dict[str, Any]) -> tuple[None, bool]:
			pkgs = idx.setdefault('packages', {})
			# 2026-12-30
			# "Extend strategic pivot workflow with advisory consultations and canonical authentication":
			# https://github.com/dmitry-ai/harness/issues/1311
			pkgs[pkg_sha] = {'package': pkg_rel, 'state': ReviewPackageState.FROZEN, 'subject_kind': 'pivot', 'advisory': bool(meta.get('advisory')), 'artifact_key': meta.get('artifact_key'), 'issue_url': meta.get('issue_url'), 'target_repo': meta.get('repo_str'), 'parent_id': meta.get('parent_id'), 'created_at': now_iso}
			return (None, True)
		ReviewIndexRepository.locked_update(store_root, _apply)
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.prepare_pivot()`
	@staticmethod
	def prepare_pivot(root: Path, parent_id: str, *, issue_url: str | None=None, kind: str='code_diff', repo: Path | None=None, artifact_key: str | None=None, turn_request: str | None=None, platform: str | None=None, instance: str | None=None) -> dict[str, Any]:
		# 2026-12-30
		# "Extend strategic pivot workflow with advisory consultations and canonical authentication":
		# https://github.com/dmitry-ai/harness/issues/1311
		return StrategicPivotPackager.prepare_with_options(root, parent_id, {'artifact_key': artifact_key, 'instance': instance, 'issue_url': issue_url, 'kind': kind, 'platform': platform, 'repo': repo, 'turn_request': turn_request})
	# 2026-12-30
	# "Extend strategic pivot workflow with advisory consultations and canonical authentication":
	# https://github.com/dmitry-ai/harness/issues/1311
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.prepare_with_options()`
	# @used-by :meth:`StrategicPivotPackager.prepare_pivot()`
	# @used-by tests/141–160/158.py::T158::t2
	@staticmethod
	def prepare_with_options(root: Path, parent_id: str, options: Mapping[str, Any] | None=None) -> dict[str, Any]:
		opts = options if isinstance(options, Mapping) else {}
		advisory, repo = (bool(opts.get('advisory')), opts.get('repo'))
		issue_url, eff_kind = (opts.get('issue_url'), 'code_diff' if None is not repo else str(opts.get('kind') or 'code_diff'))
		tech_ctx = PivotPromptEnvelopeSpecification.validate_technical_context(opts.get('technical_context'))
		sess_root, store_root, repo_p = ReviewStorageRouter.resolve_prepare_roots(root, parent_id, kind=eff_kind, repo=repo, issue_url=issue_url, platform=opts.get('platform'), instance=opts.get('instance'))
		repo_str = repo_p.as_posix() if None is not repo_p else None
		key = str(opts['artifact_key']).strip() if opts.get('artifact_key') else ConvergenceLedger.artifact_key(issue_url, eff_kind, target_repo=repo_str)
		index = ReviewIndexRepository.load(store_root)
		entry = (index.get('convergence_ledgers') or {}).get(key) or {}
		payload: dict[str, Any] = {'schema_version': 1, 'subject_kind': 'pivot', 'advisory': advisory, 'artifact_kind': eff_kind, 'artifact_key': key, 'issue_url': issue_url, 'target_repo': repo_str, 'parent_id': parent_id, 'initial_base_commit_sha': entry.get('initial_base_commit_sha') or WorktreePivotResetter.merge_base_sha(repo_p), 'primary_request': StrategicPivotPackager.__load_primary_request(sess_root, opts.get('turn_request'), parent_id), 'issue_body': StrategicPivotPackager.__load_issue_body(issue_url, (store_root, sess_root), repo_p), 'failed_boundary_class': StrategicPivotPackager.__failed_boundary_class(entry, store_root, index, key), 'inter_round_diffs': StrategicPivotPackager.__build_inter_round_diffs(store_root, entry, repo_p), 'prior_findings': StrategicPivotPackager.__compact_prior_findings(index, key)}
		if None is not tech_ctx:
			payload['technical_context'] = tech_ctx
		pkg_path, pkg_rel, pkg_sha = StrategicPivotPackager.__freeze_pivot_payload(store_root, sess_root, payload)
		StrategicPivotPackager.__register_pivot_package(store_root, pkg_sha, pkg_rel, {'advisory': advisory, 'artifact_key': key, 'issue_url': issue_url, 'parent_id': parent_id, 'repo_str': repo_str})
		return {'valid': True, 'advisory': advisory, 'session_root': sess_root.as_posix(), 'storage_root': store_root.as_posix(), 'artifact_key': key, 'package': pkg_rel, 'package_abspath': pkg_path.resolve().as_posix(), 'package_sha256': pkg_sha, 'strategist_prompt': PivotPromptEnvelopeSpecification.build_prompt(store_root.as_posix(), pkg_rel)}
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.read_pivot_input()`
	@staticmethod
	def read_pivot_input(root: Path, package_ref: str, *, parent_id: str | None=None, reviewer_id: str | None=None, repo: Path | None=None) -> dict[str, Any]:
		store_root, sess_root, _pkg_p, pkg_rel, pkg_sha, pkg = ReviewStorageRouter.locate_package(root, package_ref, repo=repo, parent_id=parent_id)
		if 'pivot' != pkg.get('subject_kind') or (not Path(pkg_rel).name.startswith('pivot-')):
			raise ValueError(f'Target package is not a sterile pivot package: {pkg_rel}')
		return {'arch_pivot_input': 1, 'verified': True, 'project_root': store_root.as_posix(), 'session_root': sess_root.as_posix(), 'package': pkg_rel, 'package_sha256': pkg_sha, 'parent_id': parent_id or pkg.get('parent_id'), 'reviewer_id': reviewer_id, 'content': pkg}

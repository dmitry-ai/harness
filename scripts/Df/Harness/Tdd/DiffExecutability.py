# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.Tdd.CommentDiff import CommentDiff
from Df.Harness.Tdd.DiffContract import DiffContract
from Df.Harness.Tdd.MagentoDiffClassifier import MagentoDiffClassifier
from Df.Harness.Tdd.MechanicalExemption import MechanicalExemption
import os
import re
import subprocess
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# @used-by :mod:`agent_tools.tdd.diff_executability`
class DiffExecutability:
	DEFAULT_MAX_REPORTED_FILES = 50
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# 2026-12-29
	# "Delegate Magento clean-core and upstream-patch TDD exemptions via AppRegistry and index-only staged checks":
	# https://github.com/dmitry-ai/harness/issues/1228
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	NON_EXECUTABLE_CATEGORIES = frozenset({'canonical_win_adaptation', 'clean_core_restore', 'comment_only', 'literal_unicode_refactor', 'mechanical_exempt', 'member_order_refactor', 'non_code', 'one_shot_data_patch', 'unchanged', 'upstream_core_patch', 'whitespace_only', 'yoda_literal_refactor'})
	__NO_TESTS_SLOP_RE = re.compile(r'(?i)\b(?:hurry|faster|lazy|skip\s+tests?\s+(?:because|to\s+save)|bypass\s+(?:tdd|tests?|gate))\b')
	__NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
	# @used-by unused
	def classify(self, path: str | Path, old_text: str | None, new_text: str | None, *, repo_root: Path | None=None, message: str | None=None, project_root: Path | None=None) -> dict[str, Any]:
		cat = DiffExecutability.classify_text_diff(path, old_text, new_text, repo_root=repo_root, message=message, project_root=project_root)
		return {'category': cat, 'executable': cat not in DiffExecutability.NON_EXECUTABLE_CATEGORIES}
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`DiffExecutability.classify_git_range()`
	@staticmethod
	def __classify_diff_entry(blobs: dict[str, bytes | None], status: str, path_a: str, path_b: str | None, base_ref: str, head_ref: str, recipes: list[dict]) -> tuple[str, str]:
		target = path_b if None is not path_b else path_a
		cat = DiffExecutability.__classify_modified_entry(blobs, target, base_ref, head_ref, recipes) if 'M' == status else DiffExecutability.__classify_non_modified_entry(blobs, status, path_a, target, base_ref, head_ref)
		return (target, cat)
	# @used-by :meth:`DiffExecutability.classify_git_path()`
	@staticmethod
	def __classify_existing_git_path(repo: Path, fpath: Path, rel_posix: str, cur: str, message: str | None, project_root: Path | None) -> str:
		if not CodeClassifier.is_software_code_file(fpath, content=cur):
			r = 'non_code'
		else:
			# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
			# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
			head = GitBatchBlobReader.read_cached_head(repo, rel_posix)
			if head != cur:
				r = DiffExecutability.classify_text_diff(fpath, head, cur, repo_root=repo, message=message, project_root=project_root)
			else:
				r = DiffExecutability.__classify_last_commit_path(repo, rel_posix, cur, project_root)
		return r
	# @used-by :meth:`DiffExecutability.__classify_existing_git_path()`
	@staticmethod
	def __classify_last_commit_path(repo: Path, rel_posix: str, cur: str, project_root: Path | None) -> str:
		raw = CommentDiff.git_read_text(repo, ['log', '-n', '1', '--format=%H%x00%B', '--', f':(literal){rel_posix}'])
		sha, _, msg = (raw or '').partition('\x00')
		sha = sha.strip()
		if not sha:
			r = 'executable' if CodeClassifier.is_software_code_file(rel_posix) else 'non_code'
		else:
			# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
			prev_txt = GitBatchBlobReader.read_batch_text(repo, (f'{sha}^:{rel_posix}',))[f'{sha}^:{rel_posix}']
			r = DiffExecutability.classify_text_diff(repo / rel_posix, prev_txt, cur, repo_root=repo, message=msg, project_root=project_root)
		return r
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`DiffExecutability.__classify_diff_entry()`
	@staticmethod
	def __classify_modified_entry(blobs: dict[str, bytes | None], rel: str, base_ref: str, head_ref: str, recipes: list[dict]) -> str:
		old_txt = DiffExecutability.__decode_git_blob(blobs.get(f'{base_ref}:{rel}'))
		new_txt = DiffExecutability.__decode_git_blob(blobs.get(f'{head_ref}:{rel}'))
		if not CodeClassifier.is_software_code_file(rel, content=new_txt if None is not new_txt else old_txt):
			r = 'non_code'
		elif None is old_txt or None is new_txt:
			r = 'executable'
		else:
			cw = CommentDiff(rel, old_txt, new_txt).classify()
			# 2026-12-29
			# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
			# https://github.com/dmitry-ai/harness/issues/1247
			# 2026-12-31
			# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
			# https://github.com/dmitry-ai/harness/issues/1503
			from Df.Harness.Tdd.LiteralUnicodeRefactorSpecification import LiteralUnicodeRefactorSpecification
			if None is not cw:
				r = cw
			elif None is not (pr := LiteralUnicodeRefactorSpecification.classify_pure_refactor(rel, old_txt, new_txt)):
				r = pr
			elif recipes and MechanicalExemption.matches_any_recipes(old_txt, new_txt, recipes):
				r = 'mechanical_exempt'
			else:
				r = 'executable'
		return r
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`DiffExecutability.classify_text_diff()`
	@staticmethod
	def __classify_modified_text(path: str | Path, old_text: str, new_text: str, ctx: tuple[Path | None, str | None, Path | None]) -> str:
		cw = CommentDiff(path, old_text, new_text).classify()
		# 2026-12-29
		# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
		# https://github.com/dmitry-ai/harness/issues/1247
		# 2026-12-31
		# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
		# https://github.com/dmitry-ai/harness/issues/1503
		from Df.Harness.Tdd.LiteralUnicodeRefactorSpecification import LiteralUnicodeRefactorSpecification
		if None is not cw:
			r = cw
		elif None is not (pr := LiteralUnicodeRefactorSpecification.classify_pure_refactor(path, old_text, new_text)):
			r = pr
		elif None is not (mg := MagentoDiffClassifier.classify(path, (old_text, new_text), ctx[0], ctx[2])):
			r = mg
		elif MechanicalExemption.is_mechanical_diff_exempt(old_text, new_text, repo_root=ctx[0], message=ctx[1], project_root=ctx[2]):
			r = 'mechanical_exempt'
		else:
			r = 'executable'
		return r
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`DiffExecutability.__classify_diff_entry()`
	@staticmethod
	def __classify_non_modified_entry(blobs: dict[str, bytes | None], status: str, path_a: str, target: str, base_ref: str, head_ref: str) -> str:
		if status.startswith(('R', 'C')):
			is_code = DiffExecutability.__classify_single_blob(blobs, path_a, base_ref) or DiffExecutability.__classify_single_blob(blobs, target, head_ref)
		elif status in ('A', 'D'):
			is_code = DiffExecutability.__classify_single_blob(blobs, target, head_ref if 'A' == status else base_ref)
		else:
			is_code = CodeClassifier.is_software_code_file(target)
		return 'executable' if is_code else 'non_code'
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`DiffExecutability.__classify_non_modified_entry()`
	@staticmethod
	def __classify_single_blob(blobs: dict[str, bytes | None], rel: str, ref: str) -> bool:
		return CodeClassifier.is_software_code_file(rel, content=DiffExecutability.__decode_git_blob(blobs.get(f'{ref}:{rel}')))
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :meth:`DiffExecutability.classify_git_range()`
	@staticmethod
	def __collect_range_specs(entries: list[tuple[str, str, str | None]], base_ref: str, head_ref: str) -> list[str]:
		specs: list[str] = []
		for status, pa, pb in entries:
			target = pb if None is not pb else pa
			if 'M' == status:
				specs.extend((f'{base_ref}:{target}', f'{head_ref}:{target}'))
			elif status.startswith(('R', 'C')):
				specs.extend((f'{base_ref}:{pa}', f'{head_ref}:{target}'))
			elif 'A' == status:
				specs.append(f'{head_ref}:{target}')
			elif 'D' == status:
				specs.append(f'{base_ref}:{target}')
		return specs
	# @used-by :meth:`DiffExecutability.__classify_modified_entry()`
	# @used-by :meth:`DiffExecutability.__classify_single_blob()`
	# @used-by :meth:`DiffExecutability.__range_win_diff()`
	@staticmethod
	def __decode_git_blob(blob: bytes | None) -> str | None:
		r = None
		if None is not blob and b'\x00' not in blob:
			try:
				r = blob.decode('utf-8')
			except UnicodeDecodeError:
				r = None
		return r
	# @used-by :meth:`DiffExecutability.classify_git_range()`
	@staticmethod
	def __git_diff_entries(repo: Path, base_ref: str, head_ref: str) -> list[tuple[str, str, str | None]] | None:
		# 2026-12-30
		# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
		# https://github.com/dmitry-ai/harness/issues/1408
		raw = DiffExecutability.__git_read_bytes(repo, ['diff', '--cached', '--name-status', '-z', base_ref] if not head_ref else ['diff', '--name-status', '-z', f'{base_ref}..{head_ref}'])
		if None is raw:
			r = None
		else:
			parts = [p.decode('utf-8', errors='replace') for p in raw.split(b'\x00') if p]
			out: list[tuple[str, str, str | None]] = []
			idx = 0
			while idx < len(parts):
				status = parts[idx]
				if status.startswith(('R', 'C')) and idx + 2 < len(parts):
					out.append((status, parts[idx + 1], parts[idx + 2]))
					idx += 3
				elif idx + 1 < len(parts):
					out.append((status, parts[idx + 1], None))
					idx += 2
				else:
					break
			r = out
		return r
	# @used-by :meth:`DiffExecutability.__git_diff_entries()`
	@staticmethod
	def __git_read_bytes(repo: Path, args: list[str]) -> bytes | None:
		r = None
		if (repo / '.git').exists():
			proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}, timeout=30, check=False, creationflags=DiffExecutability.__NO_WINDOW)
			if 0 == proc.returncode:
				r = proc.stdout
		return r
	# @used-by :meth:`DiffExecutability.summarize_categories()`
	@staticmethod
	def __overall_classification(exec_files: list[str], counts: dict[str, int]) -> str:
		if exec_files:
			r = 'executable'
		elif not counts:
			r = 'unchanged'
		else:
			non_unch = [c for c in counts if 'unchanged' != c]
			r = non_unch[0] if 1 == len(non_unch) else ('unchanged' if not non_unch else 'mixed_non_executable')
		return r
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`DiffExecutability.classify_git_range()`
	@staticmethod
	def __range_win_diff(blobs: dict[str, bytes | None], status: str, target: str, refs: tuple[str, str]) -> tuple[str | None, str | None]:
		old_txt = DiffExecutability.__decode_git_blob(blobs.get(f'{refs[0]}:{target}')) if 'M' == status else None
		return (old_txt, DiffExecutability.__decode_git_blob(blobs.get(f'{refs[1]}:{target}')))
	# @used-by :meth:`DiffExecutability.classify_git_path()`
	@staticmethod
	def __read_current_git_text(repo: Path, fpath: Path, rel_posix: str, disk_text: str | None, use_index: bool) -> str | None:
		if None is not disk_text:
			r = disk_text
		elif use_index:
			# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
			r = GitBatchBlobReader.read_cached_index(repo, rel_posix)
		else:
			r = fpath.read_text(encoding='utf-8', errors='replace') if fpath.is_file() else None
		return r
	# @used-by :meth:`DiffExecutability.classify_git_range()`
	@staticmethod
	def __resolve_range_recipes(repo: Path, base_ref: str, head_ref: str, message: str | None, project_root: Path | None) -> list[dict]:
		if None is not message:
			r = MechanicalExemption.find_matching_recipes(repo, message=message, project_root=project_root)
		else:
			all_recipes = MechanicalExemption.find_matching_recipes(repo, project_root=project_root)
			# 2026-12-30
			# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
			# https://github.com/dmitry-ai/harness/issues/1408
			if (not all_recipes) or (not head_ref):
				r = []
			else:
				raw_msgs = CommentDiff.git_read_text(repo, ['log', '--format=%B%x00', f'{base_ref}..{head_ref}']) or ''
				msgs = [m.strip() for m in raw_msgs.split('\x00') if m.strip()]
				r = [rec for msg in msgs for rec in MechanicalExemption.find_matching_recipes(repo, message=msg, project_root=project_root)]
		return r
	# @used-by :func:`agent_tools.tdd.diff_executability.classify_git_path()`
	# @used-by :meth:`Df.Harness.Tdd.DiffContract.DiffContract.check_touched_mixed_commit_warning()`
	# @used-by :meth:`Df.Harness.Tdd.Exemption.Exemption.verify_staged_issue_urls()`
	# @used-by :meth:`DiffExecutability.is_git_path_non_executable()`
	# @used-by tests/1–20/6.py::T6::t8
	# @used-by tests/61–80/71.py::T71::t8
	@staticmethod
	def classify_git_path(repo_root: Path, rel_posix: str, *, disk_text: str | None=None, use_index: bool=False, message: str | None=None, project_root: Path | None=None) -> str:
		repo = Path(repo_root).resolve()
		fpath = repo / rel_posix
		cur = DiffExecutability.__read_current_git_text(repo, fpath, rel_posix, disk_text, use_index)
		if None is not cur:
			r = DiffExecutability.__classify_existing_git_path(repo, fpath, rel_posix, cur, message, project_root)
		else:
			# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
			from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
			if NonPyCodeStyleSpecification.is_upstream_magento_core_path(repo, rel_posix):
				r = 'clean_core_restore'
			else:
				is_code = CodeClassifier.is_software_code_file(fpath) or CodeClassifier.is_software_code_file(fpath, content=GitBatchBlobReader.read_cached_head(repo, rel_posix))
				r = 'executable' if is_code else 'non_code'
		return r
	# @used-by :func:`agent_tools.tdd.diff_executability.classify_git_range()`
	# @used-by :meth:`Df.Harness.Tdd.DiffContract.DiffContract.should_run_snapshot_canary()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.verify()`
	# @used-by :meth:`DiffExecutability.filter_substantive_commits()`
	# @used-by :meth:`DiffExecutability.filter_substantive_staged()`
	# @used-by :meth:`DiffExecutability.resolve_land_test_plan()`
	# @used-by tests/1–20/6.py::T6::t3
	# @used-by tests/61–80/71.py::T71::t13
	# @used-by tests/61–80/71.py::T71::t6
	# @used-by tests/61–80/71.py::T71::t8
	@staticmethod
	def classify_git_range(repo_root: Path, base_ref: str, head_ref: str='HEAD', *, message: str | None=None, project_root: Path | None=None) -> dict[str, Any]:
		repo = Path(repo_root).resolve()
		entries = DiffExecutability.__git_diff_entries(repo, base_ref, head_ref)
		if None is entries:
			r: dict[str, Any] = {'category_counts': {'executable': 1}, 'classification': 'executable', 'error': f'Failed to compute git diff for {base_ref}..{head_ref}', 'executable_files': ['<git_diff_error>'], 'file_categories': {}, 'is_executable': True, 'non_executable_files': []}
		else:
			recipes = DiffExecutability.__resolve_range_recipes(repo, base_ref, head_ref, message, project_root)
			# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
			specs = DiffExecutability.__collect_range_specs(entries, base_ref, head_ref)
			blobs = GitBatchBlobReader.read_batch_bytes(repo, specs) if specs else {}
			file_cats: dict[str, str] = {}
			for status, pa, pb in entries:
				target, cat = DiffExecutability.__classify_diff_entry(blobs, status, pa, pb, base_ref, head_ref, recipes)
				# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
				if 'executable' == cat and status in ('A', 'M'):
					mg = MagentoDiffClassifier.classify(target, DiffExecutability.__range_win_diff(blobs, status, target, (base_ref, head_ref)), repo, project_root)
					cat = mg if None is not mg else cat
				file_cats[target] = cat
			r = DiffExecutability.summarize_categories(file_cats)
		return r
	# @used-by :func:`agent_tools.tdd.diff_executability.classify_text_diff()`
	# @used-by :meth:`Df.Harness.Tdd.DiffContract.DiffContract.check_staged_mixed_commit_warning()`
	# @used-by :meth:`Df.Harness.Tdd.DiffContract.DiffContract.check_touched_mixed_commit_warning()`
	# @used-by :meth:`Df.Harness.Tdd.WriteClassificationReceipt.WriteClassificationReceipt.classify_write()`
	# @used-by :meth:`DiffExecutability.__classify_existing_git_path()`
	# @used-by :meth:`DiffExecutability.__classify_last_commit_path()`
	# @used-by :meth:`DiffExecutability.classify()`
	# @used-by :meth:`DiffExecutability.is_non_executable_diff()`
	# @used-by tests/121–140/128.py
	# @used-by tests/121–140/128.py::T128::t1
	# @used-by tests/121–140/131.py::T131::t6
	# @used-by tests/201–220/214.py::T214::t1
	# @used-by tests/201–220/214.py::T214::t8
	# @used-by tests/61–80/71.py::T71::t10
	# @used-by tests/61–80/71.py::T71::t11
	# @used-by tests/61–80/71.py::T71::t12
	# @used-by tests/61–80/71.py::T71::t5
	# @used-by tests/61–80/71.py::T71::t8
	@staticmethod
	def classify_text_diff(path: str | Path, old_text: str | None, new_text: str | None, *, repo_root: Path | None=None, message: str | None=None, project_root: Path | None=None) -> str:
		if not CodeClassifier.is_software_code_file(path, content=old_text if None is new_text else new_text):
			r = 'non_code'
		# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
		elif None is old_text or None is new_text:
			mg = MagentoDiffClassifier.classify(path, (old_text, new_text), repo_root, project_root)
			r = mg if None is not mg else 'executable'
		else:
			r = DiffExecutability.__classify_modified_text(path, old_text, new_text, (repo_root, message, project_root))
		return r
	# 2026-12-30
	# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
	# https://github.com/dmitry-ai/harness/issues/1408
	# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.__issue_committed_pair()`
	@staticmethod
	def filter_substantive_commits(repo_root: Path, raw_paths: frozenset[str], shas: tuple[str, ...]) -> frozenset[str]:
		skip = frozenset({'comment_only', 'unchanged', 'whitespace_only'})
		seen, non_comment = (set(), set())
		for sha in shas:
			for path, cat in (DiffExecutability.classify_git_range(repo_root, f'{sha}^', sha).get('file_categories') or {}).items():
				seen.add(path)
				if cat not in skip:
					non_comment.add(path)
		return frozenset((p for p in raw_paths if p not in seen or p in non_comment))
	# 2026-12-30
	# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
	# https://github.com/dmitry-ai/harness/issues/1408
	# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.__project_open_tail()`
	@staticmethod
	def filter_substantive_staged(repo_root: Path, staged_paths: frozenset[str]) -> frozenset[str]:
		skip = frozenset({'comment_only', 'unchanged', 'whitespace_only'})
		cats = DiffExecutability.classify_git_range(repo_root, 'HEAD', '').get('file_categories') or {}
		return frozenset((p for p in staged_paths if cats.get(p) not in skip))
	# @used-by :func:`agent_tools.tdd.diff_executability.format_land_diff_telemetry()`
	@staticmethod
	def format_land_diff_telemetry(plan: dict[str, Any] | None, *, max_files: int=DEFAULT_MAX_REPORTED_FILES) -> dict[str, Any]:
		if None is plan:
			r: dict[str, Any] = {}
		else:
			info = plan.get('diff_info') or {}
			cap = max(0, int(max_files))
			exec_files = sorted(info.get('executable_files') or ())
			non_exec = sorted(info.get('non_executable_files') or ())
			counts = dict(sorted((info.get('category_counts') or {}).items()))
			warn = DiffContract.detect_mixed_commit_warning(info)
			r = {'diff_category_counts': counts, 'diff_classification': info.get('classification'), 'executable_file_count': len(exec_files), 'executable_files': exec_files[:cap], 'mixed_commit_warning': warn, 'non_executable_file_count': len(non_exec), 'non_executable_files': non_exec[:cap], 'test_skip_reason': plan.get('test_skip_reason'), 'warnings': [warn['message']] if None is not warn else []}
		return r
	# @used-by :func:`agent_tools.tdd.diff_executability.is_git_path_non_executable()`
	# @used-by :meth:`Df.Harness.Tdd.Exemption.Exemption.is_git_path_exempt()`
	@staticmethod
	def is_git_path_non_executable(repo_root: Path, rel_posix: str, *, disk_text: str | None=None, use_index: bool=False, message: str | None=None, project_root: Path | None=None) -> bool:
		return DiffExecutability.classify_git_path(repo_root, rel_posix, disk_text=disk_text, use_index=use_index, message=message, project_root=project_root) in DiffExecutability.NON_EXECUTABLE_CATEGORIES
	# @used-by :func:`agent_tools.tdd.diff_executability.is_non_executable_diff()`
	# @used-by :meth:`Df.Harness.Tdd.Exemption.Exemption.is_diff_exempt()`
	# @used-by tests/121–140/131.py::T131::t6
	# @used-by tests/201–220/214.py::T214::t1
	# @used-by tests/201–220/214.py::T214::t8
	# @used-by tests/61–80/71.py::T71::t5
	@staticmethod
	def is_non_executable_diff(path: str | Path, old_text: str | None, new_text: str | None, *, repo_root: Path | None=None, message: str | None=None, project_root: Path | None=None) -> bool:
		return DiffExecutability.classify_text_diff(path, old_text, new_text, repo_root=repo_root, message=message, project_root=project_root) in DiffExecutability.NON_EXECUTABLE_CATEGORIES
	# @used-by :func:`agent_tools.tdd.diff_executability.resolve_land_test_plan()`
	# @used-by tests/121–140/131.py::T131::t6
	# @used-by tests/201–220/214.py::T214::t1
	# @used-by tests/201–220/214.py::T214::t8
	@staticmethod
	def resolve_land_test_plan(wt_path: Path, target_branch: str, *, run_tests: bool, no_tests_reason: str | None=None, project_root: Path | None=None, classify_range_fn=None) -> dict[str, Any]:
		fn = classify_range_fn if None is not classify_range_fn else DiffExecutability.classify_git_range
		diff_info = fn(wt_path, target_branch, 'HEAD', project_root=project_root)
		blocked_err: str | None = None
		# 2026-12-29
		# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
		# https://github.com/dmitry-ai/harness/issues/1247
		# 2026-12-31
		# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
		# https://github.com/dmitry-ai/harness/issues/1503
		from Df.Harness.Tdd.LiteralUnicodeRefactorSpecification import LiteralUnicodeRefactorSpecification
		needs_tests = bool(diff_info['is_executable']) or LiteralUnicodeRefactorSpecification.has_pure_refactor_counts(diff_info.get('category_counts'))
		if needs_tests:
			if run_tests:
				should_run, skip_reason = (True, None)
			else:
				ok_r, err_r = DiffExecutability.validate_no_tests_override_reason(no_tests_reason)
				should_run, skip_reason, blocked_err = (False, 'audited_no_tests_override' if ok_r else None, None if ok_r else err_r)
		else:
			should_run, skip_reason = (False, f"non_executable_diff:{diff_info['classification']}")
		return {'blocked_error': blocked_err, 'diff_info': diff_info, 'should_run_post_health': should_run, 'should_run_tests': should_run, 'test_skip_reason': skip_reason}
	# @used-by :func:`agent_tools.tdd.diff_executability._summarize_categories()`
	# @used-by :meth:`Df.Harness.Tdd.DiffContract.DiffContract.check_staged_mixed_commit_warning()`
	# @used-by :meth:`Df.Harness.Tdd.DiffContract.DiffContract.check_touched_mixed_commit_warning()`
	# @used-by :meth:`DiffExecutability.classify_git_range()`
	@staticmethod
	def summarize_categories(file_categories: dict[str, str]) -> dict[str, Any]:
		exec_files = sorted((p for p, c in file_categories.items() if c not in DiffExecutability.NON_EXECUTABLE_CATEGORIES))
		non_exec_files = sorted((p for p, c in file_categories.items() if c in DiffExecutability.NON_EXECUTABLE_CATEGORIES))
		counts: dict[str, int] = {}
		for cat in file_categories.values():
			counts[cat] = counts.get(cat, 0) + 1
		return {'category_counts': dict(sorted(counts.items())), 'classification': DiffExecutability.__overall_classification(exec_files, counts), 'executable_files': exec_files, 'file_categories': dict(sorted(file_categories.items())), 'is_executable': bool(exec_files), 'non_executable_files': non_exec_files}
	# @used-by :func:`agent_tools.tdd.diff_executability.validate_no_tests_override_reason()`
	# @used-by :meth:`DiffExecutability.resolve_land_test_plan()`
	@staticmethod
	def validate_no_tests_override_reason(reason: str | None) -> tuple[bool, str | None]:
		cleaned = ' '.join((reason or '').strip().split())
		if 30 > len(cleaned):
			r: tuple[bool, str | None] = (False, 'Using --no-tests on an executable diff requires an audited --no-tests-reason (>= 30 characters).')
		elif DiffExecutability.__NO_TESTS_SLOP_RE.search(cleaned):
			r = (False, 'Audited --no-tests-reason cannot be a test-bypass excuse; explain the concrete external verification basis.')
		else:
			r = (True, None)
		return r

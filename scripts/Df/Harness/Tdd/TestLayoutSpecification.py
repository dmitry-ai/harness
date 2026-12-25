# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
import os
import re
class TestLayoutSpecification:
	BUCKET_SIZE = 20
	DEFAULT_PATTERN = 'test_*.py'
	PYTEST_CLASSES_GLOB = 'Test* T[1-9]*'
	PYTEST_FILES_GLOB = 'test_*.py [1-9]*.py'
	SKIP_DIRS = frozenset({'.git', '.pytest_cache', '.venv', '__pycache__', 'live', 'node_modules', 'venv', '\ua616', '\ua66e', '\U0001f56e'})
	__BUCKET_RE = re.compile(r'^([1-9][0-9]*)\u2013([1-9][0-9]*)$')
	__NUM_STEM_RE = re.compile(r'^[1-9][0-9]*$')
	# @used-by :meth:`TestLayoutSpecification.__discover_default()`
	@staticmethod
	def __bucket_files(bucket_dir: Path) -> list[Path]:
		return [fp.resolve() for fp in sorted(bucket_dir.glob('*.py')) if fp.is_file() and TestLayoutSpecification.is_valid_bucket_pair(bucket_dir.name, fp.stem)]
	# @used-by :meth:`TestLayoutSpecification.discover_test_files()`
	@staticmethod
	def __discover_default(root: Path, *, include_live: bool) -> list[Path]:
		out = TestLayoutSpecification.__bucket_files(root) if TestLayoutSpecification.is_bucket_dir_name(root.name) else []
		for child in sorted(root.iterdir()):
			if child.is_dir() and child.name not in TestLayoutSpecification.SKIP_DIRS and TestLayoutSpecification.is_bucket_dir_name(child.name):
				out.extend(TestLayoutSpecification.__bucket_files(child))
		skip = TestLayoutSpecification.SKIP_DIRS - ({'live'} if include_live else set())
		out.extend((fp.resolve() for fp in sorted(root.rglob('test_*.py')) if fp.is_file() and (not TestLayoutSpecification.__is_in_skipped_dir(fp, root, skip))))
		return sorted(dict.fromkeys(out), key=lambda p: p.relative_to(root).as_posix())
	# @used-by :meth:`TestLayoutSpecification.__discover_default()`
	# @used-by :meth:`TestLayoutSpecification.can_collapse_pytest_dir()`
	# @used-by :meth:`TestLayoutSpecification.discover_test_files()`
	@staticmethod
	def __is_in_skipped_dir(fp: Path, root: Path, skip: frozenset[str]) -> bool:
		return any((pt in skip for pt in fp.relative_to(root).parts[:-1]))
	# @used-by :meth:`TestLayoutSpecification.can_collapse_pytest_dir()`
	@staticmethod
	def __is_pytest_candidate_name(name: str) -> bool:
		return name.startswith('test_') or name.endswith('_test.py') or ('1' <= name[:1] <= '9')
	# @used-by :meth:`TestLayoutSpecification.is_discoverable_test_rel()`
	# @used-by :meth:`TestLayoutSpecification.parse_numbered_rel()`
	@staticmethod
	def __tail_after_tests(norm_rel: str) -> tuple[str, ...]:
		parts = tuple((p for p in norm_rel.replace('\\', '/').lstrip('./').split('/') if p and '.' != p))
		idx = max((i for i, p in enumerate(parts) if 'tests' == p.lower()), default=-1)
		return parts[idx + 1:] if 0 <= idx else parts
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_03_test_layout_specification_validates_journal_buckets_and_helpers()`
	@staticmethod
	def bucket_for_number(num: int) -> str:
		val = int(num)
		if 1 > val:
			raise ValueError(f'Test number must be >= 1, got {num}')
		start = ((val - 1) // TestLayoutSpecification.BUCKET_SIZE) * TestLayoutSpecification.BUCKET_SIZE + 1
		return f'{start}\u2013{start + TestLayoutSpecification.BUCKET_SIZE - 1}'
	# @used-by :meth:`Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.__target_args()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_05_bucket_root_collapse_guard_unittest_fallback_and_unquoted_git_paths()`
	@staticmethod
	def can_collapse_pytest_dir(tests_dir: Path, modules: Sequence[Path]) -> bool:
		root = Path(tests_dir).resolve()
		std = set(TestLayoutSpecification.discover_test_files(root))
		if (not std) or std != {m.resolve() for m in modules}:
			r = False
		else:
			r = not any((fp.is_file() and (not TestLayoutSpecification.__is_in_skipped_dir(fp, root, TestLayoutSpecification.SKIP_DIRS)) and TestLayoutSpecification.__is_pytest_candidate_name(fp.name) and (fp.resolve() not in std) for fp in root.rglob('*.py')))
		return r
	# @used-by :meth:`Df.Harness.Git.LandBootstrapPolicy.LandBootstrapPolicy.select_plan()`
	@staticmethod
	def classify_land_test_rel(rel_path: str | Path) -> tuple[str, str] | None:
		parts = tuple((p for p in str(rel_path or '').replace('\\', '/').lstrip('./').split('/') if p))
		r: tuple[str, str] | None = None
		if 3 == len(parts) and 'tests' == parts[0] and 'live' == parts[1] and parts[2].startswith('test_') and parts[2].endswith('.py'):
			r = ('live', parts[2])
		elif 2 == len(parts) and 'tests' == parts[0] and parts[1].startswith('test_') and parts[1].endswith('.py'):
			r = ('tier1', parts[1])
		elif 3 == len(parts) and 'tests' == parts[0] and parts[2].endswith('.py') and TestLayoutSpecification.is_valid_bucket_pair(parts[1], parts[2][:-3]):
			r = ('tier1', f'{parts[1]}/{parts[2]}')
		return r
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_added_cov_suite()`
	# @used-by :meth:`Df.Harness.Tdd.DiffCoverage.DiffCoverage.select_targeted_test_modules()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.discover_modules()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.discover_modules()`
	# @used-by :meth:`TestLayoutSpecification.can_collapse_pytest_dir()`
	# @used-by :meth:`TestLayoutSpecification.has_discoverable_tests()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_04_runners_bootstrap_diff_cov_and_xref_verifier_discover_numbered_buckets()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_05_bucket_root_collapse_guard_unittest_fallback_and_unquoted_git_paths()`
	@staticmethod
	def discover_test_files(tests_dir: Path | str, *, pattern: str=DEFAULT_PATTERN, include_live: bool=False) -> list[Path]:
		root = Path(tests_dir).resolve()
		if TestLayoutSpecification.DEFAULT_PATTERN == pattern:
			r = TestLayoutSpecification.__discover_default(root, include_live=include_live)
		else:
			skip = TestLayoutSpecification.SKIP_DIRS - ({'live'} if include_live else set())
			r = sorted((p.resolve() for p in root.rglob(pattern) if p.is_file() and (not TestLayoutSpecification.__is_in_skipped_dir(p, root, skip))), key=lambda p: p.relative_to(root).as_posix())
		return r
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_03_test_layout_specification_validates_journal_buckets_and_helpers()`
	@staticmethod
	def expected_class_name(num: int) -> str:
		return f'T{int(num)}'
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_04_runners_bootstrap_diff_cov_and_xref_verifier_discover_numbered_buckets()`
	@staticmethod
	def has_discoverable_tests(tests_dir: Path | str) -> bool:
		p = Path(tests_dir)
		return p.is_dir() and bool(TestLayoutSpecification.discover_test_files(p))
	# @used-by :meth:`TestLayoutSpecification.__discover_default()`
	# @used-by :meth:`TestLayoutSpecification.is_tests_root_dir()`
	# @used-by :meth:`TestLayoutSpecification.is_valid_bucket_pair()`
	# @used-by :meth:`TestLayoutSpecification.resolve_repo_root()`
	@staticmethod
	def is_bucket_dir_name(bucket_name: str) -> bool:
		m = TestLayoutSpecification.__BUCKET_RE.match(str(bucket_name or ''))
		r = False
		if None is not m:
			lo, hi = (int(m.group(1)), int(m.group(2)))
			r = (1 == (lo % TestLayoutSpecification.BUCKET_SIZE)) and ((lo + TestLayoutSpecification.BUCKET_SIZE - 1) == hi)
		return r
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_03_test_layout_specification_validates_journal_buckets_and_helpers()`
	@staticmethod
	def is_discoverable_test_rel(rel_path: str | Path, *, include_live: bool=False) -> bool:
		tail = TestLayoutSpecification.__tail_after_tests(str(rel_path or ''))
		if not tail or (not tail[-1].endswith('.py')):
			r = False
		elif 2 == len(tail) and TestLayoutSpecification.is_valid_bucket_pair(tail[0], tail[1][:-3]):
			r = True
		else:
			skip = TestLayoutSpecification.SKIP_DIRS - ({'live'} if include_live else set())
			r = tail[-1].startswith('test_') and (not any((pt in skip for pt in tail[:-1])))
		return r
	# @used-by :meth:`Df.Harness.Git.LandBootstrapPolicy.LandBootstrapPolicy.__fallback_cov_run()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__select_preflight_tests()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_04_runners_bootstrap_diff_cov_and_xref_verifier_discover_numbered_buckets()`
	@staticmethod
	def is_live_test_path(cand: Path, tests_root: Path) -> bool:
		res_c, res_t = (cand.resolve(), tests_root.resolve())
		return (not res_c.is_relative_to(res_t)) or ('live' in res_c.relative_to(res_t).parts[:-1])
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__resolve_tests_dir()`
	@staticmethod
	def is_tests_root_dir(base: Path) -> bool:
		return any(base.glob('test_*.py')) or any((d.is_dir() and TestLayoutSpecification.is_bucket_dir_name(d.name) for d in base.iterdir()))
	# @used-by :meth:`TestLayoutSpecification.__bucket_files()`
	# @used-by :meth:`TestLayoutSpecification.classify_land_test_rel()`
	# @used-by :meth:`TestLayoutSpecification.is_discoverable_test_rel()`
	# @used-by :meth:`TestLayoutSpecification.parse_numbered_rel()`
	# @used-by :meth:`TestLayoutSpecification.resolve_xref_test_target()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_03_test_layout_specification_validates_journal_buckets_and_helpers()`
	@staticmethod
	def is_valid_bucket_pair(bucket_name: str, stem: str) -> bool:
		m = TestLayoutSpecification.__BUCKET_RE.match(str(bucket_name or ''))
		r = False
		if TestLayoutSpecification.is_bucket_dir_name(bucket_name) and None is not m and None is not TestLayoutSpecification.__NUM_STEM_RE.match(str(stem or '')):
			r = int(m.group(1)) <= int(stem) <= int(m.group(2))
		return r
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.discover_modules()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.discover_modules()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_04_runners_bootstrap_diff_cov_and_xref_verifier_discover_numbered_buckets()`
	@staticmethod
	def matches_module_filters(mod_path: Path, base_dir: Path, filters: Sequence[str] | None) -> bool:
		norm = [str(f).strip().replace('\\', '/').lower() for f in (filters or ()) if str(f).strip()]
		if not norm:
			r = True
		else:
			rel = mod_path.resolve().relative_to(base_dir.resolve()).as_posix().lower()
			name, stem = (mod_path.name.lower(), mod_path.stem.lower())
			r = any((flt in (rel, name, stem) or rel.endswith('/' + flt) or flt.endswith('/' + rel) for flt in norm))
		return r
	# @used-by :meth:`Df.Harness.Git.LandBootstrapPolicy.LandBootstrapPolicy.__fallback_cov_run()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_added_cov_suite()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_preflight_cov()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_04_runners_bootstrap_diff_cov_and_xref_verifier_discover_numbered_buckets()`
	@staticmethod
	def module_selector(mod_path: Path, tests_root: Path) -> str:
		res_m, res_t = (mod_path.resolve(), tests_root.resolve())
		return res_m.relative_to(res_t).as_posix() if res_m.is_relative_to(res_t) else mod_path.name
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_03_test_layout_specification_validates_journal_buckets_and_helpers()`
	@staticmethod
	def parse_numbered_rel(rel_path: str | Path) -> tuple[str, int] | None:
		tail = TestLayoutSpecification.__tail_after_tests(str(rel_path or ''))
		r: tuple[str, int] | None = None
		if 2 == len(tail) and tail[1].endswith('.py') and TestLayoutSpecification.is_valid_bucket_pair(tail[0], tail[1][:-3]):
			r = (tail[0], int(tail[1][:-3]))
		return r
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__emit_test_receipt()`
	# @used-by :meth:`Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.run()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__emit_receipt()`
	# @used-by :meth:`TestLayoutSpecification.unittest_pythonpath()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_05_bucket_root_collapse_guard_unittest_fallback_and_unquoted_git_paths()`
	@staticmethod
	def resolve_repo_root(tests_or_sub_dir: Path) -> Path:
		cur = Path(tests_or_sub_dir).resolve()
		if 'tests' == cur.name:
			r = cur.parent
		elif 'tests' == cur.parent.name and ('live' == cur.name or TestLayoutSpecification.is_bucket_dir_name(cur.name)):
			r = cur.parents[1]
		else:
			r = cur
		return r
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__resolve_sphinx_target()`
	@staticmethod
	def resolve_xref_test_target(tests_dir: Path, parts: Sequence[str]) -> Path | None:
		r: Path | None = None
		if parts and parts[0].startswith('test_'):
			r = next((p for p in (tests_dir / f'{parts[0]}.py', tests_dir / 'live' / f'{parts[0]}.py') if p.is_file()), None)
		elif 2 <= len(parts) and TestLayoutSpecification.is_valid_bucket_pair(parts[0], parts[1]):
			cand = tests_dir / parts[0] / f'{parts[1]}.py'
			r = cand if cand.is_file() else None
		return r
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__spawn_and_wait_module()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__execute_module_proc()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_05_bucket_root_collapse_guard_unittest_fallback_and_unquoted_git_paths()`
	@staticmethod
	def unittest_pythonpath(tests_dir: Path, base_pp: str='') -> str:
		cur = Path(tests_dir).resolve()
		repo = TestLayoutSpecification.resolve_repo_root(cur)
		t_root = (repo / 'tests') if repo != cur else cur
		entries = [str(p) for p in (t_root, repo / 'scripts') if p.is_dir()]
		if base_pp:
			entries.append(base_pp)
		return os.pathsep.join(dict.fromkeys(entries))

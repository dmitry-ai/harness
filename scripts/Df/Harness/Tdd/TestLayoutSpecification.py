# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import os
import re
class TestLayoutSpecification:
	BUCKET_SIZE = 20
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	DEFAULT_PATTERN = '[1-9]*.py'
	HELPER_METHOD_RE = re.compile(r'^_{1,2}[a-z][a-z0-9_]*(?<!__)$')
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	INFRA_TEST_TAILS = frozenset({'conftest.py', 'git_fixture_cache.py'})
	PYTEST_CLASSES_GLOB = 'T[1-9]*'
	PYTEST_FILES_GLOB = '[1-9]*.py'
	PYTEST_FUNCTIONS_GLOB = 't[1-9]*'
	SKIP_DIRS = frozenset({'.git', '.pytest_cache', '.venv', '__pycache__', 'live', 'node_modules', 'venv', '\ua616', '\ua66e', '\U0001f56e'})
	TEST_CLASS_RE = re.compile(r'^T[1-9][0-9]*$')
	TEST_METHOD_RE = re.compile(r'^t[1-9][0-9]*$')
	__BUCKET_RE = re.compile(r'^([1-9][0-9]*)\u2013([1-9][0-9]*)$')
	__NUM_STEM_RE = re.compile(r'^[1-9][0-9]*$')
	__PYTEST_SKIP_DIRS = frozenset({'.git', '.pytest_cache', '.venv', '__pycache__', 'node_modules', 'venv'})
	# @used-by :meth:`TestLayoutSpecification.__discover_default()`
	@staticmethod
	def __bucket_files(bucket_dir: Path, *, bucket_name: str | None=None) -> tuple[list[Path], bool]:
		# 2026-12-28
		# "Use os.scandir in TestLayoutSpecification bucket discovery":
		# https://github.com/dmitry-ai/harness/issues/1150
		bn, out, linked = (bucket_dir.name if None is bucket_name else bucket_name, [], False)
		with os.scandir(bucket_dir) as it:
			entries = sorted(it, key=lambda d: d.name)
		for e in entries:
			if e.name.endswith('.py') and e.is_file() and TestLayoutSpecification.is_valid_bucket_pair(bn, e.name[:-3]):
				is_lnk = TestLayoutSpecification.__entry_is_link(e)
				linked = linked or is_lnk
				out.append(Path(e.path).resolve() if is_lnk else bucket_dir / e.name)
		return (out, linked)
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :meth:`TestLayoutSpecification.discover_test_files()`
	@staticmethod
	def __discover_default(root: Path, *, include_live: bool=False) -> list[Path]:
		_ = include_live
		out, has_link = TestLayoutSpecification.__bucket_files(root) if TestLayoutSpecification.is_bucket_dir_name(root.name) else ([], False)
		# 2026-12-28
		# "Use os.scandir in TestLayoutSpecification bucket discovery":
		# https://github.com/dmitry-ai/harness/issues/1150
		with os.scandir(root) as it:
			entries = sorted(it, key=lambda d: d.name)
		for e in entries:
			if e.name not in TestLayoutSpecification.SKIP_DIRS and TestLayoutSpecification.is_bucket_dir_name(e.name) and e.is_dir():
				is_lnk = TestLayoutSpecification.__entry_is_link(e)
				b_files, b_lnk = TestLayoutSpecification.__bucket_files(Path(e.path).resolve() if is_lnk else root / e.name, bucket_name=e.name)
				has_link = has_link or is_lnk or b_lnk
				out.extend(b_files)
		dedup = list(dict.fromkeys(out))
		return sorted(dedup, key=lambda p: p.relative_to(root).as_posix() if p.is_relative_to(root) else p.as_posix()) if has_link else dedup
	# 2026-12-28
	# "Use os.scandir in TestLayoutSpecification bucket discovery":
	# https://github.com/dmitry-ai/harness/issues/1150
	# @used-by :meth:`TestLayoutSpecification.__bucket_files()`
	# @used-by :meth:`TestLayoutSpecification.__discover_default()`
	@staticmethod
	def __entry_is_link(entry: os.DirEntry[str]) -> bool:
		return entry.is_symlink() or (hasattr(entry, 'is_junction') and entry.is_junction())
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
	# @used-by :meth:`Df.Harness.Git.TestModuleRelocator.TestModuleRelocator.target_rel_for()`
	@staticmethod
	def bucket_for_number(num: int) -> str:
		val = int(num)
		if 1 > val:
			raise ValueError(f'Test number must be >= 1, got {num}')
		start = ((val - 1) // TestLayoutSpecification.BUCKET_SIZE) * TestLayoutSpecification.BUCKET_SIZE + 1
		return f'{start}\u2013{start + TestLayoutSpecification.BUCKET_SIZE - 1}'
	# @used-by :meth:`Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.__target_args()`
	# @used-by tests/1–20/1.py::T1::t9
	@staticmethod
	def can_collapse_pytest_dir(tests_dir: Path, modules: Sequence[Path]) -> bool:
		root = Path(tests_dir).resolve()
		std = set(TestLayoutSpecification.discover_test_files(root))
		if (not std) or std != {m.resolve() for m in modules}:
			r = False
		else:
			r = not any((fp.is_file() and (not TestLayoutSpecification.__is_in_skipped_dir(fp, root, TestLayoutSpecification.__PYTEST_SKIP_DIRS)) and TestLayoutSpecification.__is_pytest_candidate_name(fp.name) and (fp.resolve() not in std) for fp in root.rglob('*.py')))
		return r
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestStructureHeaderCheck.TestStructureHeaderCheck.evaluate()`
	# @used-by tests/1–20/1.py::T1::t9
	@staticmethod
	def classify_land_test_rel(rel_path: str | Path) -> tuple[str, str] | None:
		parts = tuple((p for p in str(rel_path or '').replace('\\', '/').lstrip('./').split('/') if p))
		r: tuple[str, str] | None = None
		if 3 == len(parts) and 'tests' == parts[0] and parts[2].endswith('.py') and TestLayoutSpecification.is_valid_bucket_pair(parts[1], parts[2][:-3]):
			r = ('tier1', f'{parts[1]}/{parts[2]}')
		return r
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :func:`Df.Harness.lib.env_isolation_ops.dfh_audit_metadata_test_env_isolation()`
	# @used-by :meth:`Df.Harness.Git.TestModuleRelocator.TestModuleRelocator.next_free_number()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_added_cov_suite()`
	# @used-by :meth:`Df.Harness.Tdd.DiffCoverage.DiffCoverage.select_targeted_test_modules()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.discover_modules()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.discover_modules()`
	# @used-by :meth:`TestLayoutSpecification.can_collapse_pytest_dir()`
	# @used-by :meth:`TestLayoutSpecification.has_discoverable_tests()`
	# @used-by tests/1–20/1.py::T1::t9
	# @used-by tests/1–20/19.py::T19::t13
	# @used-by tests/1–20/19.py::T19::t14
	@staticmethod
	def discover_test_files(tests_dir: Path | str, *, pattern: str=DEFAULT_PATTERN, include_live: bool=False) -> list[Path]:
		root = Path(tests_dir).resolve()
		if pattern in (TestLayoutSpecification.DEFAULT_PATTERN, 'test_*.py'):
			r = TestLayoutSpecification.__discover_default(root, include_live=include_live)
		else:
			skip = TestLayoutSpecification.SKIP_DIRS - ({'live'} if include_live else set())
			r = sorted((p.resolve() for p in root.rglob(pattern) if p.is_file() and (not TestLayoutSpecification.__is_in_skipped_dir(p, root, skip))), key=lambda p: p.relative_to(root).as_posix())
		return r
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestStructureHeaderCheck.TestStructureHeaderCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Git.TestModuleRelocator.TestModuleRelocator.relocate_source()`
	# @used-by :meth:`TestLayoutSpecification.is_numbered_test_method()`
	@staticmethod
	def expected_class_name(num: int) -> str:
		return f'T{int(num)}'
	# @used-by unused
	@staticmethod
	def has_discoverable_tests(tests_dir: Path | str) -> bool:
		p = Path(tests_dir)
		return p.is_dir() and bool(TestLayoutSpecification.discover_test_files(p))
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestStructureHeaderCheck.TestStructureHeaderCheck.__is_forbidden_dynamic_target()`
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
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by tests/1–20/1.py::T1::t9
	@staticmethod
	def is_discoverable_test_rel(rel_path: str | Path, *, include_live: bool=False) -> bool:
		_ = include_live
		tail = TestLayoutSpecification.__tail_after_tests(str(rel_path or ''))
		return 2 == len(tail) and tail[1].endswith('.py') and TestLayoutSpecification.is_valid_bucket_pair(tail[0], tail[1][:-3])
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestQualityHygieneCheck.TestQualityHygieneCheck.__assert_helpers()`
	# @used-by :meth:`TestLayoutSpecification.is_valid_method_name()`
	# @used-by tests/1–20/1.py::T1::t2
	@staticmethod
	def is_helper_method_name(name: str) -> bool:
		return None is not TestLayoutSpecification.HELPER_METHOD_RE.match(str(name or ''))
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestQualityHygieneCheck.TestQualityHygieneCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestStructureHeaderCheck.TestStructureHeaderCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestSubprocessGuardCheck.TestSubprocessGuardCheck.evaluate()`
	@staticmethod
	def is_infra_test_tail(tail: str | None) -> bool:
		return str(tail or '') in TestLayoutSpecification.INFRA_TEST_TAILS
	# @used-by unused
	@staticmethod
	def is_live_test_path(cand: Path, tests_root: Path) -> bool:
		res_c, res_t = (cand.resolve(), tests_root.resolve())
		return (not res_c.is_relative_to(res_t)) or ('live' in res_c.relative_to(res_t).parts[:-1])
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__add_method_framework_edges()`
	# @used-by tests/1–20/1.py::T1::t2
	@staticmethod
	def is_numbered_test_method(class_name: str, method_name: str, rel_path: str | Path) -> bool:
		parsed = TestLayoutSpecification.parse_numbered_rel(rel_path)
		return None is not parsed and TestLayoutSpecification.expected_class_name(parsed[1]) == str(class_name or '') and TestLayoutSpecification.is_test_method_name(method_name)
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :func:`conftest.install_numbered_test_loader()`
	# @used-by :meth:`Df.Harness.TestRunner.UnittestDurationRunner.UnittestDurationRunner.__numbered_case_names()`
	# @used-by tests/1–20/1.py::T1::t2
	@staticmethod
	def is_test_class_name(name: str) -> bool:
		return None is not TestLayoutSpecification.TEST_CLASS_RE.match(str(name or ''))
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :func:`Df.Harness.lib.env_isolation_ops._audit_test_function()`
	# @used-by :func:`conftest.install_numbered_test_loader()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestQualityHygieneCheck.TestQualityHygieneCheck.__check_tree()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestStructureHeaderCheck.TestStructureHeaderCheck.__check_methods()`
	# @used-by :meth:`Df.Harness.TestRunner.UnittestDurationRunner.UnittestDurationRunner.__numbered_case_names()`
	# @used-by :meth:`TestLayoutSpecification.is_numbered_test_method()`
	# @used-by :meth:`TestLayoutSpecification.is_valid_method_name()`
	# @used-by tests/1–20/1.py::T1::t2
	@staticmethod
	def is_test_method_name(name: str) -> bool:
		return None is not TestLayoutSpecification.TEST_METHOD_RE.match(str(name or ''))
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__resolve_tests_dir()`
	@staticmethod
	def is_tests_root_dir(base: Path) -> bool:
		return any((d.is_dir() and TestLayoutSpecification.is_bucket_dir_name(d.name) for d in base.iterdir()))
	# @used-by :meth:`TestLayoutSpecification.__bucket_files()`
	# @used-by :meth:`TestLayoutSpecification.classify_land_test_rel()`
	# @used-by :meth:`TestLayoutSpecification.is_discoverable_test_rel()`
	# @used-by :meth:`TestLayoutSpecification.parse_numbered_rel()`
	# @used-by :meth:`TestLayoutSpecification.resolve_xref_test_target()`
	@staticmethod
	def is_valid_bucket_pair(bucket_name: str, stem: str) -> bool:
		m = TestLayoutSpecification.__BUCKET_RE.match(str(bucket_name or ''))
		r = False
		if TestLayoutSpecification.is_bucket_dir_name(bucket_name) and None is not m and None is not TestLayoutSpecification.__NUM_STEM_RE.match(str(stem or '')):
			r = int(m.group(1)) <= int(stem) <= int(m.group(2))
		return r
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestStructureHeaderCheck.TestStructureHeaderCheck.__check_methods()`
	# @used-by tests/1–20/1.py::T1::t2
	@staticmethod
	def is_valid_method_name(name: str) -> bool:
		return TestLayoutSpecification.is_test_method_name(name) or TestLayoutSpecification.is_helper_method_name(name)
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.discover_modules()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.discover_modules()`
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
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__missing_regression_test_error()`
	# @used-by tests/61–80/70.py::T70::t11
	@staticmethod
	def missing_harness_regression_test_error(main_repo: Path, wt_path: Path, plan: Mapping[str, Any]) -> str | None:
		r: str | None = None
		if plan.get('should_run_tests') and (wt_path / 'tests').is_dir():
			from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
			if 'dmitry-ai/harness' == str(EvidenceWorkspace.origin_repo_slug(main_repo) or '').strip().lower():
				exec_files = list((plan.get('diff_info') or {}).get('executable_files') or ())
				prod_scripts = [p for p in exec_files if p.startswith('scripts/')]
				if prod_scripts and (not any((p.startswith('tests/') for p in exec_files))):
					r = f"Executable production diff under scripts/ in dmitry-ai/harness ({', '.join(prod_scripts[:5])}) adds or updates zero executable tests under tests/; add a regression test before landing."
		return r
	# @used-by :func:`Df.Harness.lib.env_isolation_ops.dfh_audit_metadata_test_env_isolation()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_preflight_cov()`
	# @used-by tests/1–20/19.py::T19::t13
	# @used-by tests/1–20/19.py::T19::t14
	@staticmethod
	def module_selector(mod_path: Path, tests_root: Path) -> str:
		# 2026-12-28
		# "Use os.scandir in TestLayoutSpecification bucket discovery":
		# https://github.com/dmitry-ai/harness/issues/1150
		if mod_path.is_absolute() and tests_root.is_absolute() and ('..' not in mod_path.parts) and ('..' not in tests_root.parts) and (not mod_path.is_symlink()) and mod_path.is_relative_to(tests_root):
			r = mod_path.relative_to(tests_root).as_posix()
		else:
			res_m, res_t = (mod_path.resolve(), tests_root.resolve())
			r = res_m.relative_to(res_t).as_posix() if res_m.is_relative_to(res_t) else mod_path.name
		return r
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestStructureHeaderCheck.TestStructureHeaderCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Git.TestModuleRelocator.TestModuleRelocator.is_relocatable_test_rel()`
	# @used-by :meth:`Df.Harness.Git.TestModuleRelocator.TestModuleRelocator.next_free_number()`
	# @used-by :meth:`Df.Harness.Git.TestModuleRelocator.TestModuleRelocator.relocate_source()`
	# @used-by :meth:`Df.Harness.Tdd.RatchetGuard.RatchetGuard.is_wildcard_target()`
	# @used-by :meth:`Df.Harness.Tdd.RatchetGuard.RatchetGuard.match_target()`
	# @used-by :meth:`TestLayoutSpecification.is_numbered_test_method()`
	@staticmethod
	def parse_numbered_rel(rel_path: str | Path) -> tuple[str, int] | None:
		tail = TestLayoutSpecification.__tail_after_tests(str(rel_path or ''))
		r: tuple[str, int] | None = None
		if 2 == len(tail) and tail[1].endswith('.py') and TestLayoutSpecification.is_valid_bucket_pair(tail[0], tail[1][:-3]):
			r = (tail[0], int(tail[1][:-3]))
		return r
	# @used-by :meth:`Df.Harness.Receipt.HermeticFirewallPolicyGate.HermeticFirewallPolicyGate.is_unrestricted_cli()`
	# @used-by :meth:`Df.Harness.Receipt.HermeticTestFirewall.HermeticTestFirewall.__build_for_tests_dir()`
	# @used-by :meth:`Df.Harness.Tdd.PerTestDurationGate.PerTestDurationGate.__confirm_batch()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__emit_test_receipt()`
	# @used-by :meth:`Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.run()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__apply_duration_gate()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__emit_receipt()`
	# @used-by :meth:`Df.Harness.TestRunner.UnittestDurationRunner.UnittestDurationRunner.run_module()`
	# @used-by :meth:`Df.Harness.TestRunner.UnittestDurationRunner.UnittestDurationRunner.run_nodeids()`
	# @used-by :meth:`TestLayoutSpecification.unittest_pythonpath()`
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
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by tests/1–20/1.py::T1::t9
	@staticmethod
	def resolve_xref_test_target(tests_dir: Path, parts: Sequence[str]) -> Path | None:
		r: Path | None = None
		if 2 <= len(parts) and TestLayoutSpecification.is_valid_bucket_pair(parts[0], parts[1]):
			cand = tests_dir / parts[0] / f'{parts[1]}.py'
			r = cand if cand.is_file() else None
		return r
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestQualityHygieneCheck.TestQualityHygieneCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestSleepBudgetCheck.TestSleepBudgetCheck.__is_test_py()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestStructureHeaderCheck.TestStructureHeaderCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestSubprocessGuardCheck.TestSubprocessGuardCheck.evaluate()`
	# @used-by tests/1–20/2.py::T2::t6
	@staticmethod
	def test_tail(raw_path: str | Path, *, repo_root: str | Path | None=None) -> str | None:
		norm = str(raw_path or '').replace('\\', '/')
		while norm.startswith('./'):
			norm = norm[2:]
		if None is not repo_root and str(repo_root).strip():
			rp = str(repo_root).replace('\\', '/').rstrip('/') + '/'
			while rp.startswith('./'):
				rp = rp[2:]
			if norm.lower().startswith(rp.lower()):
				norm = norm[len(rp):]
		is_abs = norm.startswith('/') or (2 <= len(norm) and ':' == norm[1])
		if norm.startswith('tests/'):
			r: str | None = norm[6:]
		elif is_abs and '/tests/' in norm:
			idx = norm.find('/tests/')
			pre = norm[:idx]
			r = None if ('/scripts/' in pre or pre.endswith('/scripts')) else norm[idx + 7:]
		else:
			r = None
		return r
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :meth:`Df.Harness.TestRunner.UnittestDurationRunner.UnittestDurationRunner.worker_pythonpath()`
	# @used-by tests/1–20/1.py::T1::t9
	@staticmethod
	def unittest_pythonpath(tests_dir: Path, base_pp: str='') -> str:
		cur = Path(tests_dir).resolve()
		repo = TestLayoutSpecification.resolve_repo_root(cur)
		t_root = (repo / 'tests') if repo != cur else cur
		entries = [str(p) for p in (repo / 'scripts', t_root) if p.is_dir()]
		if base_pp:
			entries.append(base_pp)
		return os.pathsep.join(dict.fromkeys(entries))

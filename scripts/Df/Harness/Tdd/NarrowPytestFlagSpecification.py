# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
from __future__ import annotations
from collections.abc import Sequence
from Df.Harness.Command.ParsedInvocation import ParsedInvocation
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
class NarrowPytestFlagSpecification:
	__NARROW_BOOL_FLAGS = frozenset({'--last-failed', '--lf', '--new-first', '--nf', '--stepwise', '--sw'})
	__NARROW_OPT_ATTRS = ('deselect', 'ignore', 'ignore_glob', 'keyword', 'lf', 'markexpr', 'nf', 'stepwise')
	__NARROW_PREFIXES = ('-k', '-m')
	__NARROW_VALUE_FLAGS = frozenset({'--deselect', '--ignore', '--ignore-glob', '-k', '-m'})
	__OTHER_VALUE_FLAGS = frozenset({'--basetemp', '--confcutdir', '--dist', '--durations', '--durations-min', '--junitxml', '--log-cli-level', '--log-file', '--log-level', '--maxfail', '--module', '--override-ini', '--pattern', '--report', '--rootdir', '--runner', '--tb', '--timeout', '--workers', '-W', '-c', '-j', '-n', '-o', '-p', '-r'})
	__TEST_ROOT_DIRS = frozenset({'spec', 'specs', 'test', 'tests'})
	# @used-by :meth:`NarrowPytestFlagSpecification.match_py_runner()`
	@staticmethod
	def __extract_opt(args: Sequence[str], flags: tuple[str, ...]) -> str | None:
		return next((args[i + 1] if t in flags else t.split('=', 1)[1] for i, t in enumerate(args) if (t in flags and i + 1 < len(args)) or any((t.startswith(fl + '=') for fl in flags))), None)
	# @used-by :meth:`NarrowPytestFlagSpecification.is_full_suite_args()`
	@staticmethod
	def __is_narrow_flag(tok: str) -> bool:
		return tok in NarrowPytestFlagSpecification.__NARROW_BOOL_FLAGS or tok in NarrowPytestFlagSpecification.__NARROW_VALUE_FLAGS or any((tok.startswith(fl + '=') for fl in NarrowPytestFlagSpecification.__NARROW_VALUE_FLAGS)) or (not tok.startswith('--') and any((tok.startswith(p) for p in NarrowPytestFlagSpecification.__NARROW_PREFIXES)))
	# @used-by :meth:`NarrowPytestFlagSpecification.has_narrowing_subdir()`
	# @used-by :meth:`NarrowPytestFlagSpecification.is_full_suite_args()`
	# @used-by :meth:`NarrowPytestFlagSpecification.match_py_runner()`
	@staticmethod
	def __is_narrow_subdir_token(tok: str) -> bool:
		parts = [p.lower() for p in str(tok or '').replace('\\', '/').strip().rstrip('/').split('/') if p and '.' != p]
		return bool(parts) and ('live' == parts[-1] or (parts[-1] not in NarrowPytestFlagSpecification.__TEST_ROOT_DIRS and any((p in NarrowPytestFlagSpecification.__TEST_ROOT_DIRS for p in parts[:-1]))))
	# @used-by :meth:`NarrowPytestFlagSpecification.has_narrowing_subdir()`
	# @used-by :meth:`NarrowPytestFlagSpecification.is_full_suite_args()`
	@staticmethod
	def __iter_positionals(args: Sequence[str]) -> list[str]:
		out, skip = ([], False)
		for tok in args:
			if skip:
				skip = False
			elif tok in NarrowPytestFlagSpecification.__OTHER_VALUE_FLAGS or tok in NarrowPytestFlagSpecification.__NARROW_VALUE_FLAGS:
				skip = True
			elif tok and (not tok.startswith('-')):
				out.append(tok)
		return out
	# @used-by :meth:`Df.Harness.Receipt.PytestReceiptPlugin.PytestReceiptPlugin.__is_full_suite_config()`
	@staticmethod
	def has_narrowing_pytest_option(option: object) -> bool:
		return None is not option and any((bool(getattr(option, attr, None)) for attr in NarrowPytestFlagSpecification.__NARROW_OPT_ATTRS))
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.__match_harness_run_tests()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__emit_test_receipt()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__emit_receipt()`
	@staticmethod
	def has_narrowing_subdir(args: Sequence[str]) -> bool:
		return any((NarrowPytestFlagSpecification.__is_narrow_subdir_token(tok) for tok in NarrowPytestFlagSpecification.__iter_positionals(args)))
	# @used-by :meth:`Df.Harness.Receipt.PytestReceiptPlugin.PytestReceiptPlugin.__is_full_suite_config()`
	# @used-by :meth:`NarrowPytestFlagSpecification.match_py_runner()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_01_narrow_pytest_flag_specification_and_command_inspector_reject_filters_and_subdirs()`
	@staticmethod
	def is_full_suite_args(args: Sequence[str]) -> bool:
		has_flag = any((NarrowPytestFlagSpecification.__is_narrow_flag(a) or '::' in a for a in args))
		pos = NarrowPytestFlagSpecification.__iter_positionals(args)
		has_narrow_pos = any((a.lower().endswith('.py') or CodeClassifier.is_test_file(a) or NarrowPytestFlagSpecification.__is_narrow_subdir_token(a) for a in pos))
		return (not has_flag) and (not has_narrow_pos)
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.__match_py_runner()`
	@staticmethod
	def match_py_runner(inv: ParsedInvocation, norm_exe: str) -> bool | None:
		args, r = (inv.args, None)
		mod = inv.python_target.lower() if inv.is_python and 'module' == inv.python_target_kind else ''
		if 'unittest' == mod:
			has_k = any((a.startswith('-k') and (not a.startswith('--')) for a in args))
			if any(('discover' == a.lower() for a in args)):
				pat = NarrowPytestFlagSpecification.__extract_opt(args, ('-p', '--pattern'))
				start_dir = NarrowPytestFlagSpecification.__extract_opt(args, ('-s', '--start-directory'))
				r = (not has_k) and (None is pat or '*' in pat or '?' in pat) and (None is start_dir or not NarrowPytestFlagSpecification.__is_narrow_subdir_token(start_dir))
			else:
				r = (not has_k) and (0 == len([a for a in args if a and (not a.startswith('-'))]))
		elif mod in ('nosetests', 'pytest', 'tox') or norm_exe in ('nosetests', 'pytest', 'tox'):
			r = NarrowPytestFlagSpecification.is_full_suite_args(args)
		return r

# 2026-12-16 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable
# 2026-12-16 "Support php vendor/bin/phpunit in CommandInspector and FailfastGate": https://github.com/dmitry-ai/harness/issues/755
# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.__match_other_runner()`
# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.__match_other_runner()`
class PhpRunnerResolver:
	__STOP_FLAGS = frozenset({'-r', '--'})
	__VALUE_FLAGS = frozenset({'-B', '-E', '-F', '-R', '-c', '-d', '-z'})
	# @used-by :meth:`PhpRunnerResolver.resolve()`
	@staticmethod
	def __find_script(args: tuple[str, ...]) -> tuple[str, tuple[str, ...]] | None:
		i, n, r = (0, len(args), None)
		while i < n:
			tok = args[i]
			if tok in PhpRunnerResolver.__STOP_FLAGS:
				break
			if tok in PhpRunnerResolver.__VALUE_FLAGS:
				i += 2
			elif tok.startswith('-') and ('-f' != tok):
				i += 1
			else:
				idx = i + (1 if '-f' == tok else 0)
				r = (args[idx], args[idx + 1:]) if idx < n else None
				break
		return r
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.__match_other_runner()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.__match_other_runner()`
	@staticmethod
	def resolve(exe: str, args: tuple[str, ...], norm_fn: Callable[[str], str], runners: frozenset[str]) -> tuple[str, tuple[str, ...]]:
		r = (exe, args)
		if 'php' == exe:
			hit = PhpRunnerResolver.__find_script(args)
			if None is not hit:
				cand = norm_fn(hit[0])
				if cand in runners:
					rest = hit[1][1:] if hit[1] and '--' == hit[1][0] else hit[1]
					r = (cand, rest)
		return r

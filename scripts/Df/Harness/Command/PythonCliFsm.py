# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
# 2026-12-07 "Implement Df.Harness.Command dialect shell lexer and CPython CLI parser": https://github.com/dmitry-ai/harness/issues/564
class PythonCliFsm:
	__NON_EXEC_LONG = frozenset({'--help', '--help-all', '--help-env', '--help-xoptions', '--version'})
	__NON_EXEC_SHORT = frozenset({'?', 'h', 'V'})
	__UNARY_SHORT = frozenset({'B', 'E', 'I', 'O', 'P', 'S', 'b', 'd', 'i', 'q', 's', 'u', 'v', 'x'})
	__VALUE_SHORT = frozenset({'Q', 'W', 'X'})
	# @used-by :meth:`PythonCliFsm.__consume_short_cluster()`
	@staticmethod
	def __consume_attached_or_next(ch: str, rest: str, argv: list[str], idx: int, state: dict[str, Any]) -> tuple[bool, int]:
		if rest:
			val, nxt = (rest, idx + 1)
		elif idx + 1 < len(argv):
			val, nxt = (argv[idx + 1], idx + 2)
		else:
			val, nxt = (None, idx + 1)
		if None is val:
			state['is_non_exec'] = True
			state['target_kind'] = 'non_exec'
			done = True
		else:
			done = PythonCliFsm.__record_opt_value(ch, val, argv, nxt, state)
		return (done, nxt)
	# @used-by :meth:`PythonCliFsm.__step_token()`
	@staticmethod
	def __consume_long_opt(tok: str, argv: list[str], idx: int, state: dict[str, Any]) -> tuple[bool, int]:
		if '--check-hash-based-pycs' == tok and idx + 1 < len(argv):
			state['flags'].append(tok)
			r = (False, idx + 2)
		else:
			state['is_non_exec'] = True
			state['target_kind'] = 'non_exec'
			r = (True, idx + 1)
		return r
	# @used-by :meth:`PythonCliFsm.__step_token()`
	@staticmethod
	def __consume_short_cluster(tok: str, argv: list[str], idx: int, state: dict[str, Any]) -> tuple[bool, int]:
		done, nxt = (False, idx + 1)
		for pos in range(1, len(tok)):
			ch = tok[pos]
			if ch in PythonCliFsm.__UNARY_SHORT:
				state['flags'].append(f'-{ch}')
			elif ch in PythonCliFsm.__VALUE_SHORT or ch in ('c', 'm'):
				done, nxt = PythonCliFsm.__consume_attached_or_next(ch, tok[pos + 1:], argv, idx, state)
				break
			else:
				state['is_non_exec'] = True
				state['target_kind'] = 'non_exec'
				done = True
				break
		return (done, nxt)
	# @used-by :meth:`PythonCliFsm.__step_token()`
	@staticmethod
	def __finalize_positional(argv: list[str], idx: int, state: dict[str, Any]) -> None:
		if idx < len(argv):
			state['target_kind'] = 'script'
			state['target'] = argv[idx]
			state['target_args'] = tuple(argv[idx + 1:])
	# @used-by :meth:`PythonCliFsm.__consume_attached_or_next()`
	@staticmethod
	def __record_opt_value(ch: str, val: str, argv: list[str], nxt: int, state: dict[str, Any]) -> bool:
		if ch in ('c', 'm'):
			state['target_kind'] = 'inline_code' if 'c' == ch else 'module'
			state['target'] = val
			state['target_args'] = tuple(argv[nxt:])
			r = True
		else:
			state['flags'].append(f'-{ch}')
			if 'X' == ch:
				state['x_options'].append(val)
			elif 'W' == ch:
				state['w_options'].append(val)
			r = False
		return r
	# @used-by :meth:`PythonCliFsm.parse()`
	@staticmethod
	def __step_token(tok: str, argv: list[str], idx: int, state: dict[str, Any]) -> tuple[bool, int]:
		if '--' == tok:
			PythonCliFsm.__finalize_positional(argv, idx + 1, state)
			r = (True, len(argv))
		elif '-' == tok:
			state['target_kind'] = 'stdin'
			state['target'] = '-'
			state['target_args'] = tuple(argv[idx + 1:])
			r = (True, len(argv))
		elif tok.startswith('--'):
			r = PythonCliFsm.__consume_long_opt(tok, argv, idx, state)
		elif tok.startswith('-'):
			r = PythonCliFsm.__consume_short_cluster(tok, argv, idx, state)
		else:
			PythonCliFsm.__finalize_positional(argv, idx, state)
			r = (True, len(argv))
		return r
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__build_invocation()`
	# @used-by :meth:`Df.Harness.Command.WrapperUnwrapper.WrapperUnwrapper.__peel_watchdog()`
	@staticmethod
	def is_python_executable(token: str) -> bool:
		norm = str(token or '').replace('\\', '/').rstrip('/').lower()
		base = norm.rsplit('/', 1)[-1]
		if base.endswith('.exe'):
			base = base[:-4]
		if base in ('python', 'python3', 'pythonw', 'pypy', 'pypy3'):
			r = True
		elif base.startswith(('python3.', 'python2.', 'pypy3.')):
			tail = base.split('.', 1)[1]
			r = bool(tail) and all((c.isdigit() or '.' == c for c in tail))
		else:
			r = False
		return r
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__build_invocation()`
	# @used-by :meth:`Df.Harness.Command.WrapperUnwrapper.WrapperUnwrapper.__peel_watchdog()`
	@staticmethod
	def parse(argv: list[str]) -> dict[str, Any]:
		state: dict[str, Any] = {'flags': [], 'is_non_exec': False, 'target': '', 'target_args': (), 'target_kind': 'interactive', 'w_options': [], 'x_options': []}
		idx, n = (1, len(argv))
		while idx < n:
			done, idx = PythonCliFsm.__step_token(argv[idx], argv, idx, state)
			if done:
				break
		return {'flags': tuple(state['flags']), 'is_non_exec': state['is_non_exec'], 'target': state['target'], 'target_args': state['target_args'], 'target_kind': state['target_kind'], 'w_options': tuple(state['w_options']), 'x_options': tuple(state['x_options'])}

# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Command.LocalBindingResolver import LocalBindingResolver
from Df.Harness.Command.PythonCliFsm import PythonCliFsm
from Df.Harness.Command.ShellToken import ShellToken
from Df.Harness.Command.WrapperInvocation import WrapperInvocation
# 2026-12-07 "Implement Df.Harness.Command dialect shell lexer and CPython CLI parser": https://github.com/dmitry-ai/harness/issues/564
class WrapperUnwrapper:
	__NPX_VALUE_FLAGS = frozenset({'-p', '--package'})
	__UV_VALUE_FLAGS = frozenset({'-p', '--python', '--with', '--with-editable', '--directory', '--project', '--extra', '--group', '--only-group', '--config-file'})
	__WATCHDOG_SCRIPTS = frozenset({'harness.py', 'upwork_project.py'})
	__WATCHDOG_VALUE_FLAGS = frozenset({'--timeout', '--module-timeout', '--format', '--cwd'})
	# @used-by :meth:`WrapperUnwrapper.__peel_once()`
	# @used-by :meth:`WrapperUnwrapper.__peel_watchdog()`
	@staticmethod
	def __basename(tok: str) -> str:
		norm = tok.replace('\\', '/').rstrip('/').lower()
		return norm.rsplit('/', 1)[-1]
	# @used-by :meth:`WrapperUnwrapper.__peel_named()`
	@staticmethod
	def __peel_env(tokens: list[ShellToken], env_out: dict[str, str]) -> tuple[WrapperInvocation, list[ShellToken]]:
		i, n, pairs = (1, len(tokens), [])
		while i < n:
			v = tokens[i].value
			if '--' == v:
				i += 1
				break
			if v in ('-u', '--unset') and i + 1 < n:
				i += 2
			elif v.startswith('-'):
				i += 1
			else:
				pair = WrapperUnwrapper.__split_env_pair(v)
				if None is pair:
					break
				pairs.append(pair)
				env_out[pair[0].upper()] = pair[1]
				i += 1
		return (WrapperInvocation(kind='env', raw_tokens=tuple((t.value for t in tokens[:i])), env_overrides=tuple(pairs)), tokens[i:])
	# @used-by :meth:`WrapperUnwrapper.__peel_once()`
	@staticmethod
	def __peel_named(base: str, tokens: list[ShellToken], env_out: dict[str, str]) -> tuple[WrapperInvocation, list[ShellToken]] | None:
		if base in ('env', 'env.exe'):
			r: tuple[WrapperInvocation, list[ShellToken]] | None = WrapperUnwrapper.__peel_env(tokens, env_out)
		elif base in ('py', 'py.exe'):
			r = WrapperUnwrapper.__peel_py_launcher(tokens)
		elif base in ('uv', 'uv.exe') and 1 < len(tokens) and 'run' == tokens[1].value.lower():
			r = WrapperUnwrapper.__peel_uv_run(tokens)
		elif base in ('npx', 'npx.cmd', 'npx.exe'):
			r = WrapperUnwrapper.__peel_npx(tokens)
		else:
			r = WrapperUnwrapper.__peel_watchdog(tokens)
		return r
	# @used-by :meth:`WrapperUnwrapper.__peel_named()`
	@staticmethod
	def __peel_npx(tokens: list[ShellToken]) -> tuple[WrapperInvocation, list[ShellToken]]:
		i, n = (1, len(tokens))
		while i < n:
			v = tokens[i].value
			if '--' == v:
				i += 1
				break
			if v in WrapperUnwrapper.__NPX_VALUE_FLAGS and i + 1 < n:
				i += 2
			elif v.startswith('-'):
				i += 1
			else:
				break
		return (WrapperInvocation(kind='npx', raw_tokens=tuple((t.value for t in tokens[:i]))), tokens[i:])
	# @used-by :meth:`WrapperUnwrapper.unwrap()`
	@staticmethod
	def __peel_once(tokens: list[ShellToken], env_out: dict[str, str]) -> tuple[WrapperInvocation, list[ShellToken]] | None:
		first = tokens[0]
		pair = WrapperUnwrapper.__split_env_pair(first.value) if 'word' == first.kind and 'single' != first.quote else None
		if first.value in ('&', '.') and 1 < len(tokens):
			r: tuple[WrapperInvocation, list[ShellToken]] | None = (WrapperInvocation(kind='call_op', raw_tokens=(first.value,)), tokens[1:])
		elif None is not pair and 1 < len(tokens):
			env_out[pair[0].upper()] = pair[1]
			r = (WrapperInvocation(kind='env', raw_tokens=(first.value,), env_overrides=(pair,)), tokens[1:])
		else:
			r = WrapperUnwrapper.__peel_named(WrapperUnwrapper.__basename(first.value), tokens, env_out)
		return r
	# @used-by :meth:`WrapperUnwrapper.__peel_named()`
	@staticmethod
	def __peel_py_launcher(tokens: list[ShellToken]) -> tuple[WrapperInvocation, list[ShellToken]] | None:
		i, n = (1, len(tokens))
		if i < n and tokens[i].value.startswith(('-2', '-3')) and tokens[i].value[1:2].isdigit():
			i += 1
		if i < n and tokens[i].value in ('-0', '-0p', '--list', '--list-paths'):
			r: tuple[WrapperInvocation, list[ShellToken]] | None = None
		else:
			py_tok = ShellToken(raw=tokens[0].raw, value='python', kind='word', quote='', span=tokens[0].span)
			r = (WrapperInvocation(kind='py_launcher', raw_tokens=tuple((t.value for t in tokens[:i]))), [py_tok, *tokens[i:]])
		return r
	# @used-by :meth:`WrapperUnwrapper.__peel_named()`
	@staticmethod
	def __peel_uv_run(tokens: list[ShellToken]) -> tuple[WrapperInvocation, list[ShellToken]]:
		i, n = (2, len(tokens))
		while i < n:
			v = tokens[i].value
			if '--' == v:
				i += 1
				break
			if v in WrapperUnwrapper.__UV_VALUE_FLAGS and i + 1 < n:
				i += 2
			elif v.startswith('-'):
				i += 1
			else:
				break
		return (WrapperInvocation(kind='uv_run', raw_tokens=tuple((t.value for t in tokens[:i]))), tokens[i:])
	# @used-by :meth:`WrapperUnwrapper.__peel_named()`
	@staticmethod
	def __peel_watchdog(tokens: list[ShellToken]) -> tuple[WrapperInvocation, list[ShellToken]] | None:
		r: tuple[WrapperInvocation, list[ShellToken]] | None = None
		base = WrapperUnwrapper.__basename(tokens[0].value)
		if PythonCliFsm.is_python_executable(tokens[0].value):
			parsed = PythonCliFsm.parse([t.value for t in tokens])
			if 'script' == parsed['target_kind'] and WrapperUnwrapper.__basename(parsed['target']) in WrapperUnwrapper.__WATCHDOG_SCRIPTS and parsed['target_args'] and 'test-watchdog' == parsed['target_args'][0].lower():
				sub_idx = len(tokens) - len(parsed['target_args'])
				r = WrapperUnwrapper.__slice_watchdog_tail(tokens, sub_idx + 1)
		elif base in WrapperUnwrapper.__WATCHDOG_SCRIPTS and 1 < len(tokens) and 'test-watchdog' == tokens[1].value.lower():
			r = WrapperUnwrapper.__slice_watchdog_tail(tokens, 2)
		return r
	# @used-by :meth:`WrapperUnwrapper.__peel_watchdog()`
	@staticmethod
	def __slice_watchdog_tail(tokens: list[ShellToken], start: int) -> tuple[WrapperInvocation, list[ShellToken]] | None:
		i, n = (start, len(tokens))
		while i < n:
			v = tokens[i].value
			if '--' == v:
				i += 1
				break
			if v in WrapperUnwrapper.__WATCHDOG_VALUE_FLAGS and i + 1 < n:
				i += 2
			elif any((v.startswith(f'{f}=') for f in WrapperUnwrapper.__WATCHDOG_VALUE_FLAGS)):
				i += 1
			else:
				break
		return (WrapperInvocation(kind='watchdog', raw_tokens=tuple((t.value for t in tokens[:i]))), tokens[i:]) if i < n else None
	# @used-by :meth:`WrapperUnwrapper.__peel_env()`
	# @used-by :meth:`WrapperUnwrapper.__peel_once()`
	@staticmethod
	def __split_env_pair(raw: str) -> tuple[str, str] | None:
		r: tuple[str, str] | None = None
		if '=' in raw and (not raw.startswith('-')):
			k, v = raw.split('=', 1)
			if LocalBindingResolver.is_ident(k):
				r = (k, v)
		return r
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__build_from_words()`
	@staticmethod
	def unwrap(tokens: list[ShellToken]) -> tuple[tuple[WrapperInvocation, ...], list[ShellToken], dict[str, str]]:
		wrappers: list[WrapperInvocation] = []
		env_out: dict[str, str] = {}
		cur = list(tokens)
		for _ in range(8):
			if not cur:
				break
			hit = WrapperUnwrapper.__peel_once(cur, env_out)
			if None is hit:
				break
			wrappers.append(hit[0])
			cur = hit[1]
		return (tuple(wrappers), cur, env_out)

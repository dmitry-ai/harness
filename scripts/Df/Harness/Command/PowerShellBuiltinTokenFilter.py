# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Command.ShellCwdTracker import ShellCwdTracker
from Df.Harness.Command.ShellToken import ShellToken
# 2026-12-31
# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
# https://github.com/dmitry-ai/harness/issues/1523
class PowerShellBuiltinTokenFilter:
	NULL_SINKS = frozenset({'/dev/null', 'nul'})
	PS_COPY_EXES = frozenset({'copy-item', 'move-item'})
	PS_NULL_VARS = frozenset({'$null', '${null}'})
	PS_WRITE_EXES = frozenset({'add-content', 'out-file', 'set-content'})
	__COMMON_SWITCH = {k: 'switch' for k in ('-cf', '-confirm', '-db', '-debug', '-vb', '-verbose', '-whatif', '-wi')}
	__COMMON_VAL = {k: 'value' for k in ('-ea', '-erroraction', '-errorvariable', '-ev', '-infa', '-informationaction', '-informationvariable', '-iv', '-ob', '-outbuffer', '-outvariable', '-ov', '-pipelinevariable', '-proga', '-progressaction', '-pv', '-wa', '-warningaction', '-warningvariable', '-wv')}
	__COMMON = {**__COMMON_SWITCH, **__COMMON_VAL}
	__CONTENT_PARAMS = {**__COMMON, **{k: 'target' for k in ('-literalpath', '-lp', '-path', '-pspath')}, **{k: 'value' for k in ('-credential', '-encoding', '-exclude', '-filter', '-include', '-stream', '-value')}, **{k: 'switch' for k in ('-asbytestream', '-force', '-nonewline', '-passthru')}}
	__OUT_FILE_PARAMS = {**__COMMON, **{k: 'target' for k in ('-filepath', '-literalpath', '-lp', '-path', '-pspath')}, **{k: 'value' for k in ('-encoding', '-inputobject', '-width')}, **{k: 'switch' for k in ('-append', '-force', '-noclobber', '-nonewline', '-nooverwrite')}}
	__COPY_PARAMS = {**__COMMON, '-destination': 'target', **{k: 'src' for k in ('-literalpath', '-lp', '-path', '-pspath')}, **{k: 'value' for k in ('-credential', '-exclude', '-filter', '-fromsession', '-include', '-tosession')}, **{k: 'switch' for k in ('-container', '-force', '-passthru', '-recurse')}}
	__MOVE_PARAMS = {**__COMMON, '-destination': 'target', **{k: 'src' for k in ('-literalpath', '-lp', '-path', '-pspath')}, **{k: 'value' for k in ('-credential', '-exclude', '-filter', '-include')}, **{k: 'switch' for k in ('-force', '-passthru')}}
	__PARAM_TABLES = {'add-content': __CONTENT_PARAMS, 'copy-item': __COPY_PARAMS, 'move-item': __MOVE_PARAMS, 'out-file': __OUT_FILE_PARAMS, 'set-content': __CONTENT_PARAMS}
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`PowerShellBuiltinTokenFilter.ps_cmdlet_targets()`
	# @used-by :meth:`PowerShellBuiltinTokenFilter.ps_copy_move_targets()`
	def __init__(self, exe: str, toks: tuple[ShellToken, ...]) -> None:
		self.__end_opts: bool = False
		self.__has_src: bool = False
		self.__pos: list[ShellToken] = []
		self.__table: dict[str, str] = self.__PARAM_TABLES.get(exe, self.__CONTENT_PARAMS)
		self.__targets: list[tuple[str, str, str]] = []
		self.__toks: tuple[ShellToken, ...] = toks
		self.__unres: list[tuple[str, str, str]] = []
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__step_option()`
	def __consume_attached(self, idx: int, role: str, rhs: tuple[str, str]) -> int:
		raw_rhs, val_rhs = rhs
		vq = ShellCwdTracker.attached_quote(raw_rhs, self.__toks[idx].quote)
		nxt = idx + 1
		if not raw_rhs:
			nxt = self.__consume_next_val(idx, role)
		elif '' == vq and raw_rhs.startswith(('{', '(')):
			self.__unres.append((raw_rhs, '', 'scriptblock' if raw_rhs.startswith('{') else 'subshell'))
		elif 'switch' != role:
			if 'target' == role:
				self.__record_attached_target(raw_rhs, val_rhs, vq)
			end_c = self.__ends_unquoted_comma(raw_rhs, vq)
			if end_c or (nxt < len(self.__toks) and self.__starts_unquoted_comma(self.__toks[nxt])):
				nxt = self.__consume_comma_tail(nxt, role, end_c)
		return nxt
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__consume_attached()`
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__consume_next_val()`
	def __consume_comma_tail(self, idx: int, role: str, need_val: bool) -> int:
		j, need = (idx, need_val)
		while j < len(self.__toks):
			t = self.__toks[j]
			if not need:
				if not self.__starts_unquoted_comma(t):
					break
				if ',' == t.raw and '' == t.quote:
					j, need = (j + 1, True)
					continue
			if 'target' == role:
				self.__record_target_tok(t, self.__targets)
			j, need = (j + 1, self.__ends_unquoted_comma(t.raw, t.quote))
		if need:
			self.__unres.append((',', '', 'subshell'))
		return j
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__consume_attached()`
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__step_option()`
	def __consume_next_val(self, idx: int, role: str) -> int:
		if idx + 1 >= len(self.__toks):
			self.__unres.append((self.__toks[idx].raw, '', 'subshell'))
			r = idx + 1
		else:
			vt = self.__toks[idx + 1]
			nxt_opt = self.__parse_option(vt, self.__table) if 'target' != role else None
			if None is not nxt_opt and 'unknown' != nxt_opt[0]:
				self.__unres.append((vt.raw, '', 'subshell'))
				r = idx + 1
			else:
				if 'target' == role:
					self.__record_target_tok(vt, self.__targets)
				r = self.__consume_comma_tail(idx + 2, role, self.__ends_unquoted_comma(vt.raw, vt.quote))
		return r
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__consume_attached()`
	def __record_attached_target(self, raw_rhs: str, val_rhs: str, vq: str) -> None:
		if (vq not in ('single', 'double') and raw_rhs.startswith('@')) or self.__has_unquoted_comma(raw_rhs):
			self.__unres.append((val_rhs or raw_rhs, '', 'subshell'))
		else:
			self.__targets.append((val_rhs, vq, 'word'))
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`PowerShellBuiltinTokenFilter.ps_cmdlet_targets()`
	# @used-by :meth:`PowerShellBuiltinTokenFilter.ps_copy_move_targets()`
	def __record_positional_chain(self, out: list[tuple[str, str, str]]) -> None:
		if self.__pos:
			first = self.__pos[0]
			self.__record_target_tok(first, out)
			j, need = (1, self.__ends_unquoted_comma(first.raw, first.quote))
			while j < len(self.__pos):
				t = self.__pos[j]
				if not need:
					if not self.__starts_unquoted_comma(t):
						break
					if ',' == t.raw and '' == t.quote:
						j, need = (j + 1, True)
						continue
				self.__record_target_tok(t, out)
				j, need = (j + 1, self.__ends_unquoted_comma(t.raw, t.quote))
			if need:
				self.__unres.append((',', '', 'subshell'))
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__consume_comma_tail()`
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__consume_next_val()`
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__record_positional_chain()`
	# @used-by :meth:`PowerShellBuiltinTokenFilter.ps_copy_move_targets()`
	def __record_target_tok(self, tok: ShellToken, out: list[tuple[str, str, str]]) -> None:
		if tok.kind in ('scriptblock', 'subshell'):
			out.append((tok.value, tok.quote, tok.kind))
		elif tok.quote not in ('single', 'double') and tok.raw.startswith('@'):
			self.__unres.append((tok.value or tok.raw, '', 'subshell'))
		elif tok.quote not in ('single', 'double') and self.__has_unquoted_comma(tok.raw):
			trimmed = tok.raw.strip(',')
			if trimmed and (not self.__has_unquoted_comma(trimmed)):
				vq = ShellCwdTracker.attached_quote(trimmed, tok.quote)
				out.append((tok.value.strip(','), vq, tok.kind))
			else:
				self.__unres.append((tok.value or tok.raw, '', 'subshell'))
		else:
			out.append((tok.value, tok.quote, tok.kind))
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`PowerShellBuiltinTokenFilter.ps_cmdlet_targets()`
	# @used-by :meth:`PowerShellBuiltinTokenFilter.ps_copy_move_targets()`
	def __scan(self) -> None:
		i = 0
		while i < len(self.__toks):
			i = self.__step(i)
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__scan()`
	def __step(self, idx: int) -> int:
		t = self.__toks[idx]
		if (not self.__end_opts) and 'word' == t.kind and '' == t.quote and '--' == t.raw:
			self.__end_opts, r = (True, idx + 1)
		elif (not self.__end_opts) and 'word' == t.kind and ((t.quote not in ('single', 'double') and t.raw.startswith('@')) or ('' == t.quote and '--%' == t.raw)):
			self.__unres.append((t.raw, '', 'subshell'))
			r = idx + 1
		elif (not self.__end_opts) and None is not (opt := self.__parse_option(t, self.__table)):
			r = self.__step_option(idx, opt)
		else:
			self.__pos.append(t)
			r = idx + 1
		return r
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__step()`
	def __step_option(self, idx: int, opt: tuple[str, bool, str, str]) -> int:
		role, has_colon, raw_rhs, val_rhs = opt
		if 'src' == role:
			self.__has_src = True
		if 'unknown' == role:
			self.__unres.append((self.__toks[idx].raw, '', 'subshell'))
			r = idx + 1
		elif has_colon:
			r = self.__consume_attached(idx, role, (raw_rhs, val_rhs))
		elif 'switch' == role:
			r = idx + 1
		else:
			r = self.__consume_next_val(idx, role)
		return r
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__consume_attached()`
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__consume_comma_tail()`
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__consume_next_val()`
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__record_positional_chain()`
	@staticmethod
	def __ends_unquoted_comma(raw: str, quote: str) -> bool:
		return quote not in ('single', 'double') and raw.endswith(',')
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__record_attached_target()`
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__record_target_tok()`
	@staticmethod
	def __has_unquoted_comma(raw: str) -> bool:
		in_q, hit = ('', False)
		for ch in raw:
			if in_q:
				if ch == in_q:
					in_q = ''
			elif ch in ("'", '"'):
				in_q = ch
			elif ',' == ch:
				hit = True
				break
		return hit
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__consume_next_val()`
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__step()`
	@staticmethod
	def __parse_option(tok: ShellToken, table: dict[str, str]) -> tuple[str, bool, str, str] | None:
		r: tuple[str, bool, str, str] | None = None
		if 'word' == tok.kind and tok.quote not in ('single', 'double') and tok.raw.startswith('-') and 1 < len(tok.raw):
			raw_head, sep, raw_rhs = tok.raw.partition(':')
			if "'" not in raw_head and '"' not in raw_head:
				low_head = raw_head.lower()
				val_rhs = tok.value[len(raw_head) + 1:] if sep else ''
				matches = [k for k in table if k.startswith(low_head)]
				role = table[low_head] if low_head in table else (table[matches[0]] if 1 == len(matches) else 'unknown')
				r = (role, bool(sep), raw_rhs, val_rhs)
		return r
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__consume_attached()`
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__consume_comma_tail()`
	# @used-by :meth:`PowerShellBuiltinTokenFilter.__record_positional_chain()`
	@staticmethod
	def __starts_unquoted_comma(tok: ShellToken) -> bool:
		return 'word' == tok.kind and tok.quote not in ('single', 'double') and tok.raw.startswith(',')
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__partition_inv()`
	# @used-by tests/201–220/218.py::T218::t1
	# @used-by tests/201–220/218.py::T218::t4
	@classmethod
	def is_null_sink(cls, raw: str, quote: str='', kind: str='word') -> bool:
		txt = str(raw or '').strip()
		if kind in ('scriptblock', 'subshell'):
			r = False
		elif not txt:
			r = True
		else:
			low = txt.lower()
			is_fd = 'word' == kind and '' == quote and txt.startswith('&')
			is_ps_null = 'single' != quote and low in cls.PS_NULL_VARS
			r = is_fd or low in cls.NULL_SINKS or is_ps_null
		return r
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__extract_inv_targets()`
	@classmethod
	def ps_cmdlet_targets(cls, exe: str, toks: tuple[ShellToken, ...]) -> list[tuple[str, str, str]]:
		sc = cls(exe, toks)
		sc.__scan()
		if sc.__targets:
			r = [*sc.__targets, *sc.__unres]
		else:
			out: list[tuple[str, str, str]] = []
			sc.__record_positional_chain(out)
			r = [*out, *sc.__unres]
		return r
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__copy_move_targets()`
	@classmethod
	def ps_copy_move_targets(cls, exe: str, toks: tuple[ShellToken, ...]) -> list[tuple[str, str, str]]:
		sc = cls(exe, toks)
		sc.__scan()
		if sc.__targets:
			r = [*sc.__targets, *sc.__unres]
		else:
			out: list[tuple[str, str, str]] = []
			if sc.__has_src:
				sc.__record_positional_chain(out)
			elif 2 <= len(sc.__pos):
				sc.__record_target_tok(sc.__pos[-1], out)
			r = [*out, *sc.__unres]
		return r

# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from Df.Core.lib.fs import df_path_suffix
import re
# 2026-12-31
# "Implement polyglot operational atomicity gate and AspectCatalog registration":
# https://github.com/dmitry-ai/harness/issues/1470
class PolyglotAtomicitySpecification:
	NON_PY_EXTS = frozenset({'.cjs', '.cs', '.js', '.json', '.mjs', '.php', '.ps1', '.sh', '.ts', '.tsx'})
	__COMMENT_PREFIXES = ('//', '#', '/*', '*')
	__CS_FSYNC_TOKENS = ('flush(true)',)
	__CS_REP_TOKENS = ('file.move(', 'file.replace(')
	__CS_WRITE_TOKENS = ('file.writealltext(', 'file.writeallbytes(', 'file.writealllines(')
	__EXEMPT_SUFFIXES = ('atomicfilewriter.js', 'atomicfilewriter.mjs', 'atomicwriter.cs', 'atomicwriter.js', 'atomicwriter.mjs', 'atomicwriter.ps1', 'polyglotatomicityspecification.py')
	__JS_FSYNC_RE = re.compile(r'\b(?:fsyncSync|fdatasyncSync|datasync|fsync)\b|\.sync\s*\(')
	__JS_PAPER_RE = re.compile(r'\bwriteFileAtomic\b[^\n]*\bsync\s*:\s*false\b')
	__JS_REP_RE = re.compile(r'\b(?:renameSync|promises\.rename|fs\.rename)\s*\(')
	__JS_WRITE_RE = re.compile(r'(?<!writeFileAtomic)\b(?:writeFileSync|writeFile|appendFileSync|createWriteStream)\s*\(')
	__MARKER = 'ATOMICITY-OK:'
	__PHP_FSYNC_RE = re.compile(r'\b(?:fsync|fdatasync)\s*\(')
	__PHP_REP_RE = re.compile(r'\brename\s*\(')
	__PHP_WRITE_RE = re.compile(r'\b(?:file_put_contents|fwrite)\s*\(|\bfopen\s*\([^,\n]+,\s*[\'"][wacx]')
	__PS_FSYNC_TOKENS = ('.flush($true)',)
	__PS_REP_TOKENS = ('::move(', '::replace(', 'move-item')
	__PS_WRITE_TOKENS = ('set-content', 'out-file', 'add-content', '::writealltext(', '::writeallbytes(', '::writealllines(')
	__RUNTIME_FILES = frozenset({'active-turn.json', 'runtime-state.json'})
	__RUNTIME_SUFFIXES = frozenset({'.db', '.journal', '.lock', '.pid', '.shm', '.sqlite', '.sqlite3', '.wal'})
	__SH_FSYNC_RE = re.compile(r'\b(?:sync|fsync)\b')
	__SH_REP_RE = re.compile(r'(?:^|[;&|]\s*)mv\s+')
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PolyglotAtomicitySpecification.check_source()`
	@classmethod
	def __check_lang_lines(cls, rel: str, suf: str, text: str, lines: list[str]) -> list[str]:
		errs: list[str] = []
		if suf in {'.cs', '.ps1'}:
			errs.extend(cls.__check_token_lang(rel, suf, text, lines))
		elif None is not (rules := cls.__regex_lang_rules(suf)):
			w_re, rep_re, fs_re, paper_re = rules
			has_fsync = bool(fs_re.search(text))
			for idx, ln in enumerate(lines, 1):
				if cls.__is_comment_line(ln) or cls.__has_marker(lines, idx):
					continue
				if None is not paper_re and paper_re.search(ln):
					errs.append(f'ATOMICITY_UNFSYNCED_REPLACE: {rel}:{idx} disables fsync durability (`sync: false`)')
				elif None is not w_re and w_re.search(ln):
					errs.append(f'ATOMICITY_DIRECT_WRITE: {rel}:{idx} performs direct in-place file write without atomic fsync writer')
				elif (not has_fsync) and None is not rep_re and rep_re.search(ln):
					errs.append(f'ATOMICITY_UNFSYNCED_REPLACE: {rel}:{idx} renames/replaces target without fsync durability')
		return errs
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PolyglotAtomicitySpecification.check_source()`
	@staticmethod
	def __check_sh_maintenance(rel: str, text: str) -> list[str]:
		r: list[str] = []
		if 'maintenance:enable' in text and (('maintenance:disable' not in text) or ('trap ' not in text)):
			r.append(f'ATOMICITY_MAINTENANCE_NO_TRAP: {rel} enables maintenance mode without paired `maintenance:disable` and `trap`')
		return r
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PolyglotAtomicitySpecification.__check_lang_lines()`
	@classmethod
	def __check_token_lang(cls, rel: str, suf: str, text: str, lines: list[str]) -> list[str]:
		w_toks, r_toks, f_toks = (cls.__PS_WRITE_TOKENS, cls.__PS_REP_TOKENS, cls.__PS_FSYNC_TOKENS) if '.ps1' == suf else (cls.__CS_WRITE_TOKENS, cls.__CS_REP_TOKENS, cls.__CS_FSYNC_TOKENS)
		low_all = text.lower()
		has_fsync = any((t in low_all for t in f_toks))
		errs: list[str] = []
		for idx, ln in enumerate(lines, 1):
			if cls.__is_comment_line(ln) or cls.__has_marker(lines, idx):
				continue
			low = ln.lower()
			if any((t in low for t in w_toks)):
				errs.append(f'ATOMICITY_DIRECT_WRITE: {rel}:{idx} performs direct in-place file write without atomic fsync writer')
			elif (not has_fsync) and any((t in low for t in r_toks)):
				errs.append(f'ATOMICITY_UNFSYNCED_REPLACE: {rel}:{idx} renames/replaces target without fsync durability')
		return errs
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PolyglotAtomicitySpecification.__check_lang_lines()`
	# @used-by :meth:`PolyglotAtomicitySpecification.__check_token_lang()`
	@classmethod
	def __has_marker(cls, lines: list[str], lineno: int) -> bool:
		cands = [lines[i] for i in (lineno - 1, lineno - 2) if 0 <= i < len(lines)]
		return any((cls.__line_has_marker(ln) for ln in cands))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PolyglotAtomicitySpecification.__check_lang_lines()`
	# @used-by :meth:`PolyglotAtomicitySpecification.__check_token_lang()`
	# @used-by :meth:`PolyglotAtomicitySpecification.__line_surface_kind()`
	@classmethod
	def __is_comment_line(cls, ln: str) -> bool:
		return ln.lstrip().startswith(cls.__COMMENT_PREFIXES)
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PolyglotAtomicitySpecification.check_source()`
	# @used-by :meth:`PolyglotAtomicitySpecification.extract_surface()`
	@classmethod
	def __is_exempt_path(cls, rel: str) -> bool:
		norm = rel.replace('\\', '/').lower()
		return any((norm.endswith(s) for s in cls.__EXEMPT_SUFFIXES))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PolyglotAtomicitySpecification.__has_marker()`
	# @used-by :meth:`PolyglotAtomicitySpecification.__line_surface_kind()`
	@classmethod
	def __line_has_marker(cls, ln: str) -> bool:
		return cls.__MARKER in ln and any((p in ln and cls.__MARKER in ln.split(p, 1)[1] for p in ('#', '//', '/*')))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PolyglotAtomicitySpecification.extract_surface()`
	@classmethod
	def __line_surface_kind(cls, ln: str, rules: tuple[Any, ...] | None, toks: tuple[tuple[str, ...], tuple[str, ...]]) -> str:
		w_toks, r_toks = toks
		low = ln.lower()
		if cls.__line_has_marker(ln):
			r = 'atomicity_ok'
		elif cls.__is_comment_line(ln):
			r = ''
		elif (None is not rules and ((None is not rules[3] and rules[3].search(ln)) or (None is not rules[1] and rules[1].search(ln)))) or any((t in low for t in r_toks)):
			r = 'file_replace'
		elif (None is not rules and None is not rules[0] and rules[0].search(ln)) or any((t in low for t in w_toks)):
			r = 'file_write'
		else:
			r = ''
		return r
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PolyglotAtomicitySpecification.__check_lang_lines()`
	# @used-by :meth:`PolyglotAtomicitySpecification.extract_surface()`
	@classmethod
	def __regex_lang_rules(cls, suf: str) -> tuple[re.Pattern[str] | None, re.Pattern[str] | None, re.Pattern[str], re.Pattern[str] | None] | None:
		if suf in {'.cjs', '.js', '.mjs', '.ts', '.tsx'}:
			r: tuple[re.Pattern[str] | None, re.Pattern[str] | None, re.Pattern[str], re.Pattern[str] | None] | None = (cls.__JS_WRITE_RE, cls.__JS_REP_RE, cls.__JS_FSYNC_RE, cls.__JS_PAPER_RE)
		elif '.php' == suf:
			r = (cls.__PHP_WRITE_RE, cls.__PHP_REP_RE, cls.__PHP_FSYNC_RE, None)
		elif '.sh' == suf:
			r = (None, cls.__SH_REP_RE, cls.__SH_FSYNC_RE, None)
		else:
			r = None
		return r
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`Df.Harness.Arch.ResourceAtomicitySpecification.ResourceAtomicitySpecification.check_raw_bytes()`
	# @used-by tests/201–220/205.py::T205::t5
	@staticmethod
	def check_raw_bytes(rel: str, data: bytes) -> list[str]:
		return [f'ATOMICITY_NUL_BYTE_CORRUPTION: {rel} contains 0x00 NUL byte(s)'] if b'\x00' in data else []
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`Df.Harness.Arch.ResourceAtomicitySpecification.ResourceAtomicitySpecification.check_source()`
	# @used-by tests/201–220/205.py::T205::t10
	# @used-by tests/201–220/205.py::T205::t4
	# @used-by tests/201–220/205.py::T205::t5
	@classmethod
	def check_source(cls, rel: str, text: str) -> list[str]:
		suf = df_path_suffix(rel)
		r: list[str] = [f'ATOMICITY_NUL_BYTE_CORRUPTION: {rel} contains 0x00 NUL byte(s)'] if '\x00' in text else []
		if (not cls.__is_exempt_path(rel)) and suf in cls.NON_PY_EXTS:
			lines = text.splitlines()
			r.extend(cls.__check_lang_lines(rel, suf, text, lines))
			if '.sh' == suf:
				r.extend(cls.__check_sh_maintenance(rel, text))
		return r
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`Df.Harness.Arch.ResourceAtomicitySpecification.ResourceAtomicitySpecification.check_tracked_path()`
	# @used-by tests/201–220/205.py::T205::t5
	@classmethod
	def check_tracked_path(cls, rel: str) -> list[str]:
		norm = rel.replace('\\', '/').lstrip('./').lower()
		parts = norm.split('/')
		r: list[str] = []
		if not any((p in {'fixtures', '__fixtures__', 'tests'} for p in parts)):
			base = parts[-1] if parts else ''
			if base in cls.__RUNTIME_FILES or df_path_suffix(norm) in cls.__RUNTIME_SUFFIXES:
				r.append(f'ATOMICITY_TRACKED_RUNTIME_STATE: {rel} is a live runtime-state artifact and must not be tracked in a code repository')
		return r
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`Df.Harness.Arch.ResourceAtomicitySpecification.ResourceAtomicitySpecification.extract_mutation_surface()`
	@classmethod
	def extract_surface(cls, rel: str, text: str) -> list[dict[str, Any]]:
		suf, r = (df_path_suffix(rel), [])
		if not cls.__is_exempt_path(rel):
			rules = cls.__regex_lang_rules(suf)
			toks = (cls.__PS_WRITE_TOKENS, cls.__PS_REP_TOKENS) if '.ps1' == suf else ((cls.__CS_WRITE_TOKENS, cls.__CS_REP_TOKENS) if '.cs' == suf else ((), ()))
			for idx, ln in enumerate(text.splitlines(), 1):
				if (kind := cls.__line_surface_kind(ln, rules, toks)):
					r.append({'file': rel, 'kind': kind, 'line': idx, 'snippet': ln.strip()[:120], 'symbol': ''})
		return r
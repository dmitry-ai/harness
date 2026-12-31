# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Gate.NonPySymbolScanner import NonPySymbolScanner
# 2026-12-27
# "Ratchet untouched legacy override methods in Xref check_file_local":
# https://github.com/dmitry-ai/harness/issues/1118
from Df.Harness.Xref.OverrideRatchet import OverrideRatchet
# 2026-12-30
# "Validate non-PHP @used-by paths and plugin @see entries in PHP Xref Syncer":
# https://github.com/dmitry-ai/harness/issues/1388
from Df.Harness.Xref.Php.PhpDocPolicy import PhpDocPolicy
# 2026-12-31
# "Write synchronized PHP Xref files atomically via dfh_replace_bytes":
# https://github.com/dmitry-ai/harness/issues/1457
from Df.Harness.lib.storage import dfh_replace_bytes
import os
import re
# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
class Syncer:
	PHP_SUFFIXES = frozenset({'.php', '.phtml'})
	__ATTR_OVERRIDE_RE = re.compile(r'#\[[^\]]*\bOverride\b')
	__SELF_CALL_RE = re.compile(r'\bself::([A-Za-z_]\w*)\s*\(')
	__SKIP_PARTS = frozenset({'.git', '.venv', '__pycache__', 'build', 'dist', 'generated', 'node_modules', 'out', 'pub', 'target', 'var', 'vendor', 'venv', '\ua616', '\ua66e'})
	__STRIP_RE = re.compile(r'/\*.*?\*/|//[^\n]*|#(?!\[)[^\n]*|\'(?:\\.|[^\'\\])*\'|"(?:\\.|[^"\\])*"', re.S)
	__STRIP_USED_BY_RE = re.compile(r'(?:^|\s)@used-by\s+[^\n@]+?(?=\s+@[A-Za-z_-]+|\s*$)')
	__TAG_OVERRIDE_RE = re.compile(r'(?:^|\s)@override\b')
	__TAG_SEE_RE = re.compile(r'(?:^|\s)@see\s+([^\n@]+?)(?=\s+@[A-Za-z_-]+|\s*$)')
	__TAG_TEST_RE = re.compile(r'(?:^|\s)@test\b')
	__TAG_USED_BY_RE = re.compile(r'(?:^|\s)@used-by\s+([^\n@]+?)(?=\s+@[A-Za-z_-]+|\s*$)')
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by tests/81–100/85.py::T85::t12
	# @used-by tests/81–100/85.py::T85::t3
	def __init__(self, repo_root: Path) -> None:
		self.__repo_root = Path(repo_root).resolve()
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by tests/81–100/85.py::T85::t12
	# @used-by tests/81–100/85.py::T85::t3
	def sync(self, *, apply: bool=True, files: list[str] | None=None) -> dict:
		target_rels = self.__iter_repo_php_files(self.__repo_root, files, {})
		changed: list[str] = []
		for rel in target_rels:
			fp = self.__repo_root / rel
			src = fp.read_text(encoding='utf-8', errors='replace')
			updated = self.sync_source(rel, src)
			if updated != src:
				changed.append(rel)
				if apply:
					# 2026-12-31
					# "Write synchronized PHP Xref files atomically via dfh_replace_bytes":
					# https://github.com/dmitry-ai/harness/issues/1457
					dfh_replace_bytes(fp, updated.replace('\r\n', '\n').encode('utf-8'))
		return {'applied': apply, 'changed_count': len(changed), 'changed_files': changed, 'file_count': len(target_rels), 'lang': 'php', 'repo': self.__repo_root.as_posix(), 'valid': True}
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.__iter_repo_php_files()`
	@classmethod
	def __apply_overrides(cls, found: set[str], ov: dict[str, str | None]) -> None:
		for rel, txt in ov.items():
			if df_path_suffix(rel) in cls.PHP_SUFFIXES and (not cls.__is_skipped(rel)):
				if None is txt:
					found.discard(rel)
				else:
					found.add(rel)
	# 2026-12-27
	# "Ratchet untouched legacy override methods in Xref check_file_local":
	# https://github.com/dmitry-ai/harness/issues/1118
	# @used-by :meth:`Syncer.check_file_local()`
	@classmethod
	def __build_baseline_slices(cls, rel_posix: str, baseline_source: str | None, strict_existing: bool) -> tuple[set[str], dict[str, set[tuple[str, ...]]]]:
		base_missing: set[str] = set()
		slices: dict[str, set[tuple[str, ...]]] = {}
		if None is not baseline_source and (not strict_existing):
			suf = df_path_suffix(rel_posix) or '.php'
			b_lines = baseline_source.splitlines()
			b_info = NonPySymbolScanner.build_info(rel_posix, baseline_source, suf)
			b_spans = b_info['spans']
			for qn, st, def_ln, _ in cls.__extract_callable_symbols(b_info):
				bh = cls.__parse_phpdoc_block(b_lines, st)
				if not bh['used_by']:
					base_missing.add(qn)
				doc_st = bh['start_line'] if bh['has_block'] else st
				slices.setdefault(qn, set()).add(OverrideRatchet.slice_symbol(b_lines, doc_st, b_spans.get(st, (st, def_ln, 'func'))[1]))
		return (base_missing, slices)
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.sync_source()`
	@classmethod
	def __build_doc_edit(cls, lines: list[str], st: int, callers: set[str]) -> tuple[int, int, list[str]] | None:
		hdr = cls.__parse_phpdoc_block(lines, st)
		merged = sorted(dict.fromkeys((*hdr['used_by'], *callers)), key=cls.__used_by_sort_key)
		r: tuple[int, int, list[str]] | None = None
		if merged and (hdr['has_block'] or callers):
			indent = cls.__leading_indent(lines[st - 1])
			if hdr['has_block']:
				orig = lines[hdr['start_line'] - 1:hdr['end_line']]
				repl = cls.__rewrite_docblock(orig, merged, indent)
				if repl != orig:
					r = (hdr['start_line'] - 1, hdr['end_line'], repl)
			else:
				r = (st - 1, st - 1, [f'{indent}/**', *(f'{indent} * @used-by {v}' for v in merged), f'{indent} */'])
		return r
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.sync_source()`
	@classmethod
	def __collect_self_callers(cls, lines: list[str], syms: list[tuple[str, int, int, str]], spans: dict[int, tuple[int, int, str]]) -> dict[tuple[str, str], set[str]]:
		callers: dict[tuple[str, str], set[str]] = {}
		for qname, st, def_ln, kind in syms:
			if 'method' != kind or '.' not in qname:
				continue
			cls_name, meth_name = qname.rsplit('.', 1)
			en = spans.get(st, (st, def_ln, 'func'))[1]
			body = cls.__STRIP_RE.sub(' ', '\n'.join(lines[def_ln - 1:en]))
			for m in cls.__SELF_CALL_RE.finditer(body):
				callee = m.group(1).lower()
				if callee != meth_name.lower():
					callers.setdefault((cls_name, callee), set()).add(f'self::{meth_name}()')
		return callers
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.__build_baseline_slices()`
	# @used-by :meth:`Syncer.check_file_local()`
	# @used-by :meth:`Syncer.sync_source()`
	@staticmethod
	def __extract_callable_symbols(info: dict) -> list[tuple[str, int, int, str]]:
		out: list[tuple[str, int, int, str]] = []
		for qname, defs in info['symbols'].items():
			for st, def_ln, kind in defs:
				if kind in ('function', 'method'):
					out.append((qname, st, def_ln, kind))
		return sorted(out, key=lambda x: x[1])
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.check_file_local()`
	@classmethod
	def __has_php8_override(cls, lines: list[str], st: int, def_ln: int) -> bool:
		return any((None is not cls.__ATTR_OVERRIDE_RE.search(lines[ln - 1]) for ln in range(max(1, st), min(len(lines), def_ln) + 1)))
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.__apply_overrides()`
	# @used-by :meth:`Syncer.__iter_repo_php_files()`
	@classmethod
	def __is_skipped(cls, rel: str) -> bool:
		return any((p.lower() in cls.__SKIP_PARTS for p in Path(rel).parts))
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.check_repo()`
	# @used-by :meth:`Syncer.sync()`
	@classmethod
	def __iter_repo_php_files(cls, repo: Path, files: list[str] | None, ov: dict[str, str | None]) -> list[str]:
		if None is not files:
			r = sorted({rel for f in files for rel in (cls.__norm_rel(f),) if df_path_suffix(rel) in cls.PHP_SUFFIXES and (not cls.__is_skipped(rel)) and ((rel in ov and None is not ov[rel]) or (rel not in ov and (repo / rel).is_file()))})
		else:
			found = cls.__walk_repo_php_files(repo)
			cls.__apply_overrides(found, ov)
			r = sorted(found)
		return r
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.__build_doc_edit()`
	@staticmethod
	def __leading_indent(line: str) -> str:
		return line[:len(line) - len(line.lstrip(' \t'))]
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.__iter_repo_php_files()`
	# @used-by :meth:`Syncer.check_repo()`
	@staticmethod
	def __norm_rel(raw: str) -> str:
		norm = Path(str(raw or '').replace('\\', '/')).as_posix()
		while norm.startswith('./') or norm.startswith('/'):
			norm = norm[2:] if norm.startswith('./') else norm[1:]
		return norm
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.__build_baseline_slices()`
	# @used-by :meth:`Syncer.__build_doc_edit()`
	# @used-by :meth:`Syncer.check_file_local()`
	@classmethod
	def __parse_phpdoc_block(cls, lines: list[str], start_ln: int) -> dict:
		idx = start_ln - 2
		r: dict = {'end_line': 0, 'has_block': False, 'has_override': False, 'has_test': False, 'see': [], 'start_line': 0, 'used_by': []}
		if 0 <= idx and lines[idx].rstrip().endswith('*/'):
			s = lines[idx].lstrip()
			if s.startswith('/**') and (not s.startswith('/***')) and 4 < len(s.rstrip()) and ('*/' not in s.rstrip()[3:-2]):
				r = cls.__parse_phpdoc_tags([lines[idx]], idx + 1, idx + 1)
			elif s.startswith(('*', '*/')):
				st_idx = cls.__walk_multiline_doc_start(lines, idx)
				if -1 != st_idx:
					r = cls.__parse_phpdoc_tags(lines[st_idx:idx + 1], st_idx + 1, idx + 1)
		return r
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.__parse_phpdoc_block()`
	@classmethod
	def __parse_phpdoc_tags(cls, raw_lines: list[str], st: int, en: int) -> dict:
		has_ov, has_test, see, used_by = (False, False, [], [])
		for raw in raw_lines:
			s = raw.strip().removeprefix('/**').removesuffix('*/').strip().lstrip('*').strip()
			has_test = has_test or None is not cls.__TAG_TEST_RE.search(s)
			has_ov = has_ov or None is not cls.__TAG_OVERRIDE_RE.search(s)
			used_by.extend((m.group(1).strip() for m in cls.__TAG_USED_BY_RE.finditer(s)))
			see.extend((m.group(1).strip() for m in cls.__TAG_SEE_RE.finditer(s)))
		return {'end_line': en, 'has_block': True, 'has_override': has_ov, 'has_test': has_test, 'see': see, 'start_line': st, 'used_by': used_by}
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.__build_doc_edit()`
	@classmethod
	def __rewrite_docblock(cls, raw_lines: list[str], merged: list[str], indent: str) -> list[str]:
		if 1 == len(raw_lines):
			r = cls.__rewrite_single_docblock(raw_lines[0], merged, indent)
		else:
			r = cls.__rewrite_multiline_docblock(raw_lines, merged, indent)
		return r
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.__rewrite_multiline_docblock()`
	@classmethod
	def __rewrite_ml_hit(cls, inner: str, flags: tuple[bool, bool, bool], merged: list[str], indent: str) -> tuple[list[str], bool]:
		is_open, is_close, inserted = flags
		kept = ' '.join(cls.__STRIP_USED_BY_RE.sub('', inner).split())
		out = [f'{indent}/**'] if is_open else []
		if kept:
			out.append(f'{indent} * {kept}')
		if not inserted:
			out.extend((f'{indent} * @used-by {v}' for v in merged))
			inserted = True
		if is_close:
			out.append(f'{indent} */')
		return (out, inserted)
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.__rewrite_docblock()`
	@classmethod
	def __rewrite_multiline_docblock(cls, raw_lines: list[str], merged: list[str], indent: str) -> list[str]:
		out, inserted, last = ([], False, len(raw_lines) - 1)
		for pos, raw in enumerate(raw_lines):
			is_open, is_close = (0 == pos, last == pos)
			inner = raw.strip().removeprefix('/**' if is_open else '').removesuffix('*/' if is_close else '').strip().lstrip('*').strip()
			if cls.__TAG_USED_BY_RE.search(inner):
				chunk, inserted = cls.__rewrite_ml_hit(inner, (is_open, is_close, inserted), merged, indent)
				out.extend(chunk)
			else:
				if is_close and (not inserted):
					out.extend((f'{indent} * @used-by {v}' for v in merged))
					inserted = True
				out.append(raw)
		return out
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.__rewrite_docblock()`
	@classmethod
	def __rewrite_single_docblock(cls, line: str, merged: list[str], indent: str) -> list[str]:
		inner = line.strip().removeprefix('/**').removesuffix('*/').strip()
		kept = ' '.join(cls.__STRIP_USED_BY_RE.sub('', inner).split())
		expected_single = f'{kept} @used-by {merged[0]}' if kept else f'@used-by {merged[0]}'
		if 1 == len(merged) and expected_single == inner:
			r = [line]
		else:
			prefix = [f'{indent} * {kept}'] if kept else []
			r = [f'{indent}/**', *prefix, *(f'{indent} * @used-by {v}' for v in merged), f'{indent} */']
		return r
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.__build_doc_edit()`
	@staticmethod
	def __used_by_sort_key(val: str) -> tuple[int, str, str]:
		v = val.strip()
		tok = v.split()[0] if v else ''
		if v.startswith(('self::', '$this->', 'static::')):
			tier = 0
		elif tok.endswith('()') and ('\\' not in tok) and ('::' not in tok):
			tier = 1
		elif tok.startswith('\\') or '::' in tok:
			tier = 2
		else:
			tier = 3
		return (tier, v.casefold(), v)
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.__parse_phpdoc_block()`
	@staticmethod
	def __walk_multiline_doc_start(lines: list[str], end_idx: int) -> int:
		j, r = (end_idx - 1, -1)
		while 0 <= j:
			s = lines[j].lstrip()
			if '*/' in s:
				break
			if s.startswith('/**') and (not s.startswith('/***')):
				r = j
				break
			if not s.startswith('*'):
				break
			j -= 1
		return r
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.__iter_repo_php_files()`
	@classmethod
	def __walk_repo_php_files(cls, repo: Path) -> set[str]:
		found: set[str] = set()
		for dirpath, dirs, fnames in os.walk(repo):
			dirs[:] = [d for d in sorted(dirs) if d not in cls.__SKIP_PARTS and d.lower() not in cls.__SKIP_PARTS]
			base = Path(dirpath)
			for fname in sorted(fnames):
				if df_path_suffix(fname) in cls.PHP_SUFFIXES:
					found.add((base / fname).relative_to(repo).as_posix())
		return found
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.check()`
	# @used-by :meth:`Syncer.check_repo()`
	# @used-by tests/81–100/85.py::T85::t1
	# @used-by tests/81–100/85.py::T85::t10
	# @used-by tests/81–100/85.py::T85::t11
	# @used-by tests/81–100/85.py::T85::t6
	# @used-by tests/81–100/85.py::T85::t8
	# @used-by tests/81–100/85.py::T85::t9
	@classmethod
	def check_file_local(cls, rel_posix: str, source: str, *, baseline_source: str | None=None, strict_existing: bool=False) -> list[str]:
		suf = df_path_suffix(rel_posix) or '.php'
		lines = (source or '').splitlines()
		info = NonPySymbolScanner.build_info(rel_posix, source or '', suf)
		syms, spans = (cls.__extract_callable_symbols(info), info['spans'])
		# 2026-12-27
		# "Ratchet untouched legacy override methods in Xref check_file_local":
		# https://github.com/dmitry-ai/harness/issues/1118
		base_missing, base_slices = cls.__build_baseline_slices(rel_posix, baseline_source, strict_existing)
		errs: list[str] = []
		for qn, st, def_ln, kind in syms:
			hdr = cls.__parse_phpdoc_block(lines, st)
			is_ov = hdr['has_override'] or cls.__has_php8_override(lines, st, def_ln)
			cur_slice = OverrideRatchet.slice_symbol(lines, hdr['start_line'] if hdr['has_block'] else st, spans.get(st, (st, def_ln, 'func'))[1])
			if is_ov and OverrideRatchet.is_untouched_override(qn, cur_slice, base_slices, strict_existing=strict_existing):
				continue
			if is_ov and (not hdr['see']):
				errs.append(f'XREF: {rel_posix}:{def_ln} PHP @override method {qn} missing @see reference')
			if is_ov and (not hdr['used_by']):
				errs.append(f'XREF: {rel_posix}:{def_ln} PHP @override method {qn} missing @used-by reference')
			# 2026-12-30
			# "Validate non-PHP @used-by paths and plugin @see entries in PHP Xref Syncer":
			# https://github.com/dmitry-ai/harness/issues/1388
			elif (not is_ov) and (not hdr['has_test']) and (not hdr['used_by']) and (not PhpDocPolicy.is_plugin_see_method(rel_posix, qn, hdr)) and (strict_existing or qn not in base_missing):
				errs.append(f'XREF: {rel_posix}:{def_ln} PHP {kind} {qn} missing @used-by')
		return [*errs, *PhpDocPolicy.ratchet_non_php_used_by(rel_posix, lines, baseline_source, strict_existing)]
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Df.Harness.Xref.Engine.Engine.check()`
	# @used-by tests/81–100/85.py::T85::t4
	# @used-by tests/81–100/85.py::T85::t7
	@classmethod
	def check_repo(cls, repo_root: Path, *, files: list[str] | None=None, overrides_map: dict[str, str | None] | None=None) -> dict:
		root = Path(repo_root).resolve()
		ov = {cls.__norm_rel(k): v for k, v in (overrides_map or {}).items()}
		target_rels = cls.__iter_repo_php_files(root, files, ov)
		errs: list[str] = []
		for rel in target_rels:
			txt = ov[rel] if rel in ov else (root / rel).read_text(encoding='utf-8', errors='replace')
			if None is not txt:
				errs.extend(cls.check_file_local(rel, txt, strict_existing=True))
		return {'file_count': len(target_rels), 'issue_count': len(errs), 'issues': errs, 'lang': 'php', 'repo': root.as_posix(), 'valid': not errs}
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	# @used-by :meth:`Syncer.sync()`
	# @used-by tests/81–100/85.py::T85::t3
	# @used-by tests/81–100/85.py::T85::t6
	@classmethod
	def sync_source(cls, rel_posix: str, source: str) -> str:
		suf = df_path_suffix(rel_posix) or '.php'
		info = NonPySymbolScanner.build_info(rel_posix, source or '', suf)
		lines = (source or '').splitlines()
		syms = cls.__extract_callable_symbols(info)
		callers_map = cls.__collect_self_callers(lines, syms, info['spans'])
		edits: list[tuple[int, int, list[str]]] = []
		for qn, st, _, kind in syms:
			cls_name, m_low = (qn.rsplit('.', 1)[0], qn.rsplit('.', 1)[1].lower()) if 'method' == kind and '.' in qn else ('', '')
			ed = cls.__build_doc_edit(lines, st, callers_map.get((cls_name, m_low), set()))
			if None is not ed:
				edits.append(ed)
		for st_i, en_i, repl in sorted(edits, key=lambda x: x[0], reverse=True):
			lines[st_i:en_i] = repl
		trailing = '\n' if (source or '').endswith('\n') else ''
		return '\n'.join(lines) + trailing

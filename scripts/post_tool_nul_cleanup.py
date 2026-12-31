# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit
import json
import os
import stat
SHELL_TOOLS = frozenset({'bash', 'exec', 'exec_command', 'run_command', 'shell'})
_DIR_KEYS = ('Cwd', 'DirectoryPath', 'cwd', 'workdir')
_REPARSE_ATTR = getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400)
# 2026-12-31
# "Clean stray Windows nul files in PostToolDeltaHook": https://github.com/dmitry-ai/harness/issues/1556
# @used-by :func:`_parse_dir_path()`
def _ancestors_safe(cand: Path) -> bool:
	r = '..' not in cand.parts
	if r:
		for seg in (cand, *cand.parents):
			if seg == seg.parent:
				continue
			raw_seg = str(seg).rstrip('\\/')
			try:
				st = os.lstat(raw_seg)
			except OSError:
				r = False
				break
			is_junc = hasattr(seg, 'is_junction') and seg.is_junction()
			if stat.S_ISLNK(st.st_mode) or (getattr(st, 'st_file_attributes', 0) & _REPARSE_ATTR) or seg.is_symlink() or is_junc:
				r = False
				break
	return r
# 2026-12-31
# "Clean stray Windows nul files in PostToolDeltaHook": https://github.com/dmitry-ai/harness/issues/1556
# @used-by :func:`clean_payload_stray_nul()`
def _coerce_args(raw: Any) -> dict[str, Any]:
	r: dict[str, Any] = {}
	if isinstance(raw, Mapping):
		r = dict(raw)
	elif isinstance(raw, str) and raw.strip():
		try:
			parsed = json.loads(raw)
		except ValueError:
			parsed = None
		if isinstance(parsed, Mapping):
			r = dict(parsed)
	return r
# 2026-12-31
# "Clean stray Windows nul files in PostToolDeltaHook": https://github.com/dmitry-ai/harness/issues/1556
# @used-by :func:`clean_args_stray_nul()`
def _collect_dirs(args: Mapping[str, Any], payload: Mapping[str, Any]) -> list[Path]:
	base = _parse_dir_path(payload.get('cwd'))
	dirs: list[Path] = []
	seen: set[str] = set()
	for cand in (base, *(_parse_dir_path(args.get(k), base=base) for k in _DIR_KEYS)):
		key = str(cand).lower() if None is not cand else ''
		if None is not cand and key not in seen:
			seen.add(key)
			dirs.append(cand)
	return dirs
# 2026-12-31
# "Clean stray Windows nul files in PostToolDeltaHook": https://github.com/dmitry-ai/harness/issues/1556
# @used-by :func:`_decode_raw_path()`
def _decode_file_uri(uri: str) -> str:
	parsed = urlsplit(uri)
	path, host = (unquote(parsed.path), unquote(parsed.netloc))
	if 2 == len(host) and host[0].isalpha() and ':' == host[1]:
		path = host + path
	elif host and 'localhost' != host.casefold():
		path = '//' + host + path
	trimmed = path.lstrip('/')
	return trimmed if 3 <= len(trimmed) and trimmed[0].isalpha() and ':' == trimmed[1] and trimmed[2] in ('/', '\\') else path
# 2026-12-31
# "Clean stray Windows nul files in PostToolDeltaHook": https://github.com/dmitry-ai/harness/issues/1556
# @used-by :func:`_parse_dir_path()`
def _decode_raw_path(raw: str) -> str:
	txt = _decode_file_uri(raw) if 'file:' == raw[:5].casefold() else raw
	if '\\\\?\\unc\\' == txt[:8].lower():
		txt = '\\\\' + txt[8:]
	elif txt.startswith('\\\\?\\') and 7 <= len(txt) and txt[4].isalpha() and ':' == txt[5] and txt[6] in ('/', '\\'):
		txt = txt[4:]
	norm = txt.replace('\\', '/')
	for pref in ('/cygdrive/', '/mnt/'):
		if norm.startswith(pref) and len(pref) < len(norm) and norm[len(pref)].isalpha():
			rest = norm[len(pref) + 1:]
			if '' == rest or rest.startswith('/'):
				txt = f"{norm[len(pref)].upper()}:/{rest.lstrip('/')}"
				break
	return txt
# 2026-12-31
# "Clean stray Windows nul files in PostToolDeltaHook": https://github.com/dmitry-ai/harness/issues/1556
# @used-by :func:`_unlink_stray_nul()`
def _ext_nul_path(directory: Path) -> str:
	raw = str(directory).rstrip('\\/')
	if raw.startswith('\\\\?\\'):
		r = f'{raw}\\nul'
	elif raw.startswith('\\\\'):
		r = f'\\\\?\\UNC\\{raw[2:]}\\nul'
	else:
		r = f'\\\\?\\{raw}\\nul'
	return r
# 2026-12-31
# "Clean stray Windows nul files in PostToolDeltaHook": https://github.com/dmitry-ai/harness/issues/1556
# @used-by :func:`_collect_dirs()`
def _parse_dir_path(raw: Any, *, base: Path | None=None) -> Path | None:
	text = raw.strip() if isinstance(raw, str) else ''
	r: Path | None = None
	if text:
		try:
			cand = Path(_decode_raw_path(text))
			cand = base / cand if (not cand.is_absolute()) and None is not base and (not cand.drive) else cand
			if cand.is_absolute() and _ancestors_safe(cand):
				res = cand.resolve()
				if res.is_dir():
					r = res
		except (OSError, RuntimeError, ValueError):
			r = None
	return r
# 2026-12-31
# "Clean stray Windows nul files in PostToolDeltaHook": https://github.com/dmitry-ai/harness/issues/1556
# @used-by :func:`clean_args_stray_nul()`
def _unlink_stray_nul(directory: Path) -> None:
	ext = _ext_nul_path(directory)
	try:
		st = os.lstat(ext)
	except OSError:
		st = None
	if None is not st and stat.S_ISREG(st.st_mode) and (not stat.S_ISLNK(st.st_mode)) and (not (getattr(st, 'st_file_attributes', 0) & _REPARSE_ATTR)):
		try:
			os.unlink(ext)
		except OSError:
			pass
# 2026-12-31
# "Clean stray Windows nul files in PostToolDeltaHook": https://github.com/dmitry-ai/harness/issues/1556
# @used-by :func:`clean_payload_stray_nul()`
# @used-by :meth:`Df.Harness.Hook.PostToolDeltaHook.PostToolDeltaHook.evaluate()`
# @used-by tests/221–240/229.py::T229::t4
def clean_args_stray_nul(args: Mapping[str, Any], payload: Mapping[str, Any]) -> None:
	if 'nt' == os.name:
		try:
			for directory in _collect_dirs(args, payload):
				_unlink_stray_nul(directory)
		except Exception:
			pass
# 2026-12-31
# "Clean stray Windows nul files in PostToolDeltaHook": https://github.com/dmitry-ai/harness/issues/1556
# @used-by :func:`check_post_tool_delta.evaluate_post_tool_payload()`
def clean_payload_stray_nul(payload: Any) -> None:
	try:
		if isinstance(payload, Mapping) and isinstance((tc := payload.get('toolCall')), Mapping) and str(tc.get('name') or '').strip() in SHELL_TOOLS:
			clean_args_stray_nul(_coerce_args(tc.get('args')), payload)
	except Exception:
		pass

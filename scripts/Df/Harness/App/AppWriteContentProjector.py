# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from itertools import accumulate
from pathlib import Path
from typing import Any
import posixpath
import re
# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
class AppWriteContentProjector:
	__DIR_ARG_KEYS = ('Cwd', 'DirectoryPath', 'workdir')
	__EDIT_LIST_KEYS = (('Edits', 'Target', 'Replacement'), ('ReplacementChunks', 'TargetContent', 'ReplacementContent'))
	__EDIT_PAIR_KEYS = (('Target', 'Replacement'), ('TargetContent', 'ReplacementContent'), ('oldString', 'newString'), ('old_string', 'new_string'))
	__FILE_ARG_KEYS = ('AbsolutePath', 'Path', 'TargetFile', 'filePath', 'file_path', 'path')
	__GNU_META_PREFIXES = ('deleted file mode ', 'diff --git ', 'index ', 'new file mode ', 'new mode ', 'old mode ', 'rename from ', 'rename to ')
	__HUNK_HDR_RE = re.compile(r'^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@')
	__PATCH_HEADERS = ('*** Add File: ', '*** Delete File: ', '*** Move to: ', '*** Update File: ')
	__PATCH_TEXT_KEYS = ('patchText', 'input', 'patch', 'diff')
	__WRITE_TOOLS = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	RULE_EDIT_TOOLS = __WRITE_TOOLS | frozenset({'apply_patch', 'patch'})
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`AppWriteContentProjector.__compute_patch_content()`
	# @used-by :meth:`AppWriteContentProjector.__project_patch()`
	@classmethod
	def __apply_patch_hunks(cls, old_disk: str | None, body: list[str], *, strict: bool=False) -> tuple[str | None, bool]:
		# 2026-12-27
		# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
		# https://github.com/dmitry-ai/harness/issues/1071
		if None is old_disk:
			r: tuple[str | None, bool] = ('\n'.join((ln[1:] for ln in body if ln.startswith('+'))), True)
		else:
			cur: str | None = old_disk.replace('\r\n', '\n')
			ok = True
			for hunk in cls.__split_hunks(body):
				cur, h_ok = cls.__apply_single_hunk(cur, hunk, strict=strict)
				ok = ok and h_ok
				if None is cur:
					break
			r = (cur, ok)
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`AppWriteContentProjector.__apply_patch_hunks()`
	@staticmethod
	def __apply_single_hunk(cur: str, hunk: list[str], *, strict: bool=False) -> tuple[str | None, bool]:
		# 2026-12-27
		# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
		# https://github.com/dmitry-ai/harness/issues/1071
		old_s = '\n'.join((ln[1:] for ln in hunk if ln.startswith((' ', '-'))))
		new_s = '\n'.join((ln[1:] for ln in hunk if ln.startswith((' ', '+'))))
		if old_s and old_s in cur:
			r: tuple[str | None, bool] = (cur.replace(old_s, new_s, 1), True)
		else:
			add = '\n'.join((ln[1:] for ln in hunk if ln.startswith('+')))
			r = (None, False) if old_s and strict else (f'{cur}\n{add}' if cur and add else (add or cur), not old_s)
		return r
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.__project_edit()`
	@staticmethod
	def __apply_spans(base: str, spans: list[tuple[int, int, str]], missed: list[str], strict: bool) -> tuple[str | None, bool]:
		ordered = sorted(spans, key=lambda sp: (sp[0], sp[1]))
		ok = (not missed) and all((ordered[i][1] <= ordered[i + 1][0] for i in range(len(ordered) - 1)))
		if strict and (not ok):
			r: tuple[str | None, bool] = (None, False)
		else:
			cur, prev = (base, len(base) + 1)
			for lo, hi, rep in reversed(ordered):
				if hi <= prev:
					cur, prev = (cur[:lo] + rep + cur[hi:], lo)
			r = ('\n'.join(filter(None, (cur, *missed))) if missed else cur, ok)
		return r
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.project_tool_edits()`
	# @used-by :meth:`AppWriteContentProjector.target_paths()`
	@classmethod
	def __base_cwd(cls, args: Mapping[str, Any], payload: Mapping[str, Any] | None) -> Path | None:
		pay_cwd = cls.__join_path(cls.__payload_dir(payload), None)
		arg_dir = cls.__first_arg(args, cls.__DIR_ARG_KEYS)
		return cls.__join_path(arg_dir, pay_cwd) if arg_dir else pay_cwd
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.__project_edit()`
	@classmethod
	def __collect_edit_specs(cls, name: str, args: Mapping[str, Any]) -> list[tuple[str, str, int | None, int | None, bool]]:
		d_m = 'edit_file' == name
		mk = lambda it, tk, rk: (str(it.get(tk) or ''), str(it.get(rk) or ''), it['StartLine'] if int is type(it.get('StartLine')) else None, it['EndLine'] if int is type(it.get('EndLine')) else None, d_m or bool(it.get('AllowMultiple') or it.get('replaceAll') or it.get('replace_all')))
		for lk, tk, rk in cls.__EDIT_LIST_KEYS:
			if (items := [it for it in (args.get(lk) or ()) if isinstance(it, Mapping)]):
				r = [mk(it, tk, rk) for it in items]
				break
		else:
			r = [mk(args, tk, rk) for tk, rk in cls.__EDIT_PAIR_KEYS if isinstance(args.get(rk), str)]
		return r
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.compute_content()`
	@classmethod
	def __compute_patch_content(cls, dst_p: Path, patch_section: tuple[Any, ...]) -> tuple[str, str | None]:
		base_d = dst_p.read_text(encoding='utf-8-sig', errors='replace') if dst_p.is_file() else None
		hdr = patch_section[1]
		if '*** Delete File: ' == hdr:
			raw_txt = ''
		elif '*** Add File: ' == hdr:
			raw_txt = cls.__apply_patch_hunks(None, patch_section[2], strict=False)[0] or ''
		else:
			src_p = patch_section[3] if 4 <= len(patch_section) and isinstance(patch_section[3], Path) else dst_p
			src_d = base_d if src_p == dst_p else (src_p.read_text(encoding='utf-8-sig', errors='replace') if src_p.is_file() else None)
			raw_txt = cls.__apply_patch_hunks(src_d, patch_section[2], strict=False)[0] or ''
		return (raw_txt, base_d)
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.__project_edit()`
	@staticmethod
	def __find_spec_spans(base: str, offs: list[int], spec: tuple[str, str, int | None, int | None, bool]) -> list[tuple[int, int, str]]:
		tgt, rep, s_ln, e_ln, multi = (spec[0].replace('\r\n', '\n'), spec[1].replace('\r\n', '\n'), spec[2], spec[3], spec[4])
		n_r = len(offs) - 1
		has_w = None is not s_ln and None is not e_ln and 1 <= s_ln <= e_ln
		lo, hi = (offs[min(n_r, max(0, s_ln - 1))], min(len(base), offs[min(n_r, e_ln)])) if has_w else (0, len(base))
		spans: list[tuple[int, int, str]] = []
		pos = base.find(tgt, lo, hi) if tgt else -1
		while -1 != pos:
			spans.append((pos, pos + len(tgt), rep))
			pos = base.find(tgt, pos + len(tgt), hi) if multi else -1
		return spans
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.__base_cwd()`
	# @used-by :meth:`AppWriteContentProjector.extract_patch_sections()`
	# @used-by :meth:`AppWriteContentProjector.might_touch_shared_rule()`
	# @used-by :meth:`AppWriteContentProjector.project_tool_edits()`
	# @used-by :meth:`AppWriteContentProjector.target_paths()`
	@staticmethod
	def __first_arg(args: Mapping[str, Any], keys: tuple[str, ...]) -> str:
		return next((v for k in keys if (v := str(args.get(k) or '').strip())), '')
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.__parse_gnu_entries()`
	@staticmethod
	def __gnu_entry(sec: tuple[str, str, list[str]], base_cwd: Path | None, join_fn: Callable[[str, Path | None], Path | None]) -> tuple[str, Path, Path | None, list[str]] | None:
		src, dst = (join_fn(sec[0], base_cwd) if sec[0] else None, join_fn(sec[1], base_cwd) if sec[1] else None)
		if None is dst:
			r: tuple[str, Path, Path | None, list[str]] | None = ('*** Delete File: ', src, None, sec[2]) if None is not src else None
		else:
			r = ('*** Add File: ', dst, None, sec[2]) if None is src else ('*** Update File: ', src if src.is_file() else dst, dst if src != dst else None, sec[2])
		return r
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.__base_cwd()`
	# @used-by :meth:`AppWriteContentProjector.__project_patch()`
	# @used-by :meth:`AppWriteContentProjector.project_tool_edits()`
	# @used-by :meth:`AppWriteContentProjector.target_paths()`
	@staticmethod
	def __join_path(raw: str, base_cwd: Path | None) -> Path | None:
		s = raw.strip()
		if not s:
			r: Path | None = None
		else:
			if s.lower().startswith('file://'):
				from Df.Core.Codec.FileUriCodec import FileUriCodec
				s = FileUriCodec.decode_file_uri(s)
			cand = Path(s)
			r = ((base_cwd / cand) if None is not base_cwd and (not cand.is_absolute()) else cand).resolve()
		return r
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.might_touch_shared_rule()`
	@staticmethod
	def __norm_fast_path(raw: str) -> str:
		s = raw.strip()
		if s.lower().startswith('file://'):
			from Df.Core.Codec.FileUriCodec import FileUriCodec
			s = FileUriCodec.decode_file_uri(s)
		return s.replace('\\', '/')
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.__parse_patch_entries()`
	@classmethod
	def __parse_codex_entries(cls, lines: list[str], base_cwd: Path | None, join_fn: Callable[[str, Path | None], Path | None]) -> list[list[Any]]:
		entries: list[list[Any]] = []
		for ln in lines:
			if '*** End Patch' == ln.rstrip():
				break
			hdr = next((h for h in cls.__PATCH_HEADERS if ln.startswith(h)), '')
			if hdr:
				res = join_fn(ln[len(hdr):].strip(), base_cwd)
				if '*** Move to: ' == hdr and entries and '*** Update File: ' == entries[-1][0]:
					entries[-1][2] = res
				elif None is not res:
					entries.append([hdr, res, None, []])
			elif entries:
				entries[-1][3].append(ln)
		return entries
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.__parse_patch_entries()`
	@classmethod
	def __parse_gnu_entries(cls, lines: list[str], base_cwd: Path | None, join_fn: Callable[[str, Path | None], Path | None]) -> list[tuple[str, Path, Path | None, list[str]]]:
		clean = lambda s: '' if '/dev/null' == (t := s.split('\t', 1)[0].strip().strip('"')) else (t[2:] if t.startswith(('a/', 'b/')) else t)
		raw_s, idx, old_rem, new_rem = ([], 0, 0, 0)
		while idx < len(lines):
			ln = lines[idx]
			if 0 == old_rem and 0 == new_rem and ln.startswith('--- ') and idx + 1 < len(lines) and lines[idx + 1].startswith('+++ '):
				raw_s.append((clean(ln[4:]), clean(lines[idx + 1][4:]), []))
				idx += 2
			else:
				if raw_s and (0 < old_rem or 0 < new_rem or (not ln.startswith(cls.__GNU_META_PREFIXES))):
					raw_s[-1][2].append(ln)
					old_rem, new_rem = cls.__step_gnu_hunk(ln, old_rem, new_rem)
				idx += 1
		return [e for sec in raw_s if None is not (e := cls.__gnu_entry(sec, base_cwd, join_fn))]
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.__project_patch()`
	# @used-by :meth:`AppWriteContentProjector.extract_patch_sections()`
	@classmethod
	def __parse_patch_entries(cls, raw: str, base_cwd: Path | None, join_fn: Callable[[str, Path | None], Path | None]) -> list[Any]:
		lines = raw.replace('\r\n', '\n').splitlines()
		return cls.__parse_codex_entries(lines, base_cwd, join_fn) if any((ln.startswith(('*** Begin Patch', *cls.__PATCH_HEADERS)) for ln in lines)) else cls.__parse_gnu_entries(lines, base_cwd, join_fn)
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.__base_cwd()`
	# @used-by :meth:`AppWriteContentProjector.might_touch_shared_rule()`
	@staticmethod
	def __payload_dir(payload: Mapping[str, Any] | None) -> str:
		p = payload if isinstance(payload, Mapping) else {}
		ws = p.get('workspacePaths') if isinstance(p.get('workspacePaths'), (list, tuple)) else ()
		return str(p.get('cwd') or '').strip() or next((str(v).strip() for v in ws if isinstance(v, str) and v.strip()), '')
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.__project_file_op()`
	@classmethod
	def __project_edit(cls, name: str, args: Mapping[str, Any], old_disk: str | None, strict: bool) -> tuple[str | None, bool]:
		specs = cls.__collect_edit_specs(name, args)
		if (None is old_disk and strict) or (not specs):
			r: tuple[str | None, bool] = (None if strict else (old_disk or ''), False)
		else:
			base = (old_disk or '').replace('\r\n', '\n')
			offs = [0, *accumulate((len(row) + 1 for row in base.split('\n')))]
			spans, missed = ([], [])
			for spec in specs:
				hits = cls.__find_spec_spans(base, offs, spec)
				if hits:
					spans.extend(hits)
				else:
					missed.append(spec[1].replace('\r\n', '\n'))
			txt, ok = cls.__apply_spans(base, spans, missed, strict)
			r = (txt, ok and None is not old_disk)
		return r
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.compute_content()`
	# @used-by :meth:`AppWriteContentProjector.project_tool_edits()`
	@classmethod
	def __project_file_op(cls, name: str, args: Mapping[str, Any], tgt: Path, strict: bool) -> tuple[str | None, bool, str | None]:
		is_w = name in ('write', 'write_file', 'write_to_file')
		old_d = tgt.read_text(encoding='utf-8-sig', errors='replace') if ((not strict) or (not is_w) or bool(args.get('Append'))) and tgt.is_file() else None
		if not is_w:
			txt, ok = cls.__project_edit(name, args, old_d, strict)
		else:
			cand = next((args[k] for k in ('Content', 'CodeContent', 'content') if isinstance(args.get(k), str)), None)
			txt, ok = (None, False) if None is cand else ((((old_d or '') + cand) if bool(args.get('Append')) else cand), True)
		return (txt, ok, old_d)
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.project_tool_edits()`
	@classmethod
	def __project_patch(cls, raw: str, base_cwd: Path | None, strict: bool) -> list[tuple[Path, str | None, bool]]:
		out: list[tuple[Path, str | None, bool]] = []
		for hdr, src, dst, body in cls.__parse_patch_entries(raw, base_cwd, cls.__join_path):
			if '*** Delete File: ' == hdr:
				out.append((src, '', True))
			else:
				old_d = None if '*** Add File: ' == hdr else (src.read_text(encoding='utf-8-sig', errors='replace') if src.is_file() else None)
				txt, ok = (None, False) if '*** Add File: ' != hdr and None is old_d and strict else cls.__apply_patch_hunks(old_d, body, strict=strict)
				out.extend([(src, '' if ok else None, ok), (dst, txt, ok)] if None is not dst and dst != src else [(src, txt, ok)])
		return out
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`AppWriteContentProjector.__apply_patch_hunks()`
	@staticmethod
	def __split_hunks(body_lines: list[str]) -> list[list[str]]:
		hunks: list[list[str]] = []
		for ln in body_lines:
			if ln.startswith('@@') or (not hunks):
				hunks.append([] if ln.startswith('@@') else [ln])
			else:
				hunks[-1].append(ln)
		return [h for h in hunks if h]
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`AppWriteContentProjector.__parse_gnu_entries()`
	@classmethod
	def __step_gnu_hunk(cls, ln: str, old_rem: int, new_rem: int) -> tuple[int, int]:
		if ln.startswith('@@') and None is not (m := cls.__HUNK_HDR_RE.match(ln)):
			r = (int(m.group(1)) if None is not m.group(1) else 1, int(m.group(2)) if None is not m.group(2) else 1)
		elif 0 < old_rem or 0 < new_rem:
			if ln.startswith('-'):
				r = (max(0, old_rem - 1), new_rem)
			elif ln.startswith('+'):
				r = (old_rem, max(0, new_rem - 1))
			else:
				r = (max(0, old_rem - 1), max(0, new_rem - 1)) if ln.startswith(' ') or ('' == ln) else (old_rem, new_rem)
		else:
			r = (0, 0)
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__run_selected()`
	# @used-by tests/41–60/41.py::T41::t8
	# @used-by tests/41–60/47.py::T47::t14
	@classmethod
	def compute_content(cls, name: str, args: Mapping[str, Any], target_path: str, patch_section: tuple[Any, ...] | None=None) -> tuple[str | None, str | None]:
		# 2026-12-27
		# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
		# https://github.com/dmitry-ai/harness/issues/1071
		if target_path and None is not patch_section:
			r: tuple[str | None, str | None] = cls.__compute_patch_content(Path(target_path), patch_section)
		elif target_path and name in cls.__WRITE_TOOLS:
			txt, _, old_d = cls.__project_file_op(name, args, Path(target_path), False)
			r = (txt if None is not txt else (old_d or ''), old_d)
		else:
			r = (None, None)
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`AppWriteContentProjector.target_paths()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__evaluate()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__extract_tool_arg_paths()`
	# @used-by tests/41–60/41.py::T41::t8
	# @used-by tests/41–60/47.py::T47::t14
	@classmethod
	def extract_patch_sections(cls, args: Mapping[str, Any], base_cwd: Path | None, join_fn: Callable[[str, Path | None], Path | None]) -> list[tuple[Any, ...]]:
		# 2026-12-27
		# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
		# https://github.com/dmitry-ai/harness/issues/1071
		raw = cls.__first_arg(args, cls.__PATCH_TEXT_KEYS)
		return [it for hdr, src, dst, body in (cls.__parse_patch_entries(raw, base_cwd, join_fn) if raw else ()) for it in ([(src, '*** Delete File: ', []), (dst, hdr, body, src)] if None is not dst and dst != src else [(src, hdr, body)])]
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :func:`agent_tools.gates.rules_semantic_ratchet.check()`
	# @used-by tests/41–60/47.py::T47::t12
	# @used-by tests/41–60/47.py::T47::t15
	@classmethod
	def might_touch_shared_rule(cls, name: str, args: Mapping[str, Any], payload: Mapping[str, Any] | None=None) -> bool:
		pay_d = cls.__norm_fast_path(cls.__payload_dir(payload)).rstrip('/')
		arg_d = cls.__norm_fast_path(cls.__first_arg(args, cls.__DIR_ARG_KEYS)).rstrip('/')
		d_raw = arg_d if arg_d and ((not pay_d) or arg_d.startswith('/') or (2 <= len(arg_d) and ':' == arg_d[1])) else (f'{pay_d}/{arg_d}' if arg_d else pay_d)
		d_norm = posixpath.normpath(d_raw).lower() if d_raw else ''
		dir_r = ('/rules/' in f'/{d_norm}/') and ('/.agents/rules/' not in f'/{d_norm}/')
		if name in ('apply_patch', 'patch'):
			low = cls.__first_arg(args, cls.__PATCH_TEXT_KEYS).replace('\\', '/').lower()
			r = '.md' in low and (dir_r or 'rules/' in low)
		else:
			p_raw = cls.__norm_fast_path(cls.__first_arg(args, cls.__FILE_ARG_KEYS))
			p_comb = p_raw if (not d_norm) or p_raw.startswith('/') or (2 <= len(p_raw) and ':' == p_raw[1]) else f'{d_norm}/{p_raw}'
			comb = f"/{posixpath.normpath(p_comb).lower().lstrip('/')}" if p_comb else ''
			r = p_raw.lower().endswith('.md') and ('/rules/' in comb) and ('/.agents/rules/' not in comb)
		return r
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.check_shared_rule_edit()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.check_shared_rule_semantic_ratchet()`
	# @used-by :meth:`Df.Harness.Gate.RulesBudgetGate.RulesBudgetGate.check()`
	# @used-by tests/41–60/47.py::T47::t11
	# @used-by tests/41–60/47.py::T47::t12
	@classmethod
	def project_tool_edits(cls, name: str, args: Mapping[str, Any], payload: Mapping[str, Any] | None=None, *, strict: bool=True) -> list[tuple[Path, str | None, bool]]:
		cwd = cls.__base_cwd(args, payload)
		if name in ('apply_patch', 'patch'):
			r = cls.__project_patch(raw, cwd, strict) if (raw := cls.__first_arg(args, cls.__PATCH_TEXT_KEYS)) else []
		elif name in cls.__WRITE_TOOLS and None is not (tgt := cls.__join_path(cls.__first_arg(args, cls.__FILE_ARG_KEYS), cwd)):
			r = [(tgt, *cls.__project_file_op(name, args, tgt, strict)[:2])]
		else:
			r = []
		return r
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`Df.Harness.Gate.AnalyticalToolCallSpecification.AnalyticalToolCallSpecification.__allows_mutating_tool()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__normalized_calls()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__policy_and_surfaces()`
	@classmethod
	def target_paths(cls, name: str, args: Mapping[str, Any], payload: Mapping[str, Any] | None=None) -> tuple[str, ...]:
		cwd = cls.__base_cwd(args, payload)
		if name in ('apply_patch', 'patch'):
			r = tuple(dict.fromkeys((str(s[0]) for s in cls.extract_patch_sections(args, cwd, cls.__join_path))))
		else:
			fp = cls.__join_path(cls.__first_arg(args, cls.__FILE_ARG_KEYS), cwd)
			r = (str(fp),) if None is not fp else ()
		return r
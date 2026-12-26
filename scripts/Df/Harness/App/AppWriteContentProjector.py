# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
class AppWriteContentProjector:
	__EDIT_LIST_KEYS = (('Edits', 'Target', 'Replacement'), ('ReplacementChunks', 'TargetContent', 'ReplacementContent'))
	__EDIT_PAIR_KEYS = (('Target', 'Replacement'), ('TargetContent', 'ReplacementContent'), ('oldString', 'newString'), ('old_string', 'new_string'))
	__PATCH_HEADERS = ('*** Add File: ', '*** Delete File: ', '*** Move to: ', '*** Update File: ')
	__WRITE_TOOLS = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`AppWriteContentProjector.compute_content()`
	@classmethod
	def __apply_patch_hunks(cls, old_disk: str | None, body_lines: list[str]) -> str:
		if None is old_disk:
			r = '\n'.join((ln[1:] for ln in body_lines if ln.startswith('+') and (not ln.startswith('+++'))))
		else:
			cur = old_disk.replace('\r\n', '\n')
			for hunk in cls.__split_hunks(body_lines):
				cur = cls.__apply_single_hunk(cur, hunk)
			r = cur
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`AppWriteContentProjector.__apply_patch_hunks()`
	@staticmethod
	def __apply_single_hunk(cur: str, hunk: list[str]) -> str:
		old_l = [ln[1:] for ln in hunk if ln.startswith((' ', '-')) and (not ln.startswith('---'))]
		new_l = [ln[1:] for ln in hunk if ln.startswith((' ', '+')) and (not ln.startswith('+++'))]
		old_s, new_s = ('\n'.join(old_l), '\n'.join(new_l))
		if old_s and old_s in cur:
			r = cur.replace(old_s, new_s, 1)
		else:
			added = [ln[1:] for ln in hunk if ln.startswith('+') and (not ln.startswith('+++'))]
			r = f'{cur}\n' + '\n'.join(added) if cur and added else ('\n'.join(added) if added else cur)
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`AppWriteContentProjector.__compute_write_content()`
	@classmethod
	def __collect_edit_pairs(cls, args: Mapping[str, Any]) -> list[tuple[str, str]]:
		pairs = [(str(it.get(tk) or ''), str(it.get(rk) or '')) for lk, tk, rk in cls.__EDIT_LIST_KEYS for it in (args.get(lk) or ()) if isinstance(it, Mapping)]
		if not pairs:
			pairs = [(str(args.get(tk) or ''), str(args.get(rk) or '')) for tk, rk in cls.__EDIT_PAIR_KEYS if isinstance(args.get(rk), str)]
		return pairs
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`AppWriteContentProjector.compute_content()`
	@classmethod
	def __compute_write_content(cls, name: str, args: Mapping[str, Any], target: Path) -> tuple[str, str | None]:
		old_disk = target.read_text(encoding='utf-8', errors='replace') if target.is_file() else None
		if name in ('write', 'write_file', 'write_to_file'):
			cand = next((args[k] for k in ('Content', 'CodeContent', 'content') if isinstance(args.get(k), str)), None)
			r = (cand if None is not cand else (old_disk or ''), old_disk)
		else:
			cur = (old_disk or '').replace('\r\n', '\n')
			for raw_tgt, raw_rep in cls.__collect_edit_pairs(args):
				tgt_s, rep_s = (raw_tgt.replace('\r\n', '\n'), raw_rep.replace('\r\n', '\n'))
				cur = cur.replace(tgt_s, rep_s) if tgt_s and tgt_s in cur else (f'{cur}\n{rep_s}' if cur and rep_s else (rep_s or cur))
			r = (cur, old_disk)
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`AppWriteContentProjector.__apply_patch_hunks()`
	@staticmethod
	def __split_hunks(body_lines: list[str]) -> list[list[str]]:
		hunks: list[list[str]] = []
		for ln in body_lines:
			if ln.startswith('@@'):
				hunks.append([])
			else:
				if not hunks:
					hunks.append([])
				hunks[-1].append(ln)
		return [h for h in hunks if h]
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__run_selected()`
	# @used-by tests/41–60/41.py::T41::t8
	@classmethod
	def compute_content(cls, name: str, args: Mapping[str, Any], target_path: str, patch_section: tuple[Path, str, list[str]] | None=None) -> tuple[str | None, str | None]:
		if None is not patch_section and target_path:
			p = Path(target_path)
			old_disk = p.read_text(encoding='utf-8', errors='replace') if p.is_file() else None
			raw_text = '' if '*** Delete File: ' == patch_section[1] else cls.__apply_patch_hunks(old_disk, patch_section[2])
			r: tuple[str | None, str | None] = (raw_text, old_disk)
		elif name in cls.__WRITE_TOOLS and target_path:
			r = cls.__compute_write_content(name, args, Path(target_path))
		else:
			r = (None, None)
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__evaluate()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__extract_tool_arg_paths()`
	# @used-by tests/41–60/41.py::T41::t8
	@classmethod
	def extract_patch_sections(cls, args: Mapping[str, Any], base_cwd: Path | None, join_fn: Callable[[str, Path | None], Path | None]) -> list[tuple[Path, str, list[str]]]:
		raw = str(args.get('patchText') or args.get('input') or args.get('patch') or args.get('diff') or '')
		out: list[tuple[Path, str, list[str]]] = []
		if '*** ' in raw:
			for ln in raw.splitlines():
				if '*** End Patch' == ln.strip():
					break
				hdr = next((h for h in cls.__PATCH_HEADERS if ln.startswith(h)), None)
				if None is not hdr:
					resolved = join_fn(ln[len(hdr):].strip(), base_cwd)
					if None is not resolved:
						out.append((resolved, hdr, []))
				elif out:
					out[-1][2].append(ln)
		return out
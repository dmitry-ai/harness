# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
import hashlib
import json
import re
# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
class JournalReferenceAttachmentReader:
	KIND = 'referenced_journal_spec'
	MAX_EXCERPT_CHARS = 4000
	MAX_READ_BYTES = 2097152
	MAX_REFS = 4
	__HEADING_NUM_RE = re.compile(r'^(\d+(?:\.\d+)*)(?:[.)\s]|$)')
	__REF_RE = re.compile(r'(?<![A-Za-z0-9_])\ua66e(M)?\.(\d+(?:\.\d+)*)\b')
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalReferenceAttachmentReader.__resolve_entry_file()`
	@staticmethod
	def __bucket_name(step: int) -> str:
		lo = ((step - 1) // 20) * 20 + 1
		return f'{lo}\u2013{lo + 19}'
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalReferenceAttachmentReader.load_for_turn()`
	@staticmethod
	def __cand_dirs(root_res: Path | None, j_res: Path | None, is_meta: bool) -> list[tuple[Path, Path]]:
		out: list[tuple[Path, Path]] = []
		if (not is_meta) and None is not j_res:
			out.extend(((j_res, j_res / '\u227a'), (j_res, j_res / 'res')))
		if None is not root_res:
			sub = '\U0001f56e/\ua66eM' if is_meta else '\ua66e'
			out.extend(((root_res, root_res / f'{sub}/\u227a'), (root_res, root_res / f'{sub}/res'), (root_res, root_res / f'_/{sub}/\u227a'), (root_res, root_res / f'_/{sub}/res')))
		return out
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalReferenceAttachmentReader.load_for_turn()`
	@classmethod
	def __collect_refs(cls, requests: Sequence[Mapping[str, Any]], clarifications: Sequence[Mapping[str, Any]]) -> list[tuple[bool, int, str, str]]:
		refs: list[tuple[bool, int, str, str]] = []
		seen: set[tuple[bool, int, str]] = set()
		for text in cls.__iter_texts(requests, clarifications):
			for m in cls.__REF_RE.finditer(text):
				is_meta = 'M' == m.group(1)
				step_s, _, sec = m.group(2).partition('.')
				step = int(step_s)
				key = (is_meta, step, sec)
				if 1 <= step and key not in seen and cls.MAX_REFS > len(refs):
					seen.add(key)
					refs.append((is_meta, step, sec, m.group(0)))
		return refs
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalReferenceAttachmentReader.__load_excerpt()`
	@classmethod
	def __extract_section(cls, body: str, section_path: str) -> str:
		from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
		r = ''
		for node in HeadingTreeParser.iter_all(HeadingTreeParser(body).parse()):
			m = cls.__HEADING_NUM_RE.match(node.title.strip())
			if None is not m and section_path == m.group(1):
				full = node.full_body
				r = f'{node.raw_line}\n{full}'.strip() if full else node.raw_line.strip()
				break
		return r
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalReferenceAttachmentReader.__read_turn_scope()`
	@staticmethod
	def __fallback_root(turns_dir: Path) -> Path | None:
		r: Path | None = None
		if ('\ua616', 'data', 'turns') == turns_dir.parts[-3:]:
			cand = turns_dir.parent.parent.parent
			r = cand.parent if '_' == cand.name and (cand.parent / 'code').is_dir() else cand
		return r
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalReferenceAttachmentReader.__resolve_entry_file()`
	@staticmethod
	def __is_confined_regular_file(boundary: Path, cand: Path) -> bool:
		r = False
		if cand.is_file() and (not HookWorkspaceLocator.is_link(cand)):
			try:
				resolved = cand.resolve()
				if resolved.is_relative_to(boundary):
					rel_parts = cand.relative_to(boundary).parts if cand.is_relative_to(boundary) else ()
					cur = boundary
					linked = False
					for part in rel_parts:
						cur = cur / part
						if HookWorkspaceLocator.is_link(cur):
							linked = True
							break
					r = not linked
			except OSError:
				r = False
		return r
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalReferenceAttachmentReader.__collect_refs()`
	@staticmethod
	def __iter_texts(requests: Sequence[Mapping[str, Any]], clarifications: Sequence[Mapping[str, Any]]) -> Iterator[str]:
		for item in requests or ():
			if isinstance(item, Mapping) and (txt := str(item.get('text') or '').strip()):
				yield txt
		for item in clarifications or ():
			if not isinstance(item, Mapping) or int is not type(item.get('answer_step')) or 0 > item['answer_step']:
				continue
			ans = [str(a.get('text') or '').strip() for a in (item.get('answers') or ()) if isinstance(a, Mapping) and str(a.get('text') or '').strip()]
			if ans:
				yield from ans
			elif raw := str(item.get('raw_output') or '').strip():
				yield raw
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalReferenceAttachmentReader.load_for_turn()`
	@classmethod
	def __load_excerpt(cls, dirs: Sequence[tuple[Path, Path]], step: int, section_path: str) -> str:
		path = cls.__resolve_entry_file(dirs, step)
		r = ''
		if None is not path:
			try:
				if cls.MAX_READ_BYTES >= path.stat().st_size:
					raw = path.read_bytes()
					body = HeaderRenderer.strip_leading(raw.decode('utf-8', errors='replace').lstrip('\ufeff')).strip()
					text = cls.__extract_section(body, section_path) if section_path else body
					# 2026-12-27
					# "Preserve document tail in whole-document journal reference excerpts":
					# https://github.com/dmitry-ai/harness/issues/1122
					r = cls.__trim_excerpt(text, keep_tail=not section_path)
			except OSError:
				r = ''
		return r
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalReferenceAttachmentReader.load_for_turn()`
	@staticmethod
	def __norm_dir(raw: Path | str | None, base: Path | None=None) -> Path | None:
		r: Path | None = None
		if raw:
			cand = Path(raw)
			if None is not base and (not cand.is_absolute()):
				cand = base / cand
			if not HookWorkspaceLocator.is_link(cand):
				try:
					res = cand.resolve()
					if res.is_dir():
						r = res
				except OSError:
					r = None
		return r
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalReferenceAttachmentReader.__read_turn_scope()`
	@staticmethod
	def __read_json_dict(path: Path) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if path.is_file() and (not HookWorkspaceLocator.is_link(path)):
			try:
				parsed = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(parsed, dict):
					r = parsed
			except (OSError, ValueError):
				r = {}
		return r
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalReferenceAttachmentReader.resolve_project_root()`
	# @used-by :meth:`JournalReferenceAttachmentReader.resolve_referenced_specs()`
	@classmethod
	def __read_turn_scope(cls, turns_dir: Path, turn_key: str) -> tuple[Path | None, Path | None]:
		parsed = cls.__read_json_dict(turns_dir / f'{turn_key}.json') if turn_key else {}
		raw_r = str(parsed.get('project_root') or '').strip()
		raw_j = str(parsed.get('journal') or '').strip()
		root = Path(raw_r) if raw_r else cls.__fallback_root(turns_dir)
		return (root, Path(raw_j) if raw_j else None)
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalReferenceAttachmentReader.__load_excerpt()`
	@classmethod
	def __resolve_entry_file(cls, dirs: Sequence[tuple[Path, Path]], step: int) -> Path | None:
		bucket = cls.__bucket_name(step)
		r: Path | None = None
		for boundary, base in dirs:
			for cand in (base / bucket / f'{step}.md', base / f'{step}.md'):
				if cls.__is_confined_regular_file(boundary, cand):
					r = cand
					break
			if None is not r:
				break
		return r
	# 2026-12-27
	# "Preserve document tail in whole-document journal reference excerpts":
	# https://github.com/dmitry-ai/harness/issues/1122
	# @used-by :meth:`JournalReferenceAttachmentReader.__load_excerpt()`
	@classmethod
	def __trim_excerpt(cls, text: str, *, keep_tail: bool) -> str:
		lim = cls.MAX_EXCERPT_CHARS
		if (not keep_tail) or lim >= len(text):
			r = text[:lim].strip()
		else:
			sep = '\n...\n'
			head_len = (lim - len(sep)) // 3
			tail_len = lim - len(sep) - head_len
			r = (text[:head_len].rstrip() + sep + text[-tail_len:].lstrip()).strip()
		return r
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalReferenceAttachmentReader.load_for_turn()`
	@staticmethod
	def hash_attachments(attachments: Sequence[Mapping[str, Any]]) -> str:
		norm = [{'kind': str(a.get('kind') or 'attachment').strip(), 'label': str(a.get('label') or '').strip(), 'text': str(a.get('text') or '').strip()} for a in (attachments or ()) if isinstance(a, Mapping) and str(a.get('text') or '').strip()]
		return hashlib.sha256(json.dumps(norm, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest() if norm else ''
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalReferenceAttachmentReader.resolve_referenced_specs()`
	# @used-by tests/141–160/152.py::T152::t6
	# @used-by tests/41–60/42.py::T42::t11
	# @used-by tests/41–60/42.py::T42::t14
	@classmethod
	def load_for_turn(cls, project_root: Path | str | None, requests: Sequence[Mapping[str, Any]], clarifications: Sequence[Mapping[str, Any]]=(), journal_dir: Path | str | None=None) -> tuple[list[dict[str, str]], str]:
		atts: list[dict[str, str]] = []
		root_res = cls.__norm_dir(project_root)
		j_res = cls.__norm_dir(journal_dir, root_res)
		if None is not root_res or None is not j_res:
			for is_meta, step, sec, label in cls.__collect_refs(requests, clarifications):
				excerpt = cls.__load_excerpt(cls.__cand_dirs(root_res, j_res, is_meta), step, sec)
				if excerpt:
					atts.append({'kind': cls.KIND, 'label': label, 'text': excerpt})
		return (atts, cls.hash_attachments(atts))
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__merged_registry()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__default_registry_for_turn()`
	@classmethod
	def resolve_project_root(cls, turns_dir: Path, turn_key: str) -> Path | None:
		return cls.__read_turn_scope(turns_dir, turn_key)[0]
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__has_refresh_signal()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_turn_policy()`
	@classmethod
	def resolve_referenced_specs(cls, turns_dir: Path, turn_key: str, inputs: Mapping[str, Any], scope: Mapping[str, Any] | None=None) -> tuple[list[dict[str, str]], str]:
		saved_root, saved_journal = cls.__read_turn_scope(turns_dir, turn_key)
		eff_scope = scope or {}
		eff_root = eff_scope.get('project_root') or saved_root
		eff_journal = eff_scope.get('journal_dir') or saved_journal
		return cls.load_for_turn(eff_root, inputs.get('requests') or (), inputs.get('clarifications') or (), journal_dir=eff_journal)
# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
# 2026-12-30
# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
# https://github.com/dmitry-ai/harness/issues/1412
from Df.Harness.Journal.JournalCoordinate import JournalCoordinate
from Df.Harness.Journal.JournalCoordinateResolver import JournalCoordinateResolver
import hashlib
import json
# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
class JournalReferenceAttachmentReader:
	KIND = 'referenced_journal_spec'
	MAX_EXCERPT_CHARS = 4000
	MAX_READ_BYTES = 2097152
	MAX_REFS = 4
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalReferenceAttachmentReader.load_for_turn()`
	@classmethod
	def __collect_refs(cls, requests: Sequence[Mapping[str, Any]], clarifications: Sequence[Mapping[str, Any]]) -> list[JournalCoordinate]:
		refs: list[JournalCoordinate] = []
		seen: set[tuple[bool, str, int, str]] = set()
		# 2026-12-30
		# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
		# https://github.com/dmitry-ai/harness/issues/1412
		for text in cls.__iter_texts(requests, clarifications):
			for coord in JournalCoordinate.extract_from_text(text, require_step=True, max_items=cls.MAX_REFS, local_only=True):
				if None is coord.step or cls.MAX_REFS <= len(refs):
					continue
				key = (coord.is_manual, coord.side, coord.step, coord.section)
				if key not in seen:
					seen.add(key)
					refs.append(coord)
		return refs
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
	def __load_excerpt(cls, project_root: Path | str | None, journal_dir: Path | str | None, coord: JournalCoordinate) -> str:
		# 2026-12-30
		# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
		# https://github.com/dmitry-ai/harness/issues/1412
		res = JournalCoordinateResolver.read_entry(coord, project_root, options={'journal_dir': journal_dir, 'max_bytes': cls.MAX_READ_BYTES})
		text = str(res.get('text') or '') if res.get('ok') else ''
		# 2026-12-27
		# "Preserve document tail in whole-document journal reference excerpts":
		# https://github.com/dmitry-ai/harness/issues/1122
		return cls.__trim_excerpt(text, keep_tail=not coord.section) if text else ''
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
	# @used-by tests/181–200/184.py::T184::t4
	# @used-by tests/181–200/184.py::T184::t6
	# @used-by tests/41–60/42.py::T42::t11
	# @used-by tests/41–60/42.py::T42::t14
	@classmethod
	def load_for_turn(cls, project_root: Path | str | None, requests: Sequence[Mapping[str, Any]], clarifications: Sequence[Mapping[str, Any]] = (), journal_dir: Path | str | None = None) -> tuple[list[dict[str, str]], str]:
		atts: list[dict[str, str]] = []
		if project_root or journal_dir:
			# 2026-12-30
			# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
			# https://github.com/dmitry-ai/harness/issues/1412
			for coord in cls.__collect_refs(requests, clarifications):
				excerpt = cls.__load_excerpt(project_root, journal_dir, coord)
				if excerpt:
					atts.append({'kind': cls.KIND, 'label': coord.raw or coord.canonical_label, 'text': excerpt})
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
	def resolve_referenced_specs(cls, turns_dir: Path, turn_key: str, inputs: Mapping[str, Any], scope: Mapping[str, Any] | None = None) -> tuple[list[dict[str, str]], str]:
		saved_root, saved_journal = cls.__read_turn_scope(turns_dir, turn_key)
		eff_scope = scope or {}
		eff_root = eff_scope.get('project_root') or saved_root
		eff_journal = eff_scope.get('journal_dir') or saved_journal
		return cls.load_for_turn(eff_root, inputs.get('requests') or (), inputs.get('clarifications') or (), journal_dir=eff_journal)
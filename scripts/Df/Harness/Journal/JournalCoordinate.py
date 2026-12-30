# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterator
from dataclasses import dataclass
import re
# 2026-12-30
# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
# https://github.com/dmitry-ai/harness/issues/1412
@dataclass(frozen=True)
class JournalCoordinate:
	is_manual: bool = False
	project: str | None = None
	raw: str = ''
	section: str = ''
	side: str = '≺'
	step: int | None = None
	__CORE_PAT = r'(?:(?P<proj>[A-Za-z0-9_]+(?:[.-][A-Za-z0-9_]+)*)\.)?ꙮ(?P<manual>M)?(?:\.(?P<side>≻|≺|req|res))?(?:\.(?P<step>\d+)(?:\.(?P<sec>\d+(?:\.\d+)*))?)?'
	__FULL_RE = re.compile(r'^' + __CORE_PAT + r'$')
	__PREFIX_BRACE_RE = re.compile(r'^(?P<pfx>[A-Za-z0-9_]+(?:[.-][A-Za-z0-9_]+)*)\.\{(?P<body>.+)\}$')
	__SPAN_RE = re.compile(r'[^\s()\[\]<>"\'`«»;,!?\u2014{}]*\{+[^{}]*\}+[^\s()\[\]<>"\'`«»;,!?\u2014{}]*|[^\s()\[\]<>"\'`«»;,!?\u2014{}]+')
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops._format_resolved_journals_part()`
	# @used-by :meth:`Df.Harness.Journal.JournalCoordinateResolver.JournalCoordinateResolver.__resolve_root_summary()`
	# @used-by :meth:`Df.Harness.Journal.JournalCoordinateResolver.JournalCoordinateResolver.__resolve_target_root()`
	# @used-by :meth:`Df.Harness.Journal.JournalCoordinateResolver.JournalCoordinateResolver.resolve()`
	# @used-by :meth:`Df.Harness.Policy.JournalReferenceAttachmentReader.JournalReferenceAttachmentReader.load_for_turn()`
	# @used-by tests/181–200/184.py::T184::t2
	@property
	def canonical_label(self) -> str:
		pfx = f'{self.project}.' if self.project else ''
		kind = 'ꙮM' if self.is_manual else 'ꙮ'
		side_s = f'.{self.side}' if '≻' == self.side else ''
		step_s = f'.{self.step}' if None is not self.step else ''
		sec_s = f'.{self.section}' if self.section else ''
		return f'{pfx}{kind}{side_s}{step_s}{sec_s}'
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinate.parse_one()`
	@classmethod
	def __build(cls, m: re.Match[str], raw_override: str = '') -> JournalCoordinate:
		step_raw = m.group('step')
		step = int(step_raw) if None is not step_raw else None
		sec = str(m.group('sec') or '')
		if None is not step and 1 > step:
			raise ValueError(f'Journal step must be >= 1: {m.group(0)!r}')
		return cls(is_manual='M' == m.group('manual'), project=m.group('proj') or None, raw=raw_override or m.group(0), section=sec, side=cls.__norm_side(m.group('side')), step=step)
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinate.parse_spec()`
	@classmethod
	def __expand_braces(cls, spec: str) -> tuple[str, ...]:
		text = str(spec or '').strip()
		if not text:
			raise ValueError('Empty journal coordinate specification')
		pfx = ''
		m_pb = cls.__PREFIX_BRACE_RE.match(text)
		if None is not m_pb:
			pfx, text = (f"{m_pb.group('pfx')}.", m_pb.group('body').strip())
		while text.startswith('{') and text.endswith('}'):
			text = text[1:-1].strip()
		if '{' in text or '}' in text:
			raise ValueError(f'Unbalanced braces in journal coordinate spec: {spec!r}')
		items = tuple((f'{pfx}{part.strip()}' for part in text.split(',') if part.strip()))
		if not items:
			raise ValueError(f'No journal coordinates found in spec: {spec!r}')
		return items
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinate.extract_from_text()`
	@classmethod
	def __iter_text_coords(cls, text: str) -> Iterator[JournalCoordinate]:
		for m in cls.__SPAN_RE.finditer(str(text or '')):
			raw = m.group(0)
			if 'ꙮ' not in raw:
				continue
			if raw.endswith(('.', ':')) and (not raw.endswith('..')):
				raw = raw[:-1]
			try:
				yield from cls.parse_spec(raw)
			except ValueError:
				continue
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinate.extract_from_text()`
	@staticmethod
	def __matches_filter(coord: JournalCoordinate, require_step: bool, local_only: bool) -> bool:
		ok_proj = (not local_only) or None is coord.project
		ok_step = (not require_step) or None is not coord.step
		return ok_proj and ok_step
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinate.__build()`
	@staticmethod
	def __norm_side(raw: str | None) -> str:
		val = str(raw or '').strip().lower()
		return '≻' if val in ('req', '≻') else '≺'
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops._format_resolved_journals_part()`
	# @used-by :meth:`Df.Harness.Policy.JournalReferenceAttachmentReader.JournalReferenceAttachmentReader.__collect_refs()`
	# @used-by tests/181–200/184.py::T184::t2
	# @used-by tests/181–200/184.py::T184::t6
	@classmethod
	def extract_from_text(cls, text: str, *, require_step: bool = True, max_items: int = 8, local_only: bool = False) -> tuple[JournalCoordinate, ...]:
		out: list[JournalCoordinate] = []
		seen: set[tuple[str | None, bool, str, int | None, str]] = set()
		for coord in cls.__iter_text_coords(text):
			if max_items <= len(out):
				break
			key = (coord.project, coord.is_manual, coord.side, coord.step, coord.section)
			if cls.__matches_filter(coord, require_step, local_only) and key not in seen:
				seen.add(key)
				out.append(coord)
		return tuple(out)
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`JournalCoordinate.parse_spec()`
	# @used-by tests/181–200/184.py::T184::t1
	# @used-by tests/181–200/184.py::T184::t2
	# @used-by tests/181–200/184.py::T184::t3
	# @used-by tests/181–200/184.py::T184::t4
	# @used-by tests/181–200/184.py::T184::t6
	@classmethod
	def parse_one(cls, raw: str) -> JournalCoordinate:
		cleaned = str(raw or '').strip()
		m = cls.__FULL_RE.fullmatch(cleaned)
		if None is m:
			raise ValueError(f'Invalid journal coordinate: {raw!r}')
		return cls.__build(m, raw_override=cleaned)
	# 2026-12-30
	# "Implement JournalCoordinate value object, JournalCoordinateResolver, and manual journal provenance":
	# https://github.com/dmitry-ai/harness/issues/1412
	# @used-by :meth:`Df.Harness.Journal.JournalCli.JournalCli.__eval_spec()`
	# @used-by :meth:`JournalCoordinate.__iter_text_coords()`
	# @used-by tests/181–200/184.py::T184::t2
	@classmethod
	def parse_spec(cls, spec: str) -> tuple[JournalCoordinate, ...]:
		return tuple((cls.parse_one(item) for item in cls.__expand_braces(spec)))
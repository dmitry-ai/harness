# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Idea.IdeaModels import IdeaModels
from Df.Harness.Idea.PropertiesResolver import PropertiesResolver
import json
import xml.etree.ElementTree as ET
# 2026-12-29
# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
# https://github.com/dmitry-ai/harness/issues/1269
class IdeaInspectionReportParser:
	SEVERITY_RANK = {'ERROR': 5, 'INFO': 2, 'INFORMATION': 1, 'TYPO': 1, 'WARNING': 4, 'WEAK WARNING': 3}
	__DESC_NAMES = frozenset({'.descriptions.json', '.descriptions.xml'})
	# 2026-12-31
	# "Filter canonical mage2pro false positives in IdeaInspectionReportParser":
	# https://github.com/dmitry-ai/harness/issues/1473
	__FP_INSPECTIONS = frozenset({'PhpUndefinedClassInspection', 'PhpUndefinedNamespaceInspection', 'PhpUnusedParameterInspection'})
	__PHP_EXTS = frozenset({'.php', '.phtml'})
	# 2026-12-29
	# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
	# https://github.com/dmitry-ai/harness/issues/1269
	# @used-by :meth:`IdeaInspectionReportParser.__record_problem()`
	@staticmethod
	def __expand_problem_file(raw_file: str, ctx: dict[str, Any]) -> Path | None:
		clean = str(raw_file or '').strip()
		if clean.startswith('file:///') and 10 <= len(clean) and ':' == clean[9]:
			clean = 'file://' + clean[8:]
		try:
			r: Path | None = PropertiesResolver.expand_url(clean, IdeaModels.MacroDirs(base_dir=ctx['workspace_root'], project_dir=ctx['instance_dir'], props_dir=ctx['workspace_root'] / '.idea'), ctx['idea_macros']).resolve() if clean else None
		except (OSError, ValueError):
			r = None
		return r
	# 2026-12-31
	# "Filter canonical mage2pro false positives in IdeaInspectionReportParser":
	# https://github.com/dmitry-ai/harness/issues/1473
	# @used-by :meth:`IdeaInspectionReportParser.__record_problem()`
	@classmethod
	def __is_canonical_false_positive(cls, fpath: Path, line: int, inspection: str, desc: str) -> bool:
		r = False
		if 0 < line and inspection in cls.__FP_INSPECTIONS and fpath.is_file():
			try:
				lines = fpath.read_text(encoding='utf-8', errors='replace').splitlines()
			except OSError:
				lines = []
			src = lines[line - 1] if line <= len(lines) else ''
			if 'PhpUnusedParameterInspection' != inspection:
				s = src.lstrip()
				r = s.startswith('* @used-by ') or s.startswith('/** @used-by ')
			else:
				dl = desc.lower()
				r = '/plugin/' in fpath.as_posix().lower() and ("'sb'" in dl or '`sb`' in dl) and ('Sb $sb' in src or any((k in src for k in ('function before', 'function around', 'function after'))))
		return r
	# 2026-12-29
	# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
	# https://github.com/dmitry-ai/harness/issues/1269
	# @used-by :meth:`IdeaInspectionReportParser.__record_problem()`
	@classmethod
	def __is_in_scope(cls, fpath: Path, ctx: dict[str, Any]) -> bool:
		is_php = fpath.suffix.lower() in cls.__PHP_EXTS
		targets: tuple[Path, ...] = ctx['target_files']
		return any((fpath.as_posix().lower() == t.as_posix().lower() or (t.is_dir() and is_php and fpath.is_relative_to(t)) for t in targets)) if targets else (is_php and fpath.is_relative_to(ctx['scope_dir']))
	# 2026-12-29
	# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
	# https://github.com/dmitry-ai/harness/issues/1269
	# @used-by :meth:`IdeaInspectionReportParser.collect_outputs()`
	@classmethod
	def __parse_json_report(cls, path: Path, ctx: dict[str, Any], min_rank: int, acc: tuple[list[dict[str, Any]], list[str]]) -> None:
		try:
			data = json.loads(path.read_text(encoding='utf-8-sig'))
		except (OSError, ValueError) as exc:
			acc[1].append(f'Invalid JSON inspection report {path.name}: {exc}')
		else:
			for it in (data.get('problems') or () if isinstance(data, dict) else ()):
				if isinstance(it, dict):
					pc = it.get('problem_class') if isinstance(it.get('problem_class'), dict) else {}
					cls.__record_problem({'description': str(it.get('description') or ''), 'file': str(it.get('file') or ''), 'inspection': str(pc.get('id') or path.stem), 'line': it.get('line', 0), 'severity': str(pc.get('severity') or 'WARNING')}, ctx, min_rank, acc)
	# 2026-12-29
	# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
	# https://github.com/dmitry-ai/harness/issues/1269
	# @used-by :meth:`IdeaInspectionReportParser.collect_outputs()`
	@classmethod
	def __parse_xml_report(cls, path: Path, ctx: dict[str, Any], min_rank: int, acc: tuple[list[dict[str, Any]], list[str]]) -> None:
		try:
			root = ET.parse(path).getroot()
		except (ET.ParseError, OSError) as exc:
			acc[1].append(f'Invalid XML inspection report {path.name}: {exc}')
		else:
			for el in root.findall('.//problem'):
				pc = el.find('problem_class')
				cls.__record_problem({'description': str(el.findtext('description') or ''), 'file': str(el.findtext('file') or ''), 'inspection': str((pc.attrib.get('id') if None is not pc else None) or path.stem), 'line': el.findtext('line') or 0, 'severity': str((pc.attrib.get('severity') if None is not pc else None) or 'WARNING')}, ctx, min_rank, acc)
	# 2026-12-29
	# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
	# https://github.com/dmitry-ai/harness/issues/1269
	# @used-by :meth:`IdeaInspectionReportParser.__parse_json_report()`
	# @used-by :meth:`IdeaInspectionReportParser.__parse_xml_report()`
	@classmethod
	def __record_problem(cls, rec: dict[str, Any], ctx: dict[str, Any], min_rank: int, acc: tuple[list[dict[str, Any]], list[str]]) -> None:
		sev = str(rec.get('severity') or 'WARNING').strip().upper().replace('_', ' ')
		if min_rank <= cls.SEVERITY_RANK.get(sev, 4):
			raw_f = str(rec.get('file') or '').strip()
			fpath = cls.__expand_problem_file(raw_f, ctx)
			if None is fpath:
				acc[1].append(f'Unresolvable inspection problem file URI: {raw_f!r}')
			elif cls.__is_in_scope(fpath, ctx):
				# 2026-12-31
				# "Filter canonical mage2pro false positives in IdeaInspectionReportParser":
				# https://github.com/dmitry-ai/harness/issues/1473
				desc = str(rec.get('description') or '').strip()
				insp = str(rec.get('inspection') or '').strip()
				line = int(ln) if (ln := str(rec.get('line') or '0').strip()).isdigit() else 0
				if not cls.__is_canonical_false_positive(fpath, line, insp, desc):
					acc[0].append({'description': desc, 'file': fpath.as_posix(), 'inspection': insp, 'line': line, 'severity': sev})
	# 2026-12-29
	# "Serialize headless IdeaPhpInspectionRunner via WorkerSemaphore.full_suite_slot":
	# https://github.com/dmitry-ai/harness/issues/1269
	# @used-by :meth:`Df.Apps.Magento.Verify.IdeaPhpInspectionRunner.IdeaPhpInspectionRunner.__merge_proc_result()`
	# @used-by tests/181–200/200.py::T200::t5
	# @used-by tests/181–200/200.py::T200::t7
	# @used-by tests/81–100/94.py::T94::t13
	@classmethod
	def collect_outputs(cls, out_dir: Path, ctx: dict[str, Any], min_rank: int) -> tuple[list[dict[str, Any]], list[str], bool]:
		problems, errors, has_desc = ([], [], False)
		for entry in sorted(out_dir.iterdir(), key=lambda p: p.name.lower()) if out_dir.is_dir() else ():
			if entry.is_file() and entry.name.lower() in cls.__DESC_NAMES:
				has_desc = True
			elif entry.is_file() and (not entry.name.startswith('.')):
				if '.xml' == entry.suffix.lower():
					cls.__parse_xml_report(entry, ctx, min_rank, (problems, errors))
				elif '.json' == entry.suffix.lower():
					cls.__parse_json_report(entry, ctx, min_rank, (problems, errors))
		problems.sort(key=lambda p: (p['file'].lower(), int(p['line']), p['inspection']))
		return (problems, errors, has_desc)
# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
import re
# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
class GitignoreHygieneSpecification:
	EXTRA_CORE_FILES = frozenset({'app/autoload.php', 'app/bootstrap.php', 'app/etc/di.xml', 'app/functions.php'})
	EXTRA_CORE_PREFIXES = ('pub/errors/',)
	REMOVAL_VER_RE = re.compile(r'(?:>=|\u2265)\s*2\.\d+(?:\.\d+)?(?:-[A-Za-z0-9.]+)?')
	SEC_TAG_RE = re.compile(r'(?i)\b(?:apsb\w*|vuln-\w*|cve-\d{4}-\d+|acsd-\w*|mdva-\w*|prodsecbug-\w*|hotfix|security[\s_-]+patch)\b')
	URL_RE = re.compile(r'https://[^\s<>"\')`]+')
	__ARCHIVE_EXTS = frozenset({'.7z', '.bz2', '.diff', '.gz', '.patch', '.rar', '.tar', '.tgz', '.xz', '.zip'})
	__BACKTICK_RE = re.compile(r'`([^`\r\n]+)`')
	__DOTFILES = frozenset({'.editorconfig', '.env', '.gitignore', '.htaccess', '.user.ini'})
	__FILE_EXTS = frozenset({'.cjs', '.conf', '.css', '.csv', '.htm', '.html', '.ini', '.js', '.json', '.less', '.mjs', '.php', '.phtml', '.scss', '.sh', '.svg', '.ts', '.txt', '.xml', '.yaml', '.yml'})
	__HEADER_RE = re.compile(r'^#\s*20\d{2}-\d{2}-\d{2}(?:,\s*20\d{2}-\d{2}-\d{2})*\s+(?!https?://)[^\W\d_]')
	__LEAD_DOT_SLASH_RE = re.compile(r'^(?:\./)+')
	__ROOT_PREFIXES = ('app/', 'bin/', 'lib/', 'phpserver/', 'pub/', 'setup/', 'vendor/')
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`GitignoreHygieneSpecification.__validate_block()`
	@classmethod
	def __backtick_paths(cls, comments: tuple[str, ...]) -> tuple[str, ...]:
		out: list[str] = []
		for m in cls.__BACKTICK_RE.finditer('\n'.join(comments)):
			tok = cls.__LEAD_DOT_SLASH_RE.sub('', m.group(1).strip().replace('\\', '/')).lstrip('/')
			if not tok or any((ch in tok for ch in ' \t*?|\'"')) or '://' in tok:
				continue
			low = tok.lower()
			suf, base = (Path(low).suffix, Path(low).name)
			if suf in cls.__ARCHIVE_EXTS:
				continue
			if low in cls.__DOTFILES or base in cls.__DOTFILES or suf in cls.__FILE_EXTS or ('/' in low and low.startswith(cls.__ROOT_PREFIXES)):
				out.append(tok)
		return tuple(out)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`GitignoreHygieneSpecification.__validate_block()`
	@staticmethod
	def __block_mismatch(bt_paths: tuple[str, ...], rels: tuple[str, ...]) -> str | None:
		r: str | None = None
		if bt_paths:
			lows = tuple((p.lower() for p in rels))
			matches = lambda bt, rl: bt == rl or ('/' not in bt and rl.endswith(f'/{bt}'))
			bad_bt = next((bt for bt in bt_paths if not any((matches(bt.lower(), rl) for rl in lows))), None)
			if None is not bad_bt:
				r = f"MAGENTO-2: Root .gitignore comment mentions '`{bad_bt}`' which does not match entry '{rels[0]}'"
			elif 1 < len(rels):
				orphan = next((rel for rel in rels if not any((matches(bt.lower(), rel.lower()) for bt in bt_paths))), None)
				if None is not orphan:
					r = f"MAGENTO-2: Root .gitignore entry '!/{orphan}' is appended under a comment referencing another path"
		return r
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`GitignoreHygieneSpecification.sort_text()`
	@classmethod
	def __flush_sorted_blocks(cls, pending: list[dict[str, Any]], out: list[str]) -> None:
		keyed = sorted(((cls.__path_sort_key(ents[0][1]), [*blk['comments'], *(e[0] for e in ents)]) for blk in pending for ents in (sorted(blk['entries'], key=lambda e: cls.__path_sort_key(e[1])),)), key=lambda item: item[0])
		out.extend((ln for _, lines in keyed for ln in lines))
		pending.clear()
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`GitignoreHygieneSpecification.parse_segments()`
	# @used-by :meth:`GitignoreHygieneSpecification.whitelist_paths()`
	@staticmethod
	def __parse_inversion(line: str) -> str | None:
		s, r = (line.strip(), None)
		if s.startswith('!/') and (b := s[2:]) and (not b.endswith('/')) and (not b.startswith((' ', '\t', '/'))) and (not any((ch in b for ch in '*?['))):
			try:
				r = WinAdaptationCatalog.normalize_path(b)
			except ValueError:
				r = None
		return r
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`GitignoreHygieneSpecification.__flush_sorted_blocks()`
	@staticmethod
	def __path_sort_key(rel: str) -> tuple[tuple[int, str, str], ...]:
		parts = rel.split('/')
		return tuple(((1, p.lower(), p) for p in parts[:-1])) + ((0, parts[-1].lower(), parts[-1]),)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`GitignoreHygieneSpecification.validate()`
	@classmethod
	def __validate_block(cls, block: dict[str, Any], clf: VendorPathClassifier) -> list[str]:
		cmts, entries = (block['comments'], block['entries'])
		rels = tuple((e[1] for e in entries))
		errs: list[str] = []
		if None is not (mis := cls.__block_mismatch(cls.__backtick_paths(cmts), rels)):
			errs.append(mis)
		gov = [rel for rel in rels if cls.is_governed_path(rel, clf.classify(rel)['classification'])]
		if gov:
			joined = '\n'.join(cmts)
			if (not cmts) or (None is cls.__HEADER_RE.match(cmts[0].strip())):
				errs.append(f"MAGENTO-2: Root .gitignore entry '!/{gov[0]}' requires a comment header starting with '# YYYY-MM-DD <Author>'")
			elif None is cls.URL_RE.search(joined):
				errs.append(f"MAGENTO-2: Root .gitignore entry '!/{gov[0]}' comment block must include an 'https://' reference URL")
			elif cls.SEC_TAG_RE.search(cls.URL_RE.sub('', joined)) and (None is cls.REMOVAL_VER_RE.search(joined)):
				errs.append(f"MAGENTO-2: Root .gitignore security-patch entry '!/{gov[0]}' must state a Magento removal version (>= 2.x)")
		return errs
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.audit_repository()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__validate_code_file()`
	# @used-by :meth:`GitignoreHygieneSpecification.__validate_block()`
	@classmethod
	def is_governed_path(cls, rel_path: str, cls_name: str) -> bool:
		low = rel_path.lower()
		return cls_name in (VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION, VendorPathClassifier.WIN_ADAPTATION) or low in cls.EXTRA_CORE_FILES or low.startswith(cls.EXTRA_CORE_PREFIXES)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`GitignoreHygieneSpecification.sort_text()`
	# @used-by :meth:`GitignoreHygieneSpecification.validate()`
	@classmethod
	def parse_segments(cls, text: str) -> list[dict[str, Any]]:
		segs, pcmts = ([], [])
		for idx, line in enumerate(str(text or '').replace('\r\n', '\n').replace('\r', '\n').splitlines(), 1):
			s = line.strip()
			if s.startswith('#'):
				pcmts.append(line)
			elif None is not (rel := cls.__parse_inversion(line)):
				if (not pcmts) and segs and 'block' == segs[-1]['kind'] and segs[-1]['comments']:
					segs[-1]['entries'].append((line, rel, idx))
				else:
					segs.append({'comments': tuple(pcmts), 'entries': [(line, rel, idx)], 'kind': 'block'})
					pcmts.clear()
			else:
				if pcmts:
					segs.append({'kind': 'raw', 'lines': tuple(pcmts)})
					pcmts.clear()
				segs.append({'kind': 'raw', 'lines': (line,)})
		if pcmts:
			segs.append({'kind': 'raw', 'lines': tuple(pcmts)})
		return segs
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreBaselineStager.CoreBaselineStager.__prepare_gitignore()`
	# @used-by :meth:`GitignoreHygieneSpecification.validate()`
	# @used-by tests/81–100/100.py::T100::t2
	@classmethod
	def sort_text(cls, text: str) -> str:
		norm = str(text or '').replace('\r\n', '\n').replace('\r', '\n')
		out, pending = ([], [])
		for seg in cls.parse_segments(norm):
			if 'block' == seg['kind']:
				pending.append(seg)
			else:
				if pending:
					cls.__flush_sorted_blocks(pending, out)
				out.extend(seg['lines'])
		if pending:
			cls.__flush_sorted_blocks(pending, out)
		return '\n'.join(out) + ('\n' if norm.endswith('\n') else '')
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.audit_repository()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__validate_file()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreBaselineStager.CoreBaselineStager.__prepare_gitignore()`
	# @used-by tests/81–100/100.py::T100::t1
	# @used-by tests/81–100/100.py::T100::t19
	# @used-by tests/81–100/100.py::T100::t2
	@classmethod
	def validate(cls, text: str, classifier: VendorPathClassifier) -> tuple[str, ...]:
		norm = str(text or '').replace('\r\n', '\n').replace('\r', '\n')
		errs = [e for seg in cls.parse_segments(norm) if 'block' == seg['kind'] for e in cls.__validate_block(seg, classifier)]
		return tuple((*errs, *(('MAGENTO-2: Root .gitignore inversion blocks are not canonically sorted',) if cls.sort_text(norm) != norm else ())))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.audit_repository()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__validate_code_file()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreBaselineStager.CoreBaselineStager.__prepare_gitignore()`
	@classmethod
	def whitelist_paths(cls, text: str) -> dict[str, str]:
		return {rel.lower(): rel for line in reversed(str(text or '').splitlines()) if None is not (rel := cls.__parse_inversion(line))}
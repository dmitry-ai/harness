# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Gate.PolyglotLiteralUnicodeAnalyzer import PolyglotLiteralUnicodeAnalyzer
from Df.Harness.Tdd.LiteralUnicodeRefactorSpecification import LiteralUnicodeRefactorSpecification
from Df.Harness.lib.storage import dfh_replace_bytes
import os
# 2026-12-31
# "Add unicode-literal-fix CLI via LiteralUnicodeFixer": https://github.com/dmitry-ai/harness/issues/1506
# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_tool_group()`
class LiteralUnicodeFixer:
	SKIP_PARTS = frozenset({'.agents', '.git', '.venv', '__pycache__', 'build', 'dist', 'node_modules', 'out', 'target', 'venv', 'ꘖ', 'ꙮ'})
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :meth:`LiteralUnicodeFixer.register_commands()`
	def register(self, register_fn: Callable) -> None:
		specs = (
			('target', {'nargs': '?', 'type': Path, 'default': Path('.'), 'help': 'Target file or repository root (default: .)'}),
			('--check', {'action': 'store_true', 'help': 'Audit code1.literal_unicode violations without mutating files (default)'}),
			('--apply', {'action': 'store_true', 'help': 'Deterministically decode printable Unicode escapes and self-verify AST/token equivalence'}),
			('--ext', {'action': 'append', 'default': [], 'help': 'Optional file extension filter such as .py or .js (repeatable)'}),
		)
		register_fn('unicode-literal-fix', 'Audit printable Unicode escapes and apply verified literal UTF-8 replacements across supported languages', specs, LiteralUnicodeFixer.exec_cli, exit_code_fn=lambda res: 0 if res.get('valid') else 2)
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :meth:`LiteralUnicodeFixer.apply_repo()`
	# @used-by :meth:`LiteralUnicodeFixer.audit_repo()`
	@classmethod
	def __discover_files(cls, target: Path, exts: frozenset[str]) -> list[tuple[Path, str]]:
		raw = Path(target)
		if raw.is_symlink():
			r: list[tuple[Path, str]] = []
		elif (root := raw.resolve()).is_file():
			r = [(root, root.name)] if df_path_suffix(root) in exts else []
		else:
			r = cls.__walk_dir(root, exts)
		return r
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :meth:`LiteralUnicodeFixer.apply_repo()`
	# @used-by :meth:`LiteralUnicodeFixer.audit_repo()`
	@staticmethod
	def __normalize_exts(exts: Sequence[str] | None, default: frozenset[str]) -> frozenset[str]:
		cleaned = {f".{str(e).strip().lstrip('.').lower()}" for e in (exts or ()) if str(e).strip()}
		return frozenset(cleaned & PolyglotLiteralUnicodeAnalyzer.ALL_EXTS) if cleaned else default
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :meth:`LiteralUnicodeFixer.apply_repo()`
	# @used-by :meth:`LiteralUnicodeFixer.audit_repo()`
	@staticmethod
	def __read_utf8(fp: Path) -> str | None:
		try:
			r: str | None = fp.read_bytes().decode('utf-8')
		except (OSError, UnicodeDecodeError):
			r = None
		return r
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :meth:`LiteralUnicodeFixer.__discover_files()`
	@classmethod
	def __walk_dir(cls, root: Path, exts: frozenset[str]) -> list[tuple[Path, str]]:
		out: list[tuple[Path, str]] = []
		for dirpath, dirnames, filenames in os.walk(root):
			base = Path(dirpath)
			dirnames[:] = sorted((d for d in dirnames if d not in cls.SKIP_PARTS and d.lower() not in cls.SKIP_PARTS and (not (base / d).is_symlink())))
			for fn in sorted(filenames):
				fp = base / fn
				rel = fp.relative_to(root).as_posix()
				if (not fp.is_symlink()) and df_path_suffix(fp) in exts and (not NonPyCodeStyleSpecification.is_upstream_magento_core_path(root, rel)):
					out.append((fp, rel))
		return sorted(out, key=lambda item: item[1])
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :meth:`LiteralUnicodeFixer.exec_cli()`
	# @used-by tests/201–220/215.py::T215::t4
	# @used-by tests/201–220/215.py::T215::t5
	@classmethod
	def apply_repo(cls, target: Path, *, exts: Sequence[str] | None=None) -> dict[str, Any]:
		eff_exts = cls.__normalize_exts(exts, PolyglotLiteralUnicodeAnalyzer.ALL_EXTS)
		fixed, skipped, scanned = ([], [], 0)
		for fp, rel in cls.__discover_files(target, eff_exts):
			scanned += 1
			raw = cls.__read_utf8(fp)
			if None is raw:
				continue
			new_src, changed, reason = cls.fix_source(rel, raw)
			if changed:
				dfh_replace_bytes(fp, new_src.encode('utf-8'))
				fixed.append(rel)
			elif None is not reason:
				skipped.append({'file': rel, 'reason': reason})
		return {'fixed_count': len(fixed), 'fixed_files': fixed, 'scanned_files': scanned, 'skipped_count': len(skipped), 'skipped_files': skipped, 'valid': 0 == len(skipped)}
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :meth:`LiteralUnicodeFixer.exec_cli()`
	# @used-by tests/201–220/215.py::T215::t3
	@classmethod
	def audit_repo(cls, target: Path, *, exts: Sequence[str] | None=None) -> dict[str, Any]:
		eff_exts = cls.__normalize_exts(exts, PolyglotLiteralUnicodeAnalyzer.ALL_EXTS)
		files: list[dict[str, Any]] = []
		scanned = 0
		for fp, rel in cls.__discover_files(target, eff_exts):
			scanned += 1
			raw = cls.__read_utf8(fp)
			if None is not raw:
				findings = PolyglotLiteralUnicodeAnalyzer.analyze_source(rel, raw)
				if findings:
					files.append({'count': len(findings), 'errors': [PolyglotLiteralUnicodeAnalyzer.format_message(rel, f) for f in findings], 'file': rel})
		return {'scanned_files': scanned, 'valid': 0 == len(files), 'violation_file_count': len(files), 'violations': files}
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :meth:`LiteralUnicodeFixer.register()`
	# @used-by tests/201–220/215.py::T215::t3
	# @used-by tests/201–220/215.py::T215::t6
	@classmethod
	def exec_cli(cls, args: Any) -> dict[str, Any]:
		target = Path(getattr(args, 'target', None) or '.')
		exts = list(getattr(args, 'ext', None) or ())
		return cls.apply_repo(target, exts=exts) if bool(getattr(args, 'apply', False)) else cls.audit_repo(target, exts=exts)
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :meth:`LiteralUnicodeFixer.apply_repo()`
	# @used-by tests/201–220/215.py::T215::t2
	@classmethod
	def fix_source(cls, rel_path: str, source: str) -> tuple[str, bool, str | None]:
		if not PolyglotLiteralUnicodeAnalyzer.analyze_source(rel_path, source):
			r: tuple[str, bool, str | None] = (source, False, None)
		else:
			new_src = PolyglotLiteralUnicodeAnalyzer.decode_literal_escapes(rel_path, source)
			if new_src != source and LiteralUnicodeRefactorSpecification.is_literal_unicode_only(rel_path, source, new_src) and (not PolyglotLiteralUnicodeAnalyzer.analyze_source(rel_path, new_src)):
				r = (new_src, True, None)
			else:
				r = (source, False, 'verification_failed')
		return r
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_tool_group()`
	@staticmethod
	def register_commands(register_fn: Callable) -> None:
		LiteralUnicodeFixer().register(register_fn)
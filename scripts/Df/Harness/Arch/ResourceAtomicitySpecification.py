# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Core.lib.fs import df_path_suffix
# 2026-12-31
# "Implement polyglot operational atomicity gate and AspectCatalog registration":
# https://github.com/dmitry-ai/harness/issues/1470
from Df.Harness.Arch.PolyglotAtomicitySpecification import PolyglotAtomicitySpecification
from Df.Harness.Arch.PythonAtomicitySpecification import PythonAtomicitySpecification
import ast
# 2026-12-29
# "Enforce operational atomicity and resource-leak rejection in Tier-0 preflight and arch-auditor":
# https://github.com/dmitry-ai/harness/issues/1232
# 2026-12-31
# "Implement polyglot operational atomicity gate and AspectCatalog registration":
# https://github.com/dmitry-ai/harness/issues/1470
class ResourceAtomicitySpecification:
	__TARGET_EXTS = frozenset({'.py'}) | PolyglotAtomicitySpecification.NON_PY_EXTS
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`Df.Harness.Cli.AtomicityAuditCli.AtomicityAuditCli.__audit_repo()`
	# @used-by tests/201–220/205.py::T205::t7
	@classmethod
	def audit_files(cls, repo: Path, target_rels: Sequence[str]) -> dict[str, Any]:
		viols = cls.check_files(repo, target_rels)
		return {'file_count': len(target_rels), 'repo': str(Path(repo).resolve()), 'valid': not viols, 'violations': viols}
	# 2026-12-29
	# "Enforce operational atomicity and resource-leak rejection in Tier-0 preflight and arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1232
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.check()`
	# @used-by :meth:`Df.Harness.Git.WorktreeAtomicityVerifier.WorktreeAtomicityVerifier.__eval_targets()`
	# @used-by :meth:`ResourceAtomicitySpecification.audit_files()`
	# @used-by tests/201–220/205.py::T205::t8
	@classmethod
	def check_files(cls, repo: Path | None, target_rels: Sequence[str], *, base_texts: Mapping[str, str | None] | None=None) -> list[str]:
		errs: list[str] = []
		if None is not repo:
			root = Path(repo).resolve()
			for raw in target_rels:
				# 2026-12-31
				# "Implement polyglot operational atomicity gate and AspectCatalog registration":
				# https://github.com/dmitry-ai/harness/issues/1470
				rel = str(raw or '').strip().replace('\\', '/').lstrip('./')
				errs.extend(cls.check_tracked_path(rel))
				if cls.is_target_rel(rel) and (fp := root / rel).is_file():
					raw_bytes = fp.read_bytes()
					if (nul_errs := cls.check_raw_bytes(rel, raw_bytes)):
						errs.extend(nul_errs)
					else:
						cur = cls.check_source(rel, raw_bytes.decode('utf-8', errors='replace'))
						base = base_texts.get(rel) if None is not base_texts else None
						errs.extend(cls.filter_new(cur, cls.check_source(rel, base)) if None is not base else cur)
		return errs
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`Df.Harness.Arch.MicroBugfixTier0Specification.MicroBugfixTier0Specification.__entry_atomicity_clean()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck.CodeOperationalAtomicityCheck.__eval_bytes()`
	# @used-by :meth:`Df.Harness.Git.WorktreeAtomicityVerifier.WorktreeAtomicityVerifier.__eval_targets()`
	# @used-by :meth:`ResourceAtomicitySpecification.check_files()`
	@staticmethod
	def check_raw_bytes(rel: str, data: bytes) -> list[str]:
		return PolyglotAtomicitySpecification.check_raw_bytes(rel, data)
	# 2026-12-29
	# "Enforce operational atomicity and resource-leak rejection in Tier-0 preflight and arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1232
	# @used-by :meth:`Df.Harness.Arch.MicroBugfixTier0Specification.MicroBugfixTier0Specification.__entry_atomicity_clean()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck.CodeOperationalAtomicityCheck.__eval_source()`
	# @used-by :meth:`ResourceAtomicitySpecification.check_files()`
	# @used-by tests/121–140/129.py::T129::t5
	@classmethod
	def check_source(cls, rel: str, text: str, *, tree: ast.AST | None=None) -> list[str]:
		# 2026-12-31
		# "Implement polyglot operational atomicity gate and AspectCatalog registration":
		# https://github.com/dmitry-ai/harness/issues/1470
		suf = df_path_suffix(rel)
		if '.py' == suf:
			r = PythonAtomicitySpecification.check_source(rel, text, tree=tree)
		elif suf in PolyglotAtomicitySpecification.NON_PY_EXTS:
			r = PolyglotAtomicitySpecification.check_source(rel, text)
		else:
			r = []
		return r
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`Df.Harness.Arch.MicroBugfixTier0Specification.MicroBugfixTier0Specification.__entry_atomicity_clean()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck.CodeOperationalAtomicityCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck.CodeOperationalAtomicityCheck.is_target_rel()`
	# @used-by :meth:`Df.Harness.Git.WorktreeAtomicityVerifier.WorktreeAtomicityVerifier.__eval_rels()`
	# @used-by :meth:`Df.Harness.Git.WorktreeAtomicityVerifier.WorktreeAtomicityVerifier.__eval_targets()`
	# @used-by :meth:`ResourceAtomicitySpecification.check_files()`
	@staticmethod
	def check_tracked_path(rel: str) -> list[str]:
		return PolyglotAtomicitySpecification.check_tracked_path(rel)
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`Df.Harness.Arch.MutationSurfaceAuditor.MutationSurfaceAuditor.extract()`
	# @used-by tests/201–220/205.py::T205::t10
	# @used-by tests/201–220/205.py::T205::t7
	@classmethod
	def extract_mutation_surface(cls, repo: Path | None, target_rels: Sequence[str]) -> list[dict[str, Any]]:
		surface: list[dict[str, Any]] = []
		if None is not repo:
			root = Path(repo).resolve()
			for raw in target_rels:
				rel = str(raw or '').strip().replace('\\', '/').lstrip('./')
				if cls.is_target_rel(rel) and (fp := root / rel).is_file():
					text = fp.read_text(encoding='utf-8', errors='replace')
					suf = df_path_suffix(rel)
					surface.extend(PythonAtomicitySpecification.extract_surface(rel, text) if '.py' == suf else PolyglotAtomicitySpecification.extract_surface(rel, text))
		return surface
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`Df.Harness.Arch.MicroBugfixTier0Specification.MicroBugfixTier0Specification.__entry_atomicity_clean()`
	# @used-by :meth:`ResourceAtomicitySpecification.check_files()`
	@classmethod
	def filter_new(cls, cur: list[str], base: list[str]) -> list[str]:
		counts: dict[str, int] = {}
		for msg in base:
			key = cls.violation_key(msg)
			counts[key] = counts.get(key, 0) + 1
		out: list[str] = []
		for msg in cur:
			key = cls.violation_key(msg)
			if 0 < counts.get(key, 0):
				counts[key] -= 1
			else:
				out.append(msg)
		return out
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`Df.Harness.Arch.MicroBugfixTier0Specification.MicroBugfixTier0Specification.__entry_atomicity_clean()`
	# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.is_ratchet_target()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck.CodeOperationalAtomicityCheck.is_target_rel()`
	# @used-by :meth:`Df.Harness.Git.WorktreeAtomicityVerifier.WorktreeAtomicityVerifier.__eval_rels()`
	# @used-by :meth:`ResourceAtomicitySpecification.check_files()`
	# @used-by :meth:`ResourceAtomicitySpecification.extract_mutation_surface()`
	@classmethod
	def is_target_rel(cls, rel: str) -> bool:
		norm = str(rel or '').strip().replace('\\', '/').lstrip('./').lower()
		return (not norm.startswith('tests/')) and df_path_suffix(norm) in cls.__TARGET_EXTS
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck.CodeOperationalAtomicityCheck.__wrap()`
	# @used-by :meth:`ResourceAtomicitySpecification.filter_new()`
	@staticmethod
	def violation_key(msg: str) -> str:
		code = msg.split(':', 1)[0].strip()
		tail = msg.split(' ', 2)[2] if 2 <= msg.count(' ') else msg
		return f'{code}|{tail}'
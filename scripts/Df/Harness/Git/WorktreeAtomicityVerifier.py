# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Core.Git.SystemGitResolver import SystemGitResolver
from Df.Harness.Arch.ResourceAtomicitySpecification import ResourceAtomicitySpecification
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
import os
import subprocess
# 2026-12-31
# "Enforce WorktreeAtomicityVerifier in WorktreeRebaseVerifier":
# https://github.com/dmitry-ai/harness/issues/1481
class WorktreeAtomicityVerifier:
	__NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
	__WAIVE_ASPECTS = ('code.operational_atomicity', 'gate.arch_audit')
	__WAIVE_SURFACES = ('any', 'code_file')
	# 2026-12-31
	# "Enforce WorktreeAtomicityVerifier in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1481
	# @used-by :meth:`WorktreeAtomicityVerifier.verify()`
	@classmethod
	def __changed_files(cls, wt: Path, diff_base: str, git_exec_fn: Callable[..., Any] | None) -> list[str]:
		if not (wt / '.git').exists():
			r: list[str] = []
		else:
			args = ('diff', '--name-only', '-z', '--diff-filter=ACMR', f'{diff_base}..HEAD')
			cp = git_exec_fn(wt, *args) if None is not git_exec_fn else subprocess.run([SystemGitResolver.resolve() or 'git', '--no-optional-locks', '-C', str(wt), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}, check=False, timeout=30, creationflags=cls.__NO_WINDOW)
			raw_out = cp.stdout or ''
			items = raw_out.split('\x00') if '\x00' in raw_out else raw_out.splitlines()
			r = sorted({norm for ln in items if (norm := ln.strip().replace('\\', '/').lstrip('./')) and (wt / norm).is_file()}) if 0 == cp.returncode else []
		return r
	# 2026-12-31
	# "Enforce WorktreeAtomicityVerifier in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1481
	# @used-by :meth:`WorktreeAtomicityVerifier.verify()`
	@classmethod
	def __eval_rels(cls, wt: Path, diff_base: str, rels: list[str]) -> list[str]:
		errs: list[str] = []
		targets: list[str] = []
		for rel in rels:
			if ResourceAtomicitySpecification.is_target_rel(rel):
				targets.append(rel)
			else:
				errs.extend(ResourceAtomicitySpecification.check_tracked_path(rel))
		if targets:
			errs.extend(cls.__eval_targets(wt, diff_base, targets))
		return errs
	# 2026-12-31
	# "Enforce WorktreeAtomicityVerifier in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1481
	# @used-by :meth:`WorktreeAtomicityVerifier.__eval_rels()`
	@staticmethod
	def __eval_targets(wt: Path, diff_base: str, targets: list[str]) -> list[str]:
		blobs = GitBatchBlobReader.read_batch_bytes(wt, [f'{diff_base}:{rel}' for rel in targets])
		errs: list[str] = []
		source_rels: list[str] = []
		base_texts: dict[str, str | None] = {}
		for rel in targets:
			base_b = blobs.get(f'{diff_base}:{rel}')
			raw_b = (wt / rel).read_bytes()
			if b'\x00' in raw_b:
				errs.extend(ResourceAtomicitySpecification.check_tracked_path(rel))
				if None is base_b or b'\x00' not in base_b:
					errs.extend(ResourceAtomicitySpecification.check_raw_bytes(rel, raw_b))
			else:
				source_rels.append(rel)
				base_texts[rel] = None if None is base_b else base_b.decode('utf-8', errors='replace')
		if source_rels:
			errs.extend(ResourceAtomicitySpecification.check_files(wt, source_rels, base_texts=base_texts))
		return errs
	# 2026-12-31
	# "Enforce WorktreeAtomicityVerifier in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1481
	# @used-by :meth:`WorktreeAtomicityVerifier.is_waived()`
	@classmethod
	def __policy_grants(cls, pol: TurnAspectPolicy | None) -> bool:
		return None is not pol and (bool(pol.is_unrestricted()) or any((pol.grants_aspect(aid, surf) for aid in cls.__WAIVE_ASPECTS for surf in cls.__WAIVE_SURFACES)))
	# 2026-12-31
	# "Enforce WorktreeAtomicityVerifier in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1481
	# @used-by :meth:`WorktreeAtomicityVerifier.verify()`
	@classmethod
	def is_waived(cls, wt: Path, ctx: Mapping[str, Any] | None=None) -> bool:
		c = ctx if isinstance(ctx, Mapping) else {}
		if None is not c.get('policy'):
			r = cls.__policy_grants(c.get('policy'))
		else:
			bases = [Path(b) for b in (c.get('root'), c.get('project_root'), wt) if None is not b and str(b).strip()]
			r = any((cls.__policy_grants(StageAdapter.resolve_live_policy(b, conversation_id=c.get('conversation_id'))) for b in dict.fromkeys(bases)))
		return r
	# 2026-12-31
	# "Enforce WorktreeAtomicityVerifier in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1481
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__verify_rebased()`
	# @used-by tests/201–220/205.py::T205::t13
	@classmethod
	def verify(cls, wt_path: Path, diff_base: str, *, git_exec_fn: Callable[..., Any] | None=None, ctx: Mapping[str, Any] | None=None) -> list[str]:
		wt = Path(wt_path).resolve()
		if cls.is_waived(wt, ctx):
			r: list[str] = []
		else:
			rels = cls.__changed_files(wt, diff_base, git_exec_fn)
			r = cls.__eval_rels(wt, diff_base, rels) if rels else []
		return r
# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
from Df.Harness.Git.RepoGate import RepoGate
import os
import tempfile
# 2027-01-02
# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
# https://github.com/dmitry-ai/harness/issues/1682
class V3ContourStagedSpecification:
	__CODE_REPO_TAILS = (tuple((s.casefold() for s in ('Ⰿ', '≻', '♕', '⛯'))), tuple((s.casefold() for s in ('Artifacts', '≻', 'Deliverables', '⛯'))))
	__EVIDENCE_PREFIX = 'ꘖ/Ⰿ/♕/KB/Evidence/'.casefold()
	__NON_COMMITTED_PREFIXES = ('ꘖ/Ⰿ/♙'.casefold(), 'ꘖ/♺'.casefold())
	__TRACKED_PREFIX = 'ꘖ/Ⰿ/♕/'.casefold()
	# 2027-01-02
	# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1682
	# @used-by :meth:`V3ContourStagedSpecification.verify_staged()`
	@classmethod
	def __check_binary_tracked(cls, repo_root: Path, cands: list[str], *, use_index: bool) -> list[str]:
		out: list[str] = []
		if cands:
			blobs = cls.__read_blobs(repo_root, cands, use_index=use_index)
			for rel in cands:
				raw = blobs.get(rel)
				if None is not raw and b'\x00' in raw:
					out.append(f'V3-CONTOUR-GATE: Binary NUL (0x00) blob {rel} is prohibited inside ꘖ/Ⰿ/♕/ outside ꘖ/Ⰿ/♕/KB/Evidence/')
		return out
	# 2027-01-02
	# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1682
	# @used-by :meth:`V3ContourStagedSpecification.__matches_ancestor_code_repo()`
	@staticmethod
	def __declares_code_repo(anc: Path, target: Path) -> bool:
		from Df.Harness.lib.path_resolve import dfh_project_paths
		r = False
		try:
			pp = dfh_project_paths(anc, exact_root=True)
			t_key = target.resolve().as_posix().casefold()
			r = any((p.resolve().as_posix().casefold() == t_key for p in pp.code_repos))
		except (OSError, ValueError):
			r = False
		return r
	# 2027-01-02
	# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1682
	# @used-by :meth:`V3ContourStagedSpecification.verify_staged()`
	@classmethod
	def __filter_present_paths(cls, repo_root: Path, rels: list[str], *, use_index: bool) -> list[str]:
		if not rels:
			r: list[str] = []
		elif not use_index:
			r = [rel for rel in rels if os.path.lexists(repo_root / rel)]
		elif not (repo_root / '.git').exists():
			r = list(rels)
		else:
			proc = RepoGate(repo_root).run_read(['ls-files', '-z', '--', *rels], check=False)
			if 0 != proc.returncode:
				r = list(rels)
			else:
				indexed = {cls.__norm_rel(p).casefold() for p in proc.stdout.decode('utf-8', errors='replace').split('\x00') if p}
				r = [rel for rel in rels if rel.casefold() in indexed]
		return r
	# 2027-01-02
	# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1682
	# @used-by :meth:`V3ContourStagedSpecification.verify_staged()`
	@classmethod
	def __is_agent_rel(cls, cf: str) -> bool:
		eff = cls.__strip_dual_prefix(cf)
		return 'ꘖ' == eff or eff.startswith('ꘖ/')
	# 2027-01-02
	# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1682
	# @used-by :meth:`V3ContourStagedSpecification.verify_staged()`
	@classmethod
	def __is_nested_code_repo(cls, repo_root: Path) -> bool:
		main_repo = (RepoOwnerResolver.gitdir_main_repo(repo_root) or repo_root).resolve()
		if 4 <= len(main_repo.parts) and tuple((p.casefold() for p in main_repo.parts[-4:])) in cls.__CODE_REPO_TAILS:
			r = True
		elif 'code' == main_repo.name.casefold() and (main_repo.parent / '_/ꘖ').is_dir():
			r = True
		else:
			r = cls.__matches_ancestor_code_repo(main_repo)
		return r
	# 2027-01-02
	# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1682
	# @used-by :meth:`V3ContourStagedSpecification.verify_staged()`
	@classmethod
	def __is_non_committed(cls, eff_cf: str) -> bool:
		return any((eff_cf == pfx or eff_cf.startswith(f'{pfx}/') for pfx in cls.__NON_COMMITTED_PREFIXES))
	# 2027-01-02
	# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1682
	# @used-by :meth:`V3ContourStagedSpecification.__is_nested_code_repo()`
	@classmethod
	def __matches_ancestor_code_repo(cls, main_repo: Path) -> bool:
		tmp_root = Path(tempfile.gettempdir()).resolve() if RepoOwnerResolver.is_in_tempdir(main_repo) else None
		r = False
		for anc in main_repo.parents:
			if None is not tmp_root and (anc == tmp_root or (not anc.is_relative_to(tmp_root))):
				break
			has_proj = (anc / 'ꘖ').is_dir() or (anc / '_/ꘖ').is_dir() or (anc / '.agents/paths.json').is_file()
			if has_proj and cls.__declares_code_repo(anc, main_repo):
				r = True
				break
		return r
	# 2027-01-02
	# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1682
	# @used-by :meth:`V3ContourStagedSpecification.__filter_present_paths()`
	# @used-by :meth:`V3ContourStagedSpecification.verify_staged()`
	@staticmethod
	def __norm_rel(raw: str | None) -> str:
		rel = str(raw or '').strip().replace('\\', '/')
		while rel.startswith(('./', '/')):
			rel = rel[2:] if rel.startswith('./') else rel[1:]
		return rel
	# 2027-01-02
	# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1682
	# @used-by :meth:`V3ContourStagedSpecification.__check_binary_tracked()`
	@staticmethod
	def __read_blobs(repo_root: Path, cands: list[str], *, use_index: bool) -> dict[str, bytes | None]:
		if use_index:
			blobs = GitBatchBlobReader.read_batch_bytes(repo_root, [f':{rel}' for rel in cands])
			r: dict[str, bytes | None] = {rel: blobs.get(f':{rel}') for rel in cands}
		else:
			r = {}
			for rel in cands:
				fp = repo_root / rel
				try:
					r[rel] = fp.read_bytes() if fp.is_file() and (not fp.is_symlink()) else None
				except OSError:
					r[rel] = None
		return r
	# 2027-01-02
	# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1682
	# @used-by :meth:`V3ContourStagedSpecification.__is_agent_rel()`
	# @used-by :meth:`V3ContourStagedSpecification.verify_staged()`
	@staticmethod
	def __strip_dual_prefix(cf: str) -> str:
		return cf[2:] if '_/ꘖ' == cf or cf.startswith('_/ꘖ/') else cf
	# 2027-01-02
	# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1682
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.verify()`
	# @used-by tests/241–260/257.py::T257::t7
	# @used-by tests/241–260/257.py::T257::t8
	# @used-by tests/241–260/257.py::T257::t9
	@classmethod
	def verify_staged(cls, repo_root: Path, staged_paths: Sequence[str], *, use_index: bool=True) -> list[str]:
		res_root = Path(repo_root).resolve()
		agent_rels = list(dict.fromkeys((rel for raw in staged_paths if (rel := cls.__norm_rel(raw)) and cls.__is_agent_rel(rel.casefold()))))
		present = cls.__filter_present_paths(res_root, agent_rels, use_index=use_index)
		nested = cls.__is_nested_code_repo(res_root) if present else False
		bin_cands, out = ([], [])
		for rel in present:
			eff_cf = cls.__strip_dual_prefix(rel.casefold())
			if cls.__is_non_committed(eff_cf):
				out.append(f'V3-CONTOUR-GATE: Staging non-committed V3 path {rel} is prohibited')
			elif nested:
				out.append(f'V3-CONTOUR-GATE: Staging parasitic {rel} inside nested code_repo {res_root.as_posix()} is prohibited')
			elif eff_cf.startswith(cls.__TRACKED_PREFIX) and (not eff_cf.startswith(cls.__EVIDENCE_PREFIX)):
				bin_cands.append(rel)
		out.extend(cls.__check_binary_tracked(res_root, bin_cands, use_index=use_index))
		return out

# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.lib.ag_inputs import dfh_extract_resource_uri
from Df.Harness.lib.path_resolve import dfh_load_registry
from Df.Harness.lib.runtime_instances import dfh_platform_instances
from Df.Harness.lib.uri import dfh_local_uri_to_path
import glob
import json
# 2027-01-02
# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
# https://github.com/dmitry-ai/harness/issues/1691
class V3ProjectAuditor:
	LEGACY_DIRS = ('ꘖ/data', 'ꘖ/KB', 'ꘖ/.journal', '_/ꘖ')
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectAuditor.audit_all()`
	# @used-by :meth:`V3ProjectAuditor.exec_cli()`
	# @used-by tests/241–260/254.py::T254::t8
	# @used-by tests/241–260/260.py::T260::t2
	# @used-by tests/241–260/260.py::T260::t6
	def __init__(self, project_root: str | Path) -> None:
		self.__root = Path(project_root).resolve()
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectAuditor.audit()`
	def __check_git_contours(self) -> list[str]:
		issues: list[str] = []
		if self.__is_git_root():
			gate = RepoGate(self.__root)
			for rel in ('ꘖ/Ⰿ/♙', 'ꘖ/♺'):
				proc = gate.run_read(['ls-files', '--', rel], check=False)
				if 0 == proc.returncode and proc.stdout.strip():
					issues.append(f'TRACKED_IGNORED_CONTOUR:{rel}')
			leg = gate.run_read(['ls-files', '--', 'ꘖ/data'], check=False)
			if 0 == leg.returncode and leg.stdout.strip():
				issues.append('TRACKED_LEGACY_DATA:ꘖ/data')
		return issues
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectAuditor.audit()`
	def __check_sentinel(self) -> tuple[bool, list[str]]:
		sent = self.__root / 'ꘖ/Ⰿ/♕/.v3-layout.json'
		ok, issues = (False, [])
		if not sent.is_file():
			issues.append('MISSING_V3_SENTINEL:ꘖ/Ⰿ/♕/.v3-layout.json')
		else:
			try:
				doc = json.loads(sent.read_text(encoding='utf-8'))
				ok = isinstance(doc, dict) and 3 == doc.get('version')
			except (OSError, ValueError):
				ok = False
			if not ok:
				issues.append('INVALID_V3_SENTINEL:ꘖ/Ⰿ/♕/.v3-layout.json')
		return (ok, issues)
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectAuditor.__check_git_contours()`
	def __is_git_root(self) -> bool:
		r = False
		if (self.__root / '.git').exists():
			proc = RepoGate(self.__root).run_read(['rev-parse', '--show-toplevel'], check=False)
			raw = proc.stdout.decode('utf-8', errors='replace').strip() if 0 == proc.returncode else ''
			r = bool(raw) and Path(raw).resolve().as_posix().casefold() == self.__root.as_posix().casefold()
		return r
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectAuditor.audit_all()`
	# @used-by :meth:`V3ProjectAuditor.exec_cli()`
	# @used-by tests/241–260/254.py::T254::t8
	# @used-by tests/241–260/260.py::T260::t2
	# @used-by tests/241–260/260.py::T260::t6
	def audit(self) -> dict[str, Any]:
		if not V3ProjectAuditor.is_harness_dir(self.__root):
			r: dict[str, Any] = {'issues': ['NON_HARNESS_DIR'], 'project': self.__root.as_posix(), 'valid': False, 'version': 0}
		else:
			sent_ok, issues = self.__check_sentinel()
			for rel in ('ꘖ/Ⰿ/♙/.gitignore', 'ꘖ/♺/.gitignore'):
				gi = self.__root / rel
				if (not gi.is_file()) or b'*\n' != gi.read_bytes():
					issues.append(f'MISSING_CONTOUR_GITIGNORE:{rel}')
			legacy = [rel for rel in self.LEGACY_DIRS if (self.__root / rel).exists()]
			issues.extend((f'LEGACY_DIR_PRESENT:{rel}' for rel in legacy))
			issues.extend(self.__check_git_contours())
			ver = 3 if sent_ok and (not legacy) else (1 if (self.__root / '_/ꘖ').exists() else 2)
			r = {'issues': issues, 'project': self.__root.as_posix(), 'valid': not issues, 'version': ver}
		return r
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectAuditor.discover_projects()`
	@staticmethod
	def __collect_antigravity_roots() -> list[Path]:
		try:
			insts = dfh_platform_instances('antigravity', include_disabled=True)
		except (OSError, ValueError):
			insts = {}
		dirs = [d for inst in insts.values() if None is not (d := V3ProjectAuditor.__projects_dir_for_instance(inst)) and d.is_dir()]
		return [p for d in dirs for fp in sorted(d.glob('*.json')) for p in V3ProjectAuditor.__extract_project_file_paths(fp)]
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectAuditor.__collect_antigravity_roots()`
	@staticmethod
	def __extract_project_file_paths(fp: Path) -> list[Path]:
		doc = V3ProjectAuditor.__read_json_dict(fp)
		raw_res = (doc.get('projectResources') or {}).get('resources') if isinstance(doc.get('projectResources'), dict) else ()
		uris = [u for res in (raw_res or ()) if (u := dfh_extract_resource_uri(res))]
		if (not uris) and isinstance(doc.get('folderUri'), str) and doc['folderUri'].strip():
			uris.append(doc['folderUri'].strip())
		out: list[Path] = []
		for u in uris:
			try:
				out.append(dfh_local_uri_to_path(u))
			except ValueError:
				pass
		return out
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectAuditor.__collect_antigravity_roots()`
	@staticmethod
	def __projects_dir_for_instance(inst: Any) -> Path | None:
		r: Path | None = None
		if isinstance(inst, dict):
			sys_p = inst.get('system_paths') if isinstance(inst.get('system_paths'), dict) else {}
			raw_dir = str(sys_p.get('projects_dir') or '').strip()
			home = str(inst.get('home') or '').strip()
			r = Path(raw_dir) if raw_dir else (Path(home) / '.gemini/config/projects' if home else None)
		return r
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectAuditor.__extract_project_file_paths()`
	@staticmethod
	def __read_json_dict(path: Path) -> dict[str, Any]:
		try:
			raw = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
		except (OSError, ValueError):
			raw = {}
		return raw if isinstance(raw, dict) else {}
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectAuditor.exec_cli()`
	@classmethod
	def audit_all(cls, roots: list[Path] | None=None) -> dict[str, Any]:
		targets = list(roots) if None is not roots else cls.discover_projects()
		rows = [cls(p).audit() for p in targets]
		counts = {v: sum((1 for r in rows if v == r['version'])) for v in (1, 2, 3)}
		return {'projects': rows, 'total': len(rows), 'v1_count': counts[1], 'v2_count': counts[2], 'v3_count': counts[3], 'valid': all((r['valid'] for r in rows))}
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`V3ProjectAuditor.audit_all()`
	# @used-by tests/241–260/260.py::T260::t7
	@classmethod
	def discover_projects(cls) -> list[Path]:
		reg = dfh_load_registry()
		cands = [Path(raw) for raw in reg.resolved_variables.values() if raw and '${' not in raw]
		cands.extend((Path(r) for r in reg.overlay_discovery_roots if r))
		for pat in reg.overlay_discovery_globs:
			cands.extend((Path(m) for m in glob.glob(pat)))
		cands.extend(cls.__collect_antigravity_roots())
		seen, out = (set(), [])
		for p in cands:
			if p.is_dir() and cls.is_harness_dir(p):
				res = p.resolve()
				if (key := res.as_posix().casefold()) not in seen:
					seen.add(key)
					out.append(res)
		return sorted(out, key=lambda x: x.as_posix().casefold())
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`Df.Harness.Migrate.V3ProjectMigrator.V3ProjectMigrator.register_commands()`
	# @used-by tests/241–260/260.py::T260::t10
	@classmethod
	def exec_cli(cls, args: Any) -> dict[str, Any]:
		return cls.audit_all() if bool(getattr(args, 'all', False)) else cls(getattr(args, 'project', Path('.'))).audit()
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	# @used-by :meth:`Df.Harness.Migrate.V3ProjectMigrator.V3ProjectMigrator.run()`
	# @used-by :meth:`V3ProjectAuditor.audit()`
	# @used-by :meth:`V3ProjectAuditor.discover_projects()`
	@staticmethod
	def is_harness_dir(root: Path) -> bool:
		return any(((root / m).exists() for m in ('.agents', 'ꘖ', '_/ꘖ')))

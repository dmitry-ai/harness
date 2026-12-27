# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterable
from pathlib import Path
# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
from Df.Core.lib.fs import df_path_suffix
from Df.Core.lib.git import df_git_read_text, df_git_root
from Df.Harness.Xref.Engine import Engine
from Df.Harness.Xref.Java.Syncer import Syncer as JavaSyncer
from Df.Harness.Xref.Js.Syncer import Syncer as JsSyncer
# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
from Df.Harness.Xref.Php.Syncer import Syncer as PhpSyncer
from Df.Harness.Xref.Python.Syncer import Syncer as PythonSyncer
from agent_tools.shell_audit import normalize_host_path
import json
import os
import re
import subprocess
import sys
import tempfile
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class XrefChecker:
	DEF_HINT_RE = {
		'java': re.compile(r'\)\s*(?:throws\b[^{;]*)?\{'),
		'js': re.compile(r'\bfunction\b|=>|\)\s*\{'),
		# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
		'php': re.compile(r'\bfunction\s+[A-Za-z_]\w*\s*\(', re.I),
		'python': re.compile(r'^\s*(?:async\s+)?def\s+\w+', re.M),
	}
	EXT_TO_LANG = {
		'.cjs': 'js',
		'.java': 'java',
		'.js': 'js',
		'.jsx': 'js',
		'.mjs': 'js',
		# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
		'.php': 'php',
		'.phtml': 'php',
		'.py': 'python',
		'.ts': 'js',
		'.tsx': 'js',
	}
	LANG_EXTS = {
		'java': ('.java',),
		'js': ('.cjs', '.js', '.jsx', '.mjs', '.ts', '.tsx'),
		# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
		'php': ('.php', '.phtml'),
		'python': ('.py',),
	}
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	SKIP_PARTS = frozenset({'.git', '.venv', '__pycache__', 'build', 'dist', 'generated', 'node_modules', 'out', 'pub', 'target', 'var', 'vendor', 'venv', '\ua616', '\ua66e'})
	# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
	XREF_ENGINE_PREFIX = 'scripts/Df/Harness/Xref/'
	__SELF_HOST_CODE = 'import json, pathlib, sys\np = json.load(sys.stdin)\nroots = [s for s in (p["overlay_scripts"], p["repo_scripts"], p["host_scripts"]) if s]\nfor s in reversed(roots):\n\tif s in sys.path:\n\t\tsys.path.remove(s)\n\tsys.path.insert(0, s)\nimport Df\ndf_dirs = [str(pathlib.Path(s) / "Df") for s in roots if (pathlib.Path(s) / "Df").is_dir()]\nDf.__path__ = df_dirs\nif hasattr(Df, "DotPyFinder"):\n\tsys.meta_path[:] = [*(Df.DotPyFinder("Df", pathlib.Path(d)) for d in df_dirs), *(f for f in sys.meta_path if not isinstance(f, Df.DotPyFinder))]\nfrom Df.Harness.Xref.Engine import Engine\nsys.stdout.write(json.dumps(Engine(pathlib.Path(p["repo"])).check(lang=p["lang"], files=p["files"], overrides_map=p["overrides"])))\n'
	# @used-by :func:`agent_tools.xref_gate.check_file_xref_violations()`
	# @used-by :meth:`Df.Harness.Gate.XrefPreToolGate.XrefPreToolGate.check()`
	# @used-by :meth:`XrefChecker.verify_legacy_changed_files()`
	# @used-by tests/21–40/21.py::T21::t4
	# @used-by tests/81–100/85.py::T85::t2
	# @used-by tests/81–100/87.py::T87::t1
	# @used-by tests/81–100/87.py::T87::t2
	# @used-by tests/81–100/87.py::T87::t3
	def __init__(self, path: str | Path, source: str, *, baseline_source: str | None=None) -> None:
		self.__path = path
		self.__source = source or ''
		self.__baseline_source = baseline_source
	# @used-by :meth:`XrefChecker.is_governed_repo()`
	# @used-by :meth:`XrefChecker.is_pre_tool_governed()`
	# @used-by :meth:`XrefChecker.is_repo_lang_synced()`
	@staticmethod
	def __is_in_tempdir(path: Path) -> bool:
		try:
			r = Path(path).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
		except (OSError, ValueError):
			r = False
		return r
	# @used-by :meth:`XrefChecker.lang_for_rel()`
	# @used-by :meth:`XrefChecker.resolve_target()`
	@staticmethod
	def __is_skipped_rel(rel: str) -> bool:
		return any((p in XrefChecker.SKIP_PARTS or p.lower() in XrefChecker.SKIP_PARTS for p in Path(rel).parts))
	# @used-by :meth:`XrefChecker.is_governed_repo()`
	# @used-by :meth:`XrefChecker.is_repo_lang_synced()`
	@staticmethod
	def __iter_repo_source_files(repo: Path, exts: tuple[str, ...] | None=None) -> list[tuple[str, Path]]:
		valid = set(exts) if None is not exts else set(XrefChecker.EXT_TO_LANG)
		out: list[tuple[str, Path]] = []
		for dirpath, dirs, files in os.walk(repo):
			dirs[:] = [d for d in sorted(dirs) if d not in XrefChecker.SKIP_PARTS and d.lower() not in XrefChecker.SKIP_PARTS]
			base = Path(dirpath)
			for fname in sorted(files):
				fp = base / fname
				if df_path_suffix(fp) in valid:
					out.append((fp.relative_to(repo).as_posix(), fp))
		return out
	# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
	# @used-by :meth:`XrefChecker.run_repo_check()`
	@staticmethod
	def __run_self_hosted_subprocess(repo: Path, lang: str, files: list[str] | None, overrides_map: dict[str, str | None] | None, engine_overrides: dict[str, str] | None) -> dict:
		host_scripts = str(Path(__file__).resolve().parents[3])
		repo_scripts = str((repo / 'scripts').resolve())
		merged_ov = {**(overrides_map or {}), **(engine_overrides or {})}
		with tempfile.TemporaryDirectory() as td:
			ov_dir = XrefChecker.__stage_engine_overlay(td, merged_ov)
			payload = json.dumps({'files': files, 'host_scripts': host_scripts, 'lang': lang, 'overlay_scripts': ov_dir, 'overrides': overrides_map, 'repo': str(repo), 'repo_scripts': repo_scripts})
			cp = subprocess.run([sys.executable, '-c', XrefChecker.__SELF_HOST_CODE], input=payload, capture_output=True, text=True, encoding='utf-8', errors='replace', check=False, timeout=120, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
		if 0 == cp.returncode and cp.stdout.strip():
			r = json.loads(cp.stdout)
		else:
			lines = (cp.stderr or cp.stdout or '').strip().splitlines()
			detail = lines[-1] if lines else f'exit code {cp.returncode}'
			r = {'file_count': 0, 'issue_count': 1, 'issues': [f'XREF: self-hosted check failed (rc={cp.returncode}): {detail}'], 'lang': lang, 'repo': repo.as_posix(), 'valid': False}
		return r
	# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
	# @used-by :meth:`XrefChecker.__run_self_hosted_subprocess()`
	@staticmethod
	def __stage_engine_overlay(td: str, merged_ov: dict[str, str | None]) -> str:
		r = ''
		for rel, txt in merged_ov.items():
			if None is not txt and rel.startswith(XrefChecker.XREF_ENGINE_PREFIX):
				r = td
				dst = Path(td) / rel[len('scripts/'):]
				dst.parent.mkdir(parents=True, exist_ok=True)
				dst.write_text(txt, encoding='utf-8')
		return r
	# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
	# @used-by :meth:`Df.Harness.Gate.XrefStagedGate.XrefStagedGate.verify()`
	@staticmethod
	def extract_engine_overrides(overrides_map: dict[str, str | None] | None) -> dict[str, str]:
		return {k: v for k, v in (overrides_map or {}).items() if None is not v and k.startswith(XrefChecker.XREF_ENGINE_PREFIX)}
	# @used-by :meth:`Df.Harness.Gate.XrefStagedGate.XrefStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.XrefWorktreeGate.XrefWorktreeGate.verify()`
	# @used-by :meth:`XrefChecker.check()`
	@staticmethod
	def format_error(msg: str) -> str:
		return f'XREF-GATE: {msg[6:]}' if msg.startswith('XREF: ') else (msg if msg.startswith('XREF-GATE:') else f'XREF-GATE: {msg}')
	# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
	# @used-by :meth:`Df.Harness.Gate.XrefStagedGate.XrefStagedGate.verify()`
	@staticmethod
	def has_worktree_xref_diff(repo: Path, base_ref: str='main') -> bool:
		root = Path(repo).resolve()
		gdir = ImmutableGitReadCache.resolve_git_dir(root) if (root / 'scripts/Df/Harness/Xref/Engine.py').is_file() else None
		r = False
		if None is not gdir:
			cdir = ImmutableGitReadCache.resolve_common_dir(gdir)
			head_oid = ImmutableGitReadCache.read_head_oid(root)
			ref_name = base_ref if base_ref.startswith('refs/') else f'refs/heads/{base_ref}'
			base_oid = ImmutableGitReadCache.read_ref_oid(gdir, cdir, ref_name)
			if not (head_oid and head_oid == base_oid):
				raw = df_git_read_text(root, 'diff', '--name-only', f'{base_ref}...HEAD', '--', XrefChecker.XREF_ENGINE_PREFIX) or ''
				r = bool(raw.strip())
		return r
	# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
	# @used-by :meth:`Df.Harness.Gate.XrefStagedGate.XrefStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.XrefWorktreeGate.XrefWorktreeGate.verify()`
	@staticmethod
	def has_xref_engine_paths(rels: Iterable[str]) -> bool:
		return any((Path(str(p)).as_posix().lstrip('./').startswith(XrefChecker.XREF_ENGINE_PREFIX) for p in rels if str(p).strip()))
	# @used-by :meth:`XrefChecker.check()`
	# @used-by :meth:`XrefChecker.is_governed_repo()`
	# @used-by :meth:`XrefChecker.is_pre_tool_governed()`
	# @used-by :meth:`XrefChecker.is_repo_lang_synced()`
	@staticmethod
	def has_xref_marker(text: str | None) -> bool:
		s = text or ''
		return '@used-by' in s or '@uses' in s
	# @used-by :func:`agent_tools.xref_gate.is_xref_governed_repo()`
	# @used-by :meth:`Df.Harness.Gate.XrefStagedGate.XrefStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.XrefWorktreeGate.XrefWorktreeGate.verify()`
	# @used-by :meth:`XrefChecker.is_pre_tool_governed()`
	# @used-by tests/21–40/21.py::T21::t4
	@staticmethod
	def is_governed_repo(repo_root: Path, staged_paths: list[str] | tuple[str, ...]=(), *, overrides_map: dict[str, str | None] | None=None) -> bool:
		repo = Path(repo_root).resolve()
		if not XrefChecker.__is_in_tempdir(repo):
			r = True
		elif any((XrefChecker.has_xref_marker(v) for v in (overrides_map or {}).values())):
			r = True
		else:
			r = any((XrefChecker.has_xref_marker(fp.read_text(encoding='utf-8', errors='replace')) for _, fp in XrefChecker.__iter_repo_source_files(repo)))
		return r
	# @used-by :meth:`Df.Harness.Gate.XrefPreToolGate.XrefPreToolGate.check()`
	@staticmethod
	def is_pre_tool_governed(repo_root: Path | None, target: Path, new_text: str) -> bool:
		has_sig = XrefChecker.has_xref_marker(new_text) or '@override' in new_text or '@Override' in new_text
		if (not XrefChecker.__is_in_tempdir(target)) or has_sig:
			r = True
		elif None is not repo_root:
			r = XrefChecker.is_governed_repo(repo_root)
		else:
			r = False
		return r
	# @used-by :meth:`Df.Harness.Gate.XrefStagedGate.XrefStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.XrefWorktreeGate.XrefWorktreeGate.verify()`
	# @used-by tests/81–100/85.py::T85::t4
	@staticmethod
	def is_repo_lang_synced(repo: Path, lang: str, changed_rels: set[str]) -> bool:
		# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
		if 'php' == lang:
			r = False
		else:
			pat = XrefChecker.DEF_HINT_RE[lang]
			total, annotated = (0, 0)
			for rel, fp in XrefChecker.__iter_repo_source_files(repo, XrefChecker.LANG_EXTS[lang]):
				if rel in changed_rels:
					continue
				txt = fp.read_text(encoding='utf-8', errors='replace')
				if pat.search(txt):
					total += 1
					if XrefChecker.has_xref_marker(txt):
						annotated += 1
			r = 0 == total or annotated == total or ((not XrefChecker.__is_in_tempdir(repo)) and annotated * 10 >= total * 9)
		return r
	# @used-by :meth:`Df.Harness.Gate.XrefStagedGate.XrefStagedGate.__staged_overrides()`
	# @used-by :meth:`Df.Harness.Gate.XrefStagedGate.XrefStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.XrefWorktreeGate.XrefWorktreeGate.verify()`
	# @used-by :meth:`XrefChecker.check()`
	# @used-by :meth:`XrefChecker.verify_legacy_changed_files()`
	# @used-by tests/81–100/85.py::T85::t4
	@staticmethod
	def lang_for_rel(rel: str) -> str | None:
		return None if XrefChecker.__is_skipped_rel(rel) else XrefChecker.EXT_TO_LANG.get(df_path_suffix(rel))
	# @used-by :meth:`Df.Harness.Gate.XrefPreToolGate.XrefPreToolGate.check()`
	@staticmethod
	def resolve_target(args: dict, payload: dict) -> tuple[Path | None, Path, str] | None:
		raw_p = str(args.get('Path') or '').strip()
		r = None
		if raw_p:
			cwd_raw = str(payload.get('cwd') or '').strip()
			cand = normalize_host_path(raw_p)
			target = cand.resolve() if cand.is_absolute() else ((Path(cwd_raw).resolve() / cand).resolve() if cwd_raw else cand.resolve())
			if df_path_suffix(target) in XrefChecker.EXT_TO_LANG:
				repo = df_git_root(target)
				rel = target.relative_to(repo).as_posix() if None is not repo and target.is_relative_to(repo) else target.name
				if not XrefChecker.__is_skipped_rel(rel):
					r = (repo, target, rel)
		return r
	# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
	# @used-by :meth:`Df.Harness.Gate.XrefStagedGate.XrefStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.XrefWorktreeGate.XrefWorktreeGate.verify()`
	@staticmethod
	def run_repo_check(repo: Path, *, lang: str, files: list[str] | None=None, overrides_map: dict[str, str | None] | None=None, self_hosted: bool=False, engine_overrides: dict[str, str] | None=None) -> dict:
		root = Path(repo).resolve()
		has_eng = (root / 'scripts/Df/Harness/Xref/Engine.py').is_file() or bool(engine_overrides)
		return XrefChecker.__run_self_hosted_subprocess(root, lang, files, overrides_map, engine_overrides) if self_hosted and has_eng else Engine(root).check(lang=lang, files=files, overrides_map=overrides_map)
	# @used-by :meth:`Df.Harness.Gate.XrefStagedGate.XrefStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.XrefWorktreeGate.XrefWorktreeGate.verify()`
	@staticmethod
	def verify_legacy_changed_files(repo: Path, lang: str, rels: list[str], cur_texts: dict[str, str | None], base_fn) -> list[str]:
		errs: list[str] = []
		for rel in sorted(rels):
			if lang == XrefChecker.lang_for_rel(rel):
				text = cur_texts.get(rel)
				if None is not text:
					errs.extend(XrefChecker(rel, text, baseline_source=base_fn(repo, rel)).check())
		return errs
	# @used-by :func:`agent_tools.xref_gate.check_file_xref_violations()`
	# @used-by :meth:`Df.Harness.Gate.XrefPreToolGate.XrefPreToolGate.check()`
	# @used-by :meth:`XrefChecker.verify_legacy_changed_files()`
	# @used-by tests/21–40/21.py::T21::t4
	# @used-by tests/81–100/85.py::T85::t2
	# @used-by tests/81–100/87.py::T87::t1
	# @used-by tests/81–100/87.py::T87::t2
	# @used-by tests/81–100/87.py::T87::t3
	def check(self) -> list[str]:
		rel = Path(self.__path).as_posix()
		lang = XrefChecker.lang_for_rel(rel)
		if None is lang:
			r: list[str] = []
		else:
			# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
			checker = {'java': JavaSyncer.check_file_local, 'js': JsSyncer.check_file_local, 'php': PhpSyncer.check_file_local, 'python': PythonSyncer.check_file_local}[lang]
			strict_existing = (None is self.__baseline_source) if 'php' == lang else (None is self.__baseline_source or XrefChecker.has_xref_marker(self.__baseline_source))
			r = [XrefChecker.format_error(e) for e in checker(rel, self.__source, baseline_source=self.__baseline_source, strict_existing=strict_existing)]
		return r

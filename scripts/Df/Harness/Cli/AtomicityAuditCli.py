# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from Df.Core.Git.SystemGitResolver import SystemGitResolver
from Df.Harness.Arch.ResourceAtomicitySpecification import ResourceAtomicitySpecification
import os
import subprocess
# 2026-12-31
# "Add lazy atomicity-audit CLI via AtomicityAuditCli": https://github.com/dmitry-ai/harness/issues/1482
class AtomicityAuditCli:
	__NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
	# 2026-12-31
	# "Add lazy atomicity-audit CLI via AtomicityAuditCli":
	# https://github.com/dmitry-ai/harness/issues/1482
	# @used-by :meth:`AtomicityAuditCli.exec_cli()`
	@classmethod
	def __audit_repo(cls, repo: Path) -> dict[str, Any]:
		root = Path(repo).resolve()
		if not root.is_dir():
			r: dict[str, Any] = {'error': f'Repository directory does not exist: {repo}', 'file_count': 0, 'repo': str(root), 'valid': False, 'violations': []}
		else:
			tracked = cls.__ls_tracked(root)
			r = ResourceAtomicitySpecification.audit_files(root, tracked) if None is not tracked else {'error': f'Not a readable Git repository: {root}', 'file_count': 0, 'repo': str(root), 'valid': False, 'violations': []}
		return r
	# 2026-12-31
	# "Add lazy atomicity-audit CLI via AtomicityAuditCli":
	# https://github.com/dmitry-ai/harness/issues/1482
	# @used-by :meth:`AtomicityAuditCli.format_result()`
	@staticmethod
	def __format_repo(rep: Mapping[str, Any]) -> list[str]:
		status = 'OK' if rep.get('valid') else 'FAIL'
		lines = [f"[{status}] {rep.get('repo')} ({rep.get('file_count', 0)} files, {len(rep.get('violations') or ())} violations)"]
		if rep.get('error'):
			lines.append(f"  ERROR: {rep['error']}")
		for viol in rep.get('violations') or ():
			lines.append(f'  - {viol}')
		return lines
	# 2026-12-31
	# "Add lazy atomicity-audit CLI via AtomicityAuditCli":
	# https://github.com/dmitry-ai/harness/issues/1482
	# @used-by :meth:`AtomicityAuditCli.__audit_repo()`
	@classmethod
	def __ls_tracked(cls, root: Path) -> list[str] | None:
		if not (root / '.git').exists():
			r: list[str] | None = None
		else:
			git_bin = SystemGitResolver.resolve() or 'git'
			cp = subprocess.run([git_bin, '--no-optional-locks', '-C', str(root), 'ls-files', '-z'], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}, check=False, timeout=60, creationflags=cls.__NO_WINDOW)
			r = [p for p in (cp.stdout or '').split('\x00') if p] if 0 == cp.returncode else None
		return r
	# 2026-12-31
	# "Add lazy atomicity-audit CLI via AtomicityAuditCli":
	# https://github.com/dmitry-ai/harness/issues/1482
	# @used-by :meth:`AtomicityAuditCli.register_commands()`
	# @used-by tests/201–220/207.py::T207::t2
	# @used-by tests/201–220/207.py::T207::t3
	@classmethod
	def exec_cli(cls, args: Any) -> dict[str, Any]:
		raw_repos = list(getattr(args, 'repos', ()) or ())
		targets = [Path(r) for r in raw_repos] if raw_repos else [Path.cwd()]
		reports = [cls.__audit_repo(t) for t in targets]
		violations = [v for rep in reports for v in (rep.get('violations') or ())]
		return {'repos': reports, 'valid': bool(reports) and all((bool(rep.get('valid')) for rep in reports)), 'violation_count': len(violations), 'violations': violations}
	# 2026-12-31
	# "Add lazy atomicity-audit CLI via AtomicityAuditCli":
	# https://github.com/dmitry-ai/harness/issues/1482
	# @used-by :meth:`AtomicityAuditCli.register_commands()`
	# @used-by tests/201–220/207.py::T207::t3
	@classmethod
	def format_result(cls, res: Mapping[str, Any], args: Any) -> str | None:
		if 'json' == getattr(args, 'format', 'json'):
			r: str | None = None
		else:
			lines: list[str] = []
			for rep in res.get('repos') or ():
				lines.extend(cls.__format_repo(rep))
			r = '\n'.join(lines) + '\n'
		return r
	# 2026-12-31
	# "Add lazy atomicity-audit CLI via AtomicityAuditCli":
	# https://github.com/dmitry-ai/harness/issues/1482
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_tool_group()`
	@classmethod
	def register_commands(cls, register_fn: Callable) -> None:
		specs = (('repos', {'nargs': '*', 'type': Path, 'help': 'Git repository root(s) to audit (default: current directory)'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'}))
		register_fn('atomicity-audit', 'Audit tracked Git repository files for operational atomicity, fsync durability, and runtime-state leaks (EXEC-7)', specs, cls.exec_cli, exit_code_fn=lambda res: 0 if res.get('valid') else 2, text_fn=cls.format_result)
# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Xref.Java.Syncer import Syncer as JavaSyncer
from Df.Harness.Xref.Js.Syncer import Syncer as JsSyncer
# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
from Df.Harness.Xref.Php.Syncer import Syncer as PhpSyncer
from Df.Harness.Xref.Python.Syncer import Syncer as PythonSyncer
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class Engine:
	# @used-by :func:`Df.Harness.lib.xref_self_host_runner.main()`
	# @used-by :func:`agent_tools.xref.run_xref_check()`
	# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.run_repo_check()`
	# @used-by tests/81–100/85.py::T85::t5
	def __init__(self, repo_root: Path | str) -> None:
		self.__repo_root = Path(repo_root).resolve()
	# @used-by :func:`Df.Harness.lib.xref_self_host_runner.main()`
	# @used-by :func:`agent_tools.xref.run_xref_check()`
	# @used-by :meth:`Df.Harness.Gate.XrefChecker.XrefChecker.run_repo_check()`
	# @used-by tests/81–100/85.py::T85::t5
	def check(self, *, lang: str='all', files: list[str] | None=None, overrides_map: dict[str, str] | None=None) -> dict:
		# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
		runners = {'java': JavaSyncer.check_repo, 'js': JsSyncer.check_repo, 'php': PhpSyncer.check_repo, 'python': PythonSyncer.check_repo}
		file_count, issues = (0, [])
		for name in Engine.__selected_langs(lang):
			sub = runners[name](self.__repo_root, files=files, overrides_map=overrides_map)
			file_count += int(sub.get('file_count', 0))
			issues.extend(sub.get('issues') or ())
		return {'file_count': file_count, 'issue_count': len(issues), 'issues': issues, 'lang': lang, 'repo': self.__repo_root.as_posix(), 'valid': not issues}
	# @used-by :meth:`Engine.check()`
	# @used-by :meth:`Engine.sync_repo()`
	@staticmethod
	def __selected_langs(lang: str) -> tuple[str, ...]:
		norm = str(lang or 'all').strip().lower()
		# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
		if 'all' == norm:
			r: tuple[str, ...] = ('python', 'js', 'java', 'php')
		elif norm in ('javascript', 'js', 'ts', 'typescript'):
			r = ('js',)
		elif norm in ('java', 'php', 'python'):
			r = (norm,)
		else:
			r = ()
		return r
	# @used-by :func:`agent_tools.xref.format_xref_text()`
	@staticmethod
	def format_text(res: dict) -> str:
		lines = [f"xref ({res.get('lang', 'all')}): valid={res.get('valid')} files={res.get('file_count', 0)} issues={res.get('issue_count', 0)}"]
		lines.extend((f'  - {issue}' for issue in (res.get('issues') or ())[:50]))
		# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
		lines.extend((f'  ! {warn}' for warn in (res.get('warnings') or ())[:50]))
		lines.extend((f'  * {changed}' for changed in (res.get('changed_files') or ())[:50]))
		return '\n'.join(lines) + '\n'
	# @used-by :func:`agent_tools.xref.run_xref_sync()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.__sync_combined_xref()`
	# @used-by tests/81–100/85.py::T85::t5
	@staticmethod
	def sync_repo(repo: Path, *, lang: str='all', apply: bool=True, files: list[str] | None=None) -> dict:
		# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
		runners = {'java': JavaSyncer, 'js': JsSyncer, 'php': PhpSyncer, 'python': PythonSyncer}
		root = Path(repo).resolve()
		# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
		file_count, changed, warnings = (0, [], [])
		for name in Engine.__selected_langs(lang):
			sub = runners[name](root).sync(apply=apply, files=files)
			file_count += int(sub.get('file_count', 0))
			changed.extend(sub.get('changed_files') or ())
			warnings.extend(sub.get('warnings') or ())
		return {'applied': apply, 'changed_count': len(changed), 'changed_files': changed, 'file_count': file_count, 'lang': lang, 'repo': root.as_posix(), 'valid': True, 'warnings': warnings}

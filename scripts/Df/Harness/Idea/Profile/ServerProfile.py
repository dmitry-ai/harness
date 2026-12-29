# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any, override
from Df.Harness.Idea.Profile.BaseProfile import BaseProfile
from Df.Harness.Idea.ProjectContext import ProjectContext
import re
# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
class ServerProfile(BaseProfile):
	display_name = 'Server'
	doc_ref = 'profiles/generic.md'
	priority = 50
	profile_id = 'server'
	__DOTS_RE = re.compile(r'\.{2,}')
	__SEG_BAD_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.detect_profiles()`
	# @used-by tests/41–60/48.py::T48::t4
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.detect()`
	@override
	def detect(self, ctx: ProjectContext) -> bool:
		return bool(ServerProfile.__active_servers(ctx))
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.collect_macros()`
	# @used-by tests/41–60/48.py::T48::t4
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.macros()`
	@override
	def macros(self, ctx: ProjectContext) -> dict[str, str]:
		entries = ServerProfile.__server_entries(ctx)
		r: dict[str, str] = {}
		if entries:
			s_base = ctx.root / '\u2c0f/\u227b/\u2655/\u26ef/\U0001d412'
			r['df.s'] = f'../{ctx.rel_posix(s_base)}'
			for _, key, rel in entries:
				if key:
					r[f'df.s.{key}'] = f'${{df.s}}/{rel}'
		return r
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.collect_module_specs()`
	# @used-by tests/41–60/48.py::T48::t9
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.module_specs()`
	@override
	def module_specs(self, ctx: ProjectContext) -> list[dict[str, Any]]:
		r: list[dict[str, Any]] = []
		for _, key, _ in ServerProfile.__server_entries(ctx):
			macro = f'df.s.{key}' if key else 'df.s'
			name = key or ctx.project_name
			r.append({'name': name, 'macro': macro, 'excludes': [], 'sources': []})
		return r
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.collect_root_excludes()`
	# @used-by tests/41–60/48.py::T48::t9
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.root_excludes()`
	@override
	def root_excludes(self, ctx: ProjectContext) -> list[str]:
		return ['\u2c0f/\u227b/\u2655/\u26ef/\U0001d412'] if ServerProfile.__active_servers(ctx) else []
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.collect_vcs_roots()`
	# @used-by tests/41–60/48.py::T48::t4
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.vcs_roots()`
	@override
	def vcs_roots(self, ctx: ProjectContext) -> list[str]:
		r: list[str] = []
		for srv, key, _ in ServerProfile.__server_entries(ctx):
			if (srv / '.git').exists():
				macro = f'df.s.{key}' if key else 'df.s'
				r.append(f'${macro}$')
		return r
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ServerProfile.__server_entries()`
	# @used-by :meth:`ServerProfile.detect()`
	# @used-by :meth:`ServerProfile.root_excludes()`
	@staticmethod
	def __active_servers(ctx: ProjectContext) -> list[Path]:
		has_explicit = any(('df.s' == k or k.startswith('df.s.') for k in (ctx.idea_macros or {})))
		if not ctx.server_roots:
			r: list[Path] = []
		elif ctx.website_roots and (not has_explicit):
			r = []
		else:
			r = list(ctx.server_roots)
		return r
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ServerProfile.__server_entries()`
	@staticmethod
	def __sanitize_key(rel: str) -> str:
		parts: list[str] = []
		for seg in rel.split('/'):
			cleaned = ServerProfile.__DOTS_RE.sub('_', ServerProfile.__SEG_BAD_RE.sub('_', seg)).strip('._')
			parts.append(cleaned or 'server')
		return '.'.join(parts)
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ServerProfile.macros()`
	# @used-by :meth:`ServerProfile.module_specs()`
	# @used-by :meth:`ServerProfile.vcs_roots()`
	@staticmethod
	def __server_entries(ctx: ProjectContext) -> list[tuple[Path, str, str]]:
		s_base = (ctx.root / '\u2c0f/\u227b/\u2655/\u26ef/\U0001d412').resolve()
		used: set[str] = set()
		entries: list[tuple[Path, str, str]] = []
		for srv in ServerProfile.__active_servers(ctx):
			srv_res = srv.resolve()
			if srv_res == s_base:
				entries.append((srv_res, '', ''))
			else:
				rel = srv_res.relative_to(s_base).as_posix()
				key = ServerProfile.__unique_key(ServerProfile.__sanitize_key(rel), used)
				entries.append((srv_res, key, rel))
		return entries
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ServerProfile.__server_entries()`
	@staticmethod
	def __unique_key(base_key: str, used: set[str]) -> str:
		key = base_key
		seq = 2
		while key in used:
			key = f'{base_key}_{seq}'
			seq += 1
		used.add(key)
		return key
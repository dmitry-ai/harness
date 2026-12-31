# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import re
# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
class IdeaModels:
	EXCLUDE_PATTERNS: tuple[str, ...] = (
		'ꘖ',
		'.git',
		'node_modules',
		'node_modules.*',
		'.venv*',
		'*.egg-info',
		'.tox',
		'.nox',
		'htmlcov',
		'.coverage',
		'.coverage.*',
		'.gradle',
		'.cache',
		'.parcel-cache',
		'.turbo',
		'.vite',
		'.next',
		'.nuxt',
		'.svelte-kit',
		'.eslintcache',
		'*.tsbuildinfo',
		'playwright-report',
		'test-results',
		'.playwright-mcp',
		'CachedData',
		'Code Cache',
		'GPUCache',
		'CacheStorage',
		'ScriptCache',
		'Cache_Data',
		'*.hprof',
	)
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	FORBIDDEN_ROOT_EXCLUDES: tuple[str, ...] = ('.agents', 'ꙮ', '🕮')
	SLOT1_DEFAULT = '⛯'
	__SLOT_SUFFIX_RE = re.compile(r'^(?P<prefix>.+?)\s+(?:⛯(?:\s+\S+)?|Plans|ꙮM?\s+[≺≻]|🕮\s+[1-3]|\d{2,})$')
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	@dataclass(frozen=True)
	class ApplyOptions:
		auto_title_prefix: bool = False
		dry_run: bool = False
		icon_path: Path | None = None
		instances: int = 12
		jvm_check: bool = False
		name_prefix: str | None = None
		rename_only: bool = False
		requested: tuple[str, ...] | None = None
		title_prefix: str | None = None
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	@dataclass
	class AuditCollector:
		errors: list[str] = field(default_factory=list)
		# 2026-12-31
		# "Enforce bidirectional V2 IDEA root zone visibility invariant":
		# https://github.com/dmitry-ai/harness/issues/1555
		instance_mounted_roots: dict[str, set[Path]] = field(default_factory=dict)
		seen_cls: set[str] = field(default_factory=set)
		seen_pids: set[str] = field(default_factory=set)
		warnings: list[str] = field(default_factory=list)
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	@dataclass(frozen=True)
	class InstanceRenderSpec:
		flatten_modules: bool
		index: int
		inst_dir: Path
		macros: dict[str, str]
		profiles: tuple[Any, ...]
		specs: tuple[dict[str, Any], ...]
		title_prefix: str | None
		vcs_roots: tuple[str, ...]
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	@dataclass(frozen=True)
	class MacroDirs:
		base_dir: Path
		project_dir: Path | None = None
		props_dir: Path | None = None
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__resolve_title_prefix()`
	# @used-by tests/41–60/48.py::T48::t1
	@staticmethod
	def derive_auto_prefix(project_name: str) -> str:
		stem = re.sub(r'\.(?:com|co\.uk|net|org|io|nl|ro|ca|dev)$', '', str(project_name or '').strip(), flags=re.I)
		parts = [p for p in re.split(r'[^A-Za-z0-9]+', stem) if p]
		if 2 <= len(parts):
			r = ''.join((p[0].upper() for p in parts[:4]))
		elif parts:
			r = parts[0][:4].upper()
		else:
			r = 'P'
		return r
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.detect_existing_title_prefix()`
	# @used-by tests/41–60/48.py::T48::t1
	# @used-by tests/41–60/59.py::T59::t1
	@staticmethod
	def extract_title_prefix(name_text: str, slot1_suffix: str | None=None) -> str:
		clean = str(name_text or '').strip()
		extra = str(slot1_suffix or '').strip()
		if extra and clean.endswith(f' {extra}'):
			r = clean[:-len(extra)].strip()
		else:
			m = IdeaModels.__SLOT_SUFFIX_RE.match(clean)
			r = m.group('prefix').strip() if None is not m else ''
		return r
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.InstanceXmlBuilder.InstanceXmlBuilder.render_name_file()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.__audit_all_instances()`
	# @used-by tests/41–60/48.py::T48::t1
	# @used-by tests/41–60/59.py::T59::t1
	@staticmethod
	def format_instance_title(prefix: str, index: int, slot1_suffix: str=SLOT1_DEFAULT) -> str:
		clean = str(prefix or '').strip()
		if not clean:
			raise ValueError('Instance title prefix must be non-empty')
		# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
		s1 = str(slot1_suffix or '').strip() or IdeaModels.SLOT1_DEFAULT
		fixed = {1: s1, 2: 'Plans', 3: 'ꙮ ≺', 4: 'ꙮ ≻', 5: 'ꙮM ≺', 6: 'ꙮM ≻', 7: '🕮 1', 8: '🕮 2', 9: '🕮 3'}
		suffix = fixed.get(index, str(index))
		return f'{clean} {suffix}'
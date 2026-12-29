# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import posixpath
import re
# 2026-12-29
# "Align cross-platform plan_artifact surface classification on PRE_TOOL":
# https://github.com/dmitry-ai/harness/issues/1278
class PlanArtifactSurfaceSpecification:
	__BRAIN_RE = re.compile(r'/brain/[a-f0-9-]{36}/(.+)$', re.I)
	__IGNORED_NAMES = frozenset({'task.md'})
	__IGNORED_SEGMENTS = frozenset({'.system_generated', '.user_uploaded', 'browser_sandbox', 'scratch'})
	__OPENCODE_DEFAULT_NAMES = frozenset({'implementation_plan.md', 'plan.md', 'walkthrough.md'})
	__OPENCODE_DIR_RE = re.compile(r'/\.opencode/(?:plans|artifacts)/(.+)$', re.I)
	__OPENCODE_ROOT_RE = re.compile(r'/\.opencode/([^/]+)$', re.I)
	__RULE_FILE_MARKERS = ('/ꘖ/kb/', '/rules/', '/skills/', '/references/', '/platforms/')
	__WS_PLAN_RE = re.compile(r'/(?:🕮/)?plans/(.+)$', re.I)
	# 2026-12-29
	# "Align cross-platform plan_artifact surface classification on PRE_TOOL":
	# https://github.com/dmitry-ai/harness/issues/1278
	# @used-by :meth:`PlanArtifactSurfaceSpecification.is_plan_artifact_path()`
	@classmethod
	def __is_user_md_rel(cls, rel: str) -> bool:
		norm = posixpath.normpath('/' + rel.lstrip('/')).lstrip('/')
		parts = [p for p in norm.split('/') if p and '.' != p]
		name_low = parts[-1].lower() if parts else ''
		return bool(parts) and name_low.endswith('.md') and name_low not in cls.__IGNORED_NAMES and '.resolved' not in name_low and all((seg.lower() not in cls.__IGNORED_SEGMENTS for seg in parts[:-1]))
	# 2026-12-29
	# "Align cross-platform plan_artifact surface classification on PRE_TOOL":
	# https://github.com/dmitry-ai/harness/issues/1278
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.infer_surface()`
	@classmethod
	def infer_markdown_surface(cls, norm_path: str) -> str:
		if '/data/scratch/answer-' in norm_path:
			r = 'chat_reply'
		elif any((m in norm_path for m in cls.__RULE_FILE_MARKERS)):
			r = 'rule_file'
		elif cls.is_plan_artifact_path(norm_path):
			r = 'plan_artifact'
		else:
			r = 'markdown_file'
		return r
	# 2026-12-29
	# "Align cross-platform plan_artifact surface classification on PRE_TOOL":
	# https://github.com/dmitry-ai/harness/issues/1278
	# @used-by :meth:`PlanArtifactSurfaceSpecification.infer_markdown_surface()`
	@classmethod
	def is_plan_artifact_path(cls, norm_path: str) -> bool:
		m_ws = cls.__WS_PLAN_RE.search(norm_path)
		m_brain = cls.__BRAIN_RE.search(norm_path)
		m_oc_dir = cls.__OPENCODE_DIR_RE.search(norm_path)
		m_oc_root = cls.__OPENCODE_ROOT_RE.search(norm_path)
		if None is not m_ws:
			r = cls.__is_user_md_rel(m_ws.group(1))
		elif None is not m_brain:
			r = cls.__is_user_md_rel(m_brain.group(1))
		elif None is not m_oc_dir:
			r = cls.__is_user_md_rel(m_oc_dir.group(1))
		elif None is not m_oc_root:
			r = m_oc_root.group(1).lower() in cls.__OPENCODE_DEFAULT_NAMES
		else:
			r = False
		return r
# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Idea.IdeaModels import IdeaModels
import re
# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
class PropertiesResolver:
	MACRO_RE = re.compile(r'\$([A-Za-z0-9_.-]+)\$')
	RESERVED_MACROS = frozenset({'APPLICATION_CONFIG_DIR', 'APPLICATION_HOME_DIR', 'APPLICATION_PLUGINS_DIR', 'MODULE_DIR', 'MODULE_WORKING_DIR', 'PROJECT_DIR', 'PROJECT_NAME', 'USER_HOME'})
	VALID_NAME_RE = re.compile(r'^[A-Za-z0-9_.-]+$')
	VAR_RE = re.compile(r'\$\{([A-Za-z0-9_.-]+)\}')
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`PropertiesResolver.expand_url()`
	@staticmethod
	def __expand_macro_match(match: re.Match[str], props_base: Path, macros: dict[str, str], url: str) -> str:
		key = match.group(1)
		if key not in macros:
			raise ValueError(f'Unknown IntelliJ path macro ${key}$ in {url}')
		val = macros[key]
		return val if Path(val).is_absolute() else (props_base / val).resolve().as_posix()
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`PropertiesResolver.__replace_ref()`
	# @used-by :meth:`PropertiesResolver.resolve_macros()`
	@staticmethod
	def __expand_one(name: str, raw_macros: dict[str, str], resolved: dict[str, str], visiting: set[str]) -> str:
		if name in resolved:
			r = resolved[name]
		elif name in visiting:
			raise ValueError(f'Cyclic .properties macro reference: {name}')
		else:
			visiting.add(name)
			r = PropertiesResolver.VAR_RE.sub(lambda m: PropertiesResolver.__replace_ref(m.group(1), raw_macros, resolved, visiting), raw_macros[name])
			visiting.remove(name)
			resolved[name] = r
		return r
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`PropertiesResolver.__expand_one()`
	@staticmethod
	def __replace_ref(ref: str, raw_macros: dict[str, str], resolved: dict[str, str], visiting: set[str]) -> str:
		if ref not in raw_macros:
			raise ValueError(f'Undefined .properties macro reference: ${{{ref}}}')
		return PropertiesResolver.__expand_one(ref, raw_macros, resolved, visiting)
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`PropertiesResolver.parse_raw_file()`
	# @used-by :meth:`PropertiesResolver.resolve_macros()`
	@staticmethod
	def __validate_macro_name(name: str) -> None:
		if not PropertiesResolver.VALID_NAME_RE.match(name) or '..' in name:
			raise ValueError(f'Invalid .properties macro name: {name!r}')
		if name in PropertiesResolver.RESERVED_MACROS:
			raise ValueError(f'Reserved IntelliJ IDEA macro name cannot be overridden: {name}')
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`PropertiesResolver.parse_raw_file()`
	# @used-by :meth:`PropertiesResolver.resolve_macros()`
	@staticmethod
	def __validate_macro_value(name: str, value: str) -> None:
		if not isinstance(value, str) or '\n' in value or '\r' in value:
			raise ValueError(f'Invalid .properties macro value for {name!r}')
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.MagentoHelper.MagentoHelper.audit_project()`
	# @used-by tests/41–60/48.py::T48::t2
	@staticmethod
	def expand_url(url: str, dirs: IdeaModels.MacroDirs, macros: dict[str, str]) -> Path:
		resolved = PropertiesResolver.resolve_macros(macros) if macros else {}
		raw = url[7:] if url.startswith('file://') else url
		mod_dir = dirs.base_dir.resolve().as_posix()
		proj_dir = (dirs.base_dir if None is dirs.project_dir else dirs.project_dir).resolve().as_posix()
		props_base = (dirs.base_dir if None is dirs.props_dir else dirs.props_dir).resolve()
		raw = raw.replace('$MODULE_DIR$', mod_dir).replace('$PROJECT_DIR$', proj_dir)
		expanded = PropertiesResolver.MACRO_RE.sub(lambda m: PropertiesResolver.__expand_macro_match(m, props_base, resolved, url), raw)
		if '${' in expanded:
			raise ValueError(f'Unresolved template in IntelliJ URL: {expanded}')
		return Path(expanded).resolve()
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectContext.ProjectContext.__load_idea_properties()`
	# @used-by tests/41–60/48.py::T48::t2
	@staticmethod
	def parse_file(path: Path) -> dict[str, str]:
		return PropertiesResolver.resolve_macros(PropertiesResolver.parse_raw_file(path))
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`PropertiesResolver.parse_file()`
	# @used-by tests/41–60/48.py::T48::t2
	@staticmethod
	def parse_raw_file(path: Path) -> dict[str, str]:
		raw_map: dict[str, str] = {}
		for ln in Path(path).read_text(encoding='utf-8-sig').splitlines():
			stripped = ln.strip()
			if not stripped or stripped.startswith(('#', '!')):
				continue
			if '=' not in stripped:
				raise ValueError(f'Malformed .properties line: {ln!r}')
			key, val = stripped.split('=', 1)
			k_clean, v_clean = (key.strip(), val.strip())
			PropertiesResolver.__validate_macro_name(k_clean)
			PropertiesResolver.__validate_macro_value(k_clean, v_clean)
			raw_map[k_clean] = v_clean
		return raw_map
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by tests/41–60/48.py::T48::t2
	@staticmethod
	def render_properties(macros: dict[str, str]) -> str:
		PropertiesResolver.resolve_macros(macros)
		lines = [f'{k}={v}' for k, v in macros.items()]
		return ('\n'.join(lines) + '\n') if lines else ''
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`PropertiesResolver.expand_url()`
	# @used-by :meth:`PropertiesResolver.parse_file()`
	# @used-by :meth:`PropertiesResolver.render_properties()`
	# @used-by tests/41–60/48.py::T48::t2
	# @used-by tests/41–60/48.py::T48::t4
	@staticmethod
	def resolve_macros(raw_macros: dict[str, str]) -> dict[str, str]:
		for name, val in raw_macros.items():
			PropertiesResolver.__validate_macro_name(name)
			PropertiesResolver.__validate_macro_value(name, val)
		resolved: dict[str, str] = {}
		for name in raw_macros:
			PropertiesResolver.__expand_one(name, raw_macros, resolved, set())
		return resolved
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by tests/41–60/48.py::T48::t2
	@staticmethod
	def resolve_module_dir(iml_path: Path) -> Path:
		parent = Path(iml_path).resolve().parent
		return parent.parent if '.idea' == parent.name.lower() else parent
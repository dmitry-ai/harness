# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path
from typing import Any
from Df.Harness.Idea.IdeaModels import IdeaModels
from Df.Harness.Idea.ProjectContext import ProjectContext
from Df.Harness.Idea.PropertiesResolver import PropertiesResolver
import os
import subprocess
import tempfile
# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
class JvmMacroVerifier:
	DEFAULT_DF_IDEA_JAR = Path('C:/work/research/provision/code/Software/IntelliJ IDEA/\u2c0f/\u227b/\u2655/\u26ef/\U0001d40f/\u227b/df-idea.jar')
	__JAVA_PROBE = (
		'import java.net.URL;\n'
		'import java.net.URLClassLoader;\n'
		'import java.nio.charset.StandardCharsets;\n'
		'import java.nio.file.Files;\n'
		'import java.nio.file.Path;\n'
		'import java.util.List;\n'
		'import java.util.Map;\n'
		'import org.jetbrains.jps.model.serialization.PathMacroUtil;\n'
		'public class VerifyIdeaMacros {\n'
		'\tpublic static void main(String[] args) throws Exception {\n'
		'\t\tList<String> cfg = Files.readAllLines(Path.of(args[0]), StandardCharsets.UTF_8);\n'
		'\t\tString jarPath = cfg.get(0);\n'
		'\t\tString projDir = cfg.get(1);\n'
		'\t\tString rootIml = cfg.get(2);\n'
		'\t\tStringBuilder sb = new StringBuilder();\n'
		'\t\tsb.append("MOD_DIR=").append(PathMacroUtil.getModuleDir(rootIml)).append("\\n");\n'
		'\t\tif (!jarPath.isEmpty()) {\n'
		'\t\t\ttry (URLClassLoader cl = new URLClassLoader(new URL[]{Path.of(jarPath).toUri().toURL()}, VerifyIdeaMacros.class.getClassLoader())) {\n'
		'\t\t\t\tClass<?> rCls = Class.forName("df.idea.feature.project_path_macro.MacroPathResolver", true, cl);\n'
		'\t\t\t\tObject resolver = rCls.getMethod("shared").invoke(null);\n'
		'\t\t\t\t@SuppressWarnings("unchecked") Map<String, String> mm = (Map<String, String>) rCls.getMethod("resolveForProject", String.class).invoke(resolver, projDir);\n'
		'\t\t\t\tfor (Map.Entry<String, String> e : mm.entrySet()) { sb.append("MACRO=").append(e.getKey()).append("=").append(e.getValue()).append("\\n"); }\n'
		'\t\t\t}\n'
		'\t\t}\n'
		'\t\tFiles.writeString(Path.of(args[1]), sb.toString(), StandardCharsets.UTF_8);\n'
		'\t}\n'
		'}\n'
	)
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.__init__()`
	# @used-by tests/41–60/59.py::T59::t5
	# @used-by tests/41–60/59.py::T59::t8
	def __init__(self, *, jar_path: Path | None=None, plugin_paths_fn: Callable[[], list[str]] | None=None, run_cmd: Callable[..., Any] | None=None, toolchain_finder: Callable[[], tuple[Path, Path, Path] | None] | None=None) -> None:
		self.__jar_path = JvmMacroVerifier.DEFAULT_DF_IDEA_JAR if None is jar_path else Path(jar_path)
		self.__plugin_paths_fn = JvmMacroVerifier.check_ide_plugin_paths if None is plugin_paths_fn else plugin_paths_fn
		self.__run_cmd = subprocess.run if None is run_cmd else run_cmd
		self.__toolchain_finder = JvmMacroVerifier.find_idea_toolchain if None is toolchain_finder else toolchain_finder
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`JvmMacroVerifier.verify()`
	def __run_probe(self, tc: tuple[Path, Path, Path], td: Path, ctx: ProjectContext, macros: dict[str, str]) -> tuple[dict[str, Any], list[str]]:
		r: dict[str, Any] = {}
		errors: list[str] = []
		java_e, javac_e, jps_j = tc
		jar_arg = str(self.__jar_path) if self.__jar_path.is_file() else ''
		inst_arg = str(ctx.existing_instances[0]) if ctx.existing_instances else str(ctx.root)
		cfg_p, out_p, iml_p = (td / 'in.txt', td / 'out.txt', ctx.root / '.idea/_.iml')
		cfg_p.write_text(f'{jar_arg}\n{inst_arg}\n{iml_p}\n', encoding='utf-8')
		proc = self.__run_cmd([str(javac_e), '-cp', str(jps_j), str(td / 'VerifyIdeaMacros.java')], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=30, check=False)
		if 0 != proc.returncode:
			errors.append(f'javac VerifyIdeaMacros failed ({proc.returncode}): {proc.stderr.strip()}')
		else:
			cp = f'{td}{os.pathsep}{jps_j.parent}/*'
			run_p = self.__run_cmd([str(java_e), '-cp', cp, 'VerifyIdeaMacros', str(cfg_p), str(out_p)], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=30, check=False)
			if 0 != run_p.returncode:
				errors.append(f'java VerifyIdeaMacros failed ({run_p.returncode}): {run_p.stderr.strip()}')
			else:
				r = JvmMacroVerifier.__parse_probe_output(out_p.read_text(encoding='utf-8'), ctx, macros, errors)
		return (r, errors)
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.audit()`
	# @used-by tests/41–60/59.py::T59::t5
	# @used-by tests/41–60/59.py::T59::t8
	def verify(self, ctx: ProjectContext, macros: dict[str, str]) -> dict[str, Any]:
		tc = self.__toolchain_finder()
		plugins = self.__plugin_paths_fn()
		if None is tc:
			r: dict[str, Any] = {'available': False, 'errors': [], 'ide_plugin_instances': plugins, 'verified': True, 'warnings': ['IntelliJ IDEA JBR/jps-model.jar not found; skipped JVM check']}
		elif macros and (not self.__jar_path.is_file()):
			r = {'available': True, 'errors': [f'df-idea.jar not found at {self.__jar_path}; cannot verify macros via MacroPathResolver'], 'ide_plugin_instances': plugins, 'verified': False, 'warnings': []}
		else:
			with tempfile.TemporaryDirectory() as td:
				td_p = Path(td)
				(td_p / 'VerifyIdeaMacros.java').write_text(JvmMacroVerifier.__JAVA_PROBE, encoding='utf-8')
				parsed, errors = self.__run_probe(tc, td_p, ctx, macros)
			r = {'available': True, 'errors': errors, 'ide_plugin_instances': plugins, 'verified': not errors, 'warnings': [], **parsed}
		return r
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`JvmMacroVerifier.__run_probe()`
	@staticmethod
	def __parse_probe_output(stdout: str, ctx: ProjectContext, macros: dict[str, str], errors: list[str]) -> dict[str, Any]:
		mod_dir = ''
		jvm_macros: dict[str, str] = {}
		for ln in stdout.splitlines():
			if ln.startswith('MOD_DIR='):
				mod_dir = ln[8:].strip()
			elif ln.startswith('MACRO=') and '=' in ln[6:]:
				k, v = ln[6:].split('=', 1)
				jvm_macros[k.strip()] = v.strip()
		if not mod_dir:
			errors.append('JVM PathMacroUtil.getModuleDir(_.iml) returned empty MOD_DIR')
		elif Path(mod_dir).resolve() != ctx.root.resolve():
			errors.append(f'JVM PathMacroUtil.getModuleDir(_.iml)={mod_dir} != {ctx.root}')
		JvmMacroVerifier.__validate_jvm_macros(jvm_macros, ctx, macros, errors)
		return {'jvm_macros': jvm_macros, 'module_dir': mod_dir}
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`JvmMacroVerifier.__parse_probe_output()`
	@staticmethod
	def __validate_jvm_macros(jvm_macros: dict[str, str], ctx: ProjectContext, macros: dict[str, str], errors: list[str]) -> None:
		dirs = IdeaModels.MacroDirs(base_dir=ctx.root, props_dir=ctx.root / '.idea')
		for key in macros:
			if key not in jvm_macros:
				errors.append(f'JVM MacroPathResolver did not return declared macro: {key}')
			else:
				expected = PropertiesResolver.expand_url(f'${key}$', dirs, macros).resolve()
				if Path(jvm_macros[key]).resolve() != expected:
					errors.append(f'JVM MacroPathResolver {key}={jvm_macros[key]} != {expected}')
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`JvmMacroVerifier.__init__()`
	# @used-by tests/41–60/59.py::T59::t7
	# @used-by tests/41–60/59.py::T59::t8
	@staticmethod
	def check_ide_plugin_paths(appdata: Path | None=None) -> list[str]:
		raw = os.environ.get('APPDATA', '').strip() if None is appdata else ('' if Path() == appdata else str(appdata).strip())
		r: list[str] = []
		jb = Path(raw) / 'JetBrains' if raw else None
		if None is not jb and jb.is_dir():
			for prop in sorted(jb.glob('IntelliJIdea*/idea.properties')):
				if 'df-idea.jar' in prop.read_text(encoding='utf-8', errors='replace'):
					r.append(prop.parent.name)
		return r
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`JvmMacroVerifier.__init__()`
	# @used-by tests/41–60/59.py::T59::t7
	@staticmethod
	def find_idea_toolchain(base_dir: Path | None=None) -> tuple[Path, Path, Path] | None:
		base = Path('C:/Program Files/JetBrains') if None is base_dir else base_dir
		r: tuple[Path, Path, Path] | None = None
		if base.is_dir():
			for cand in sorted(base.glob('IntelliJ IDEA*'), reverse=True):
				java_e, javac_e, jps_j = (cand / 'jbr/bin/java.exe', cand / 'jbr/bin/javac.exe', cand / 'lib/jps-model.jar')
				if java_e.is_file() and javac_e.is_file() and jps_j.is_file():
					r = (java_e, javac_e, jps_j)
					break
		return r
# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from urllib.parse import urlparse
from Df.Harness.Idea.IdeaModels import IdeaModels
from Df.Harness.Idea.ProjectContext import ProjectContext
from Df.Harness.Idea.PropertiesResolver import PropertiesResolver
import json
import os
import re
import uuid
import xml.etree.ElementTree as ET
# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
class MagentoHelper:
	DEFAULT_EXCLUDES = ('pub/media', 'pub/opt', 'pub/static', 'var', 'vendor/magento/magento2-base')
	# 2026-12-31
	# "Remove contradictory Magento var sourceFolder from IDEA module IML":
	# https://github.com/dmitry-ai/harness/issues/1440
	DEFAULT_SOURCES: tuple[tuple[str, bool], ...] = ()
	SLOT1_SUFFIX = '\u26ef \U0001d40c'
	__APACHE_DOCROOT_RE = re.compile(r'''(?im)^\s*DocumentRoot\s+(?:"([^"\r\n]+)"|'([^'\r\n]+)'|([^\s;#\r\n]+))''')
	__NGINX_MAGE_RE = re.compile(r'''(?im)^\s*set\s+\$MAGE_ROOT\s+(?:"([^"\r\n]+)"|'([^'\r\n]+)'|([^;\s\r\n]+))\s*;''')
	__NGINX_ROOT_RE = re.compile(r'''(?im)^\s*root\s+(?:"([^"\r\n]+)"|'([^'\r\n]+)'|([^;\s\r\n]+))\s*;''')
	__SKIP_SCAN = frozenset({'.git', 'generated', 'node_modules', 'pub', 'snapshots', 'var', 'vendor'})
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.audit_instance()`
	@staticmethod
	def __audit_composer_and_debug(inst_dir: Path, index: int, errors: list[str]) -> ET.Element | None:
		ws_path = inst_dir / '.idea/workspace.xml'
		root_el: ET.Element | None = None
		if ws_path.is_file():
			try:
				root_el = ET.fromstring(ws_path.read_text(encoding='utf-8-sig'))
			except (OSError, ET.ParseError) as exc:
				errors.append(f'{inst_dir.name}: malformed workspace.xml: {exc}')
		if None is not root_el:
			cs = root_el.find("./component[@name='ComposerSettings']")
			if None is cs or 'DONT_SYNCHRONIZE' != cs.attrib.get('synchronizationState') or 'false' != cs.attrib.get('updatePackages'):
				errors.append(f'{inst_dir.name}: ComposerSettings must enforce synchronizationState="DONT_SYNCHRONIZE" and updatePackages="false" (df.tips/t/2412)')
			php_ws = root_el.find("./component[@name='PhpWorkspaceProjectConfiguration']")
			if None is not php_ws and None is not php_ws.find('include_path'):
				errors.append(f'{inst_dir.name}: PhpWorkspaceProjectConfiguration must not contain <include_path> (df.tips/t/2412)')
			dbg = root_el.find("./component[@name='PhpDebugGeneral']")
			if 1 < index and None is not dbg and 'true' == dbg.attrib.get('listening_started'):
				errors.append(f'{inst_dir.name}: xDebug listening_started="true" is allowed only in instance --1')
		return root_el
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.audit_instance()`
	@staticmethod
	def __audit_php_xml(inst_dir: Path, errors: list[str]) -> None:
		php_path = inst_dir / '.idea/php.xml'
		if php_path.is_file():
			try:
				txt = php_path.read_text(encoding='utf-8-sig')
				ET.fromstring(txt)
			except (OSError, ET.ParseError) as exc:
				errors.append(f'{inst_dir.name}: malformed php.xml: {exc}')
			else:
				if 'PhpIncludePathManager' in txt:
					errors.append(f'{inst_dir.name}: php.xml must not contain PhpIncludePathManager (df.tips/t/2412)')
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.audit_v2_layout()`
	@staticmethod
	def __audit_vhosts(ctx: ProjectContext, m_root: Path, errors: list[str]) -> None:
		m_res = m_root.resolve()
		allowed = {m_res, (m_res / 'pub').resolve()}
		checks = (('apache_vhost_conf', MagentoHelper.__APACHE_DOCROOT_RE, 'Apache DocumentRoot'), ('nginx_vhost_conf', MagentoHelper.__NGINX_ROOT_RE, 'Nginx root'))
		for key, pat, label in checks:
			raw_path = ctx.resolved_paths.get(key)
			vhost_p = Path(raw_path) if raw_path else None
			if None is not vhost_p and vhost_p.is_file():
				raw_doc = MagentoHelper.__extract_vhost_root(vhost_p.read_text(encoding='utf-8-sig', errors='replace'), pat)
				if raw_doc and '$' not in raw_doc and Path(raw_doc).resolve() not in allowed:
					errors.append(f'{label} in {vhost_p.name} points to {raw_doc} instead of {m_res.as_posix()}[/pub]')
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.__ensure_php_servers()`
	@staticmethod
	def __create_local_php_server(ctx: ProjectContext, root_el: ET.Element, m_posix: str) -> None:
		envs = ctx.environments.get('environments') if isinstance(ctx.environments, dict) else None
		local_url = str((envs.get('local') or {}).get('url') or '').strip() if isinstance(envs, dict) else ''
		if local_url:
			parsed = urlparse(local_url)
			host = parsed.hostname or 'localhost.com'
			port = parsed.port or (443 if 'https' == parsed.scheme else 80)
			ps_el = MagentoHelper.__upsert_component(root_el, 'PhpServers')
			srvs = ps_el.find('servers') if None is not ps_el.find('servers') else ET.SubElement(ps_el, 'servers')
			srv = ET.SubElement(srvs, 'server', {'host': host, 'id': str(uuid.uuid4()), 'name': f'{host}:{port}', 'port': str(port), 'use_path_mappings': 'true'})
			ET.SubElement(ET.SubElement(srv, 'path_mappings'), 'mapping', {'local-root': '$df.m$', 'remote-root': m_posix})
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.customize_workspace()`
	@staticmethod
	def __ensure_composer_elements(root_el: ET.Element, m_root: Path, macro: str) -> None:
		composers = MagentoHelper.find_nested_composers(m_root)
		cc = MagentoHelper.__upsert_component(root_el, 'ComposerConfigs')
		cc.clear()
		cc.attrib['name'] = 'ComposerConfigs'
		opts = ET.SubElement(cc, 'option', {'name': 'configs'})
		for rel in composers:
			ET.SubElement(opts, 'option', {'value': f'${macro}$/{rel}'})
		ET.SubElement(cc, 'option', {'name': 'notifyAboutSettingsSync', 'value': 'false'})
		cs = MagentoHelper.__upsert_component(root_el, 'ComposerSettings')
		cs.attrib.update({'loadUpdateAvailability': 'false', 'notifyAboutMissingVendor': 'false', 'showQuickActionsPanel': 'false', 'synchronizationState': 'DONT_SYNCHRONIZE', 'updatePackages': 'false'})
		if None is cs.find('pharConfigPath'):
			ET.SubElement(cs, 'pharConfigPath').text = f'${macro}$/composer.json'
		if None is cs.find('execution'):
			ET.SubElement(ET.SubElement(cs, 'execution'), 'executable', {'path': 'composer11'})
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.customize_workspace()`
	@staticmethod
	def __ensure_php_debug_and_interp(root_el: ET.Element, index: int) -> None:
		php_ws = MagentoHelper.__upsert_component(root_el, 'PhpWorkspaceProjectConfiguration')
		php_ws.attrib['interpreter_name'] = r'C:\server\php\php.exe'
		for inc in list(php_ws.findall('include_path')):
			php_ws.remove(inc)
		dbg = root_el.find("./component[@name='PhpDebugGeneral']")
		if 1 == index:
			if None is dbg:
				dbg = MagentoHelper.__upsert_component(root_el, 'PhpDebugGeneral')
				dbg.attrib['xdebug_debug_port'] = '9500'
			if 'listening_started' not in dbg.attrib:
				dbg.attrib['listening_started'] = 'true'
		elif None is not dbg:
			dbg.attrib.pop('listening_started', None)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.customize_workspace()`
	@staticmethod
	def __ensure_php_servers(ctx: ProjectContext, root_el: ET.Element, m_root: Path, index: int) -> None:
		if 1 == index:
			m_posix = m_root.resolve().as_posix()
			ps = root_el.find("./component[@name='PhpServers']")
			if None is not ps and None is not ps.find('.//server'):
				for mapping in ps.findall('.//mapping'):
					if '$df.m$' == mapping.attrib.get('local-root') or mapping.attrib.get('remote-root'):
						mapping.attrib['remote-root'] = m_posix
			else:
				MagentoHelper.__create_local_php_server(ctx, root_el, m_posix)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.__audit_vhosts()`
	@staticmethod
	def __extract_vhost_root(text: str, pat: re.Pattern[str]) -> str:
		m = pat.search(text)
		raw_doc = next((g.strip() for g in m.groups() if g), '') if None is not m else ''
		if '$MAGE_ROOT' in raw_doc:
			mm = MagentoHelper.__NGINX_MAGE_RE.search(text)
			mage_val = next((g.strip() for g in mm.groups() if g), '') if None is not mm else ''
			if mage_val:
				raw_doc = raw_doc.replace('$MAGE_ROOT', mage_val)
		return raw_doc
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.render_json_schemas_xml()`
	@staticmethod
	def __json_schema_paths(ctx: ProjectContext, m_root: Path, macro: str) -> list[str]:
		paths = [f'file://${macro}$/composer.json']
		owned = ctx.app_config('magento').get('owned_modules')
		if isinstance(owned, dict) and owned:
			paths.extend((f'file://${macro}$/vendor/{pkg}/composer.json' for pkg in sorted(owned) if (m_root / 'vendor' / pkg / 'composer.json').is_file()))
		else:
			paths.extend(MagentoHelper.__vendor_core_schemas(m_root, macro))
		return paths
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.__create_local_php_server()`
	# @used-by :meth:`MagentoHelper.__ensure_composer_elements()`
	# @used-by :meth:`MagentoHelper.__ensure_php_debug_and_interp()`
	@staticmethod
	def __upsert_component(root_el: ET.Element, name: str) -> ET.Element:
		found = root_el.find(f"./component[@name='{name}']")
		return found if None is not found else ET.SubElement(root_el, 'component', {'name': name})
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.__json_schema_paths()`
	@staticmethod
	def __vendor_core_schemas(m_root: Path, macro: str) -> list[str]:
		out: list[str] = []
		vendor_dir = m_root / 'vendor'
		if vendor_dir.is_dir():
			for sub in sorted(vendor_dir.iterdir()):
				if sub.is_dir() and sub.name not in ('bin', 'composer', 'magento'):
					for pkg in sorted(sub.iterdir()):
						if (pkg / 'composer.json').is_file() and 'core' == pkg.name:
							out.append(f'file://${macro}$/vendor/{sub.name}/{pkg.name}/composer.json')
		return out
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.audit_instance()`
	@staticmethod
	def audit_instance(ctx: ProjectContext, inst_dir: Path, index: int, macros: dict[str, str]) -> tuple[list[str], list[str]]:
		errors: list[str] = []
		warnings: list[str] = []
		MagentoHelper.__audit_php_xml(inst_dir, errors)
		root_el = MagentoHelper.__audit_composer_and_debug(inst_dir, index, errors)
		if 1 == index and None is not root_el:
			srv_el = root_el.find("./component[@name='PhpServers']//mapping")
			if None is not srv_el and srv_el.attrib.get('remote-root'):
				r_path = Path(srv_el.attrib['remote-root']).resolve()
				roots = MagentoHelper.find_magento_roots(ctx)
				if roots and r_path != roots[0].resolve():
					errors.append(f'{inst_dir.name}: PhpServers remote-root {r_path} does not match Magento root {roots[0]}')
		return (errors, warnings)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.audit_project()`
	@staticmethod
	def audit_project(ctx: ProjectContext, macros: dict[str, str]) -> tuple[list[str], list[str]]:
		errors: list[str] = []
		warnings: list[str] = []
		roots = MagentoHelper.find_magento_roots(ctx)
		if roots and 'df.m' not in macros:
			errors.append('Missing required Magento path macro df.m in .idea/.properties')
		elif roots and 'df.m' in macros:
			dirs = IdeaModels.MacroDirs(base_dir=ctx.root, props_dir=ctx.root / '.idea')
			try:
				resolved = PropertiesResolver.expand_url('$df.m$', dirs, macros)
			except ValueError as exc:
				errors.append(f'Invalid df.m macro: {exc}')
			else:
				if resolved != roots[0].resolve():
					errors.append(f'df.m resolves to {resolved} instead of {roots[0].resolve()}')
		return (errors, warnings)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.audit_v2_layout()`
	@staticmethod
	def audit_v2_layout(ctx: ProjectContext) -> tuple[list[str], list[str]]:
		errors: list[str] = []
		warnings: list[str] = []
		roots = MagentoHelper.find_magento_roots(ctx)
		if roots:
			apps = ctx.project_config.get('apps') if isinstance(ctx.project_config, dict) else None
			if not isinstance(apps, list) or 'magento' not in apps:
				warnings.append('Missing "apps": ["magento"] in \ua616/project.json')
			if not ctx.app_config('magento').get('owned_modules'):
				warnings.append('Missing owned_modules in \ua616/apps/magento/config.json')
			envs = ctx.environments.get('environments') if isinstance(ctx.environments, dict) else None
			if not isinstance(envs, dict) or not (envs.get('local') or {}).get('url'):
				warnings.append('Missing environments.local.url in \ua616/environments.json')
			MagentoHelper.__audit_vhosts(ctx, roots[0], errors)
		return (errors, warnings)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.customize_workspace()`
	@staticmethod
	def customize_workspace(ctx: ProjectContext, root_el: ET.Element, index: int) -> None:
		roots = MagentoHelper.find_magento_roots(ctx)
		if roots:
			MagentoHelper.__ensure_composer_elements(root_el, roots[0], 'df.m')
			MagentoHelper.__ensure_php_debug_and_interp(root_el, index)
			MagentoHelper.__ensure_php_servers(ctx, root_el, roots[0], index)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.render_php_xml()`
	# @used-by tests/41–60/49.py::T49::t9
	@staticmethod
	def detect_php_version(m_root: Path) -> str:
		r = '8.3'
		comp = m_root / 'composer.json'
		if comp.is_file():
			try:
				data = json.loads(comp.read_text(encoding='utf-8-sig'))
			except (OSError, ValueError):
				data = None
			req = data.get('require') if isinstance(data, dict) else None
			raw_php = str(req.get('php') or '') if isinstance(req, dict) else ''
			cleaned = re.sub(r'<\s*(?!=)[78]\.\d+(?:\.\d+)?', '', raw_php)
			hits = re.findall(r'\b([78]\.\d)\b', cleaned)
			if hits:
				r = max(hits, key=lambda v: tuple((int(p) for p in v.split('.'))))
		return r
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.render_php_xml()`
	# @used-by tests/41–60/49.py::T49::t1
	@staticmethod
	def detect_phpunit_config_rel(m_root: Path) -> str:
		if (m_root / 'dev/tests/unit/phpunit.xml.dist').is_file():
			r = 'dev/tests/unit/phpunit.xml.dist'
		elif (m_root / 'update/dev/tests/unit/phpunit.xml.dist').is_file():
			r = 'update/dev/tests/unit/phpunit.xml.dist'
		else:
			r = 'dev/tests/unit/phpunit.xml.dist'
		return r
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.detect()`
	# @used-by :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.macros()`
	# @used-by :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.module_specs()`
	# @used-by :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.root_excludes()`
	# @used-by :meth:`MagentoHelper.audit_instance()`
	# @used-by :meth:`MagentoHelper.audit_project()`
	# @used-by :meth:`MagentoHelper.audit_v2_layout()`
	# @used-by :meth:`MagentoHelper.customize_workspace()`
	# @used-by :meth:`MagentoHelper.instance_files()`
	@staticmethod
	def find_magento_roots(ctx: ProjectContext) -> list[Path]:
		markers = ('app/etc/di.xml', 'bin/magento', 'app/etc/env.php', 'app/etc/config.php')
		return [w for w in ctx.website_roots if any(((w / mk).is_file() for mk in markers))]
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.__ensure_composer_elements()`
	@staticmethod
	def find_nested_composers(m_root: Path) -> list[str]:
		found: list[str] = []
		for cur, dirs, files in os.walk(m_root):
			dirs[:] = sorted((d for d in dirs if d not in MagentoHelper.__SKIP_SCAN))
			cur_p = Path(cur)
			if cur_p != m_root and 'composer.json' in files:
				found.append(cur_p.relative_to(m_root).as_posix() + '/composer.json')
		return sorted(found)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.instance_files()`
	@staticmethod
	def instance_files(ctx: ProjectContext) -> dict[str, str]:
		roots = MagentoHelper.find_magento_roots(ctx)
		if not roots:
			r: dict[str, str] = {}
		else:
			m_root = roots[0]
			r = {'.idea/php.xml': MagentoHelper.render_php_xml(m_root, 'df.m'), '.idea/jsonSchemas.xml': MagentoHelper.render_json_schemas_xml(ctx, m_root, 'df.m')}
		return r
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.instance_files()`
	@staticmethod
	def render_json_schemas_xml(ctx: ProjectContext, m_root: Path, macro: str) -> str:
		proj = ET.Element('project', {'version': '4'})
		comp = ET.SubElement(proj, 'component', {'name': 'JsonSchemaMappingsProjectConfiguration'})
		entry = ET.SubElement(ET.SubElement(ET.SubElement(comp, 'state'), 'map'), 'entry', {'key': 'composer.json'})
		info = ET.SubElement(ET.SubElement(entry, 'value'), 'SchemaInfo')
		ET.SubElement(info, 'option', {'name': 'name', 'value': 'composer.json'})
		ET.SubElement(info, 'option', {'name': 'relativePathToSchema', 'value': 'https://getcomposer.org/schema.json'})
		ET.SubElement(info, 'option', {'name': 'applicationDefined', 'value': 'true'})
		lst = ET.SubElement(ET.SubElement(info, 'option', {'name': 'patterns'}), 'list')
		for p_url in MagentoHelper.__json_schema_paths(ctx, m_root, macro):
			ET.SubElement(ET.SubElement(lst, 'Item'), 'option', {'name': 'path', 'value': p_url})
		ET.indent(proj, space='  ')
		return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(proj, encoding='unicode') + '\n'
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`MagentoHelper.instance_files()`
	@staticmethod
	def render_php_xml(m_root: Path, macro: str) -> str:
		ver = MagentoHelper.detect_php_version(m_root)
		phpunit_rel = MagentoHelper.detect_phpunit_config_rel(m_root)
		proj = ET.Element('project', {'version': '4'})
		md = ET.SubElement(ET.SubElement(proj, 'component', {'name': 'MessDetector'}), 'phpmd_settings')
		ET.SubElement(md, 'MessDetectorConfiguration', {'tool_path': f'${macro}$/vendor/bin/phpmd'})
		cs = ET.SubElement(ET.SubElement(proj, 'component', {'name': 'PhpCSFixer'}), 'phpcsfixer_settings')
		ET.SubElement(cs, 'PhpCSFixerConfiguration', {'tool_path': f'${macro}$/vendor/bin/php-cs-fixer'})
		sh = ET.SubElement(proj, 'component', {'name': 'PhpProjectSharedConfiguration', 'php_language_level': ver})
		ET.SubElement(sh, 'option', {'name': 'suggestChangeDefaultLanguageLevel', 'value': 'false'})
		pu = ET.SubElement(ET.SubElement(proj, 'component', {'name': 'PhpUnit'}), 'phpunit_settings')
		ET.SubElement(pu, 'PhpUnitSettings', {'configuration_file_path': f'${macro}$/{phpunit_rel}', 'custom_loader_path': f'${macro}$/vendor/autoload.php', 'use_configuration_file': 'true'})
		ET.indent(proj, space='  ')
		return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(proj, encoding='unicode') + '\n'
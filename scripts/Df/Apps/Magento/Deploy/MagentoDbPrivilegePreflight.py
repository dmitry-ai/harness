# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.ThemeTopologyResolver import ThemeTopologyResolver
from Df.Apps.Magento.Deploy.HyvaLocalBuilder import HyvaLocalBuilder
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
import base64
import json
import re
# 2026-12-28
# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
# https://github.com/dmitry-ai/harness/issues/1182
class MagentoDbPrivilegePreflight:
	# 2026-12-29
	# "Derive Magento DB preflight privileges from target DbValidator.php":
	# https://github.com/dmitry-ai/harness/issues/1233
	DB_VALIDATOR_REL = 'setup/src/Magento/Setup/Validator/DbValidator.php'
	PREFLIGHT_PHP = r"""$r=getcwd();$l=@json_decode(@file_get_contents("$r/composer.lock"),true)?:[];$c=@json_decode(@file_get_contents("$r/composer.json"),true)?:[];$pkgs=[];foreach($l["packages"]??[] as $p){$n=strtolower($p["name"]??"");$v=ltrim($p["version"]??"","v");$mods=[];$pd="$r/vendor/$n";if(is_dir($pd)){$it=new RecursiveIteratorIterator(new RecursiveDirectoryIterator($pd,FilesystemIterator::SKIP_DOTS));foreach($it as $fi){if($fi->isFile()&&"module.xml"===$fi->getFilename()&&"etc"===basename($fi->getPath())){$mxml=@file_get_contents($fi->getPathname());if($mxml&&preg_match('/<module\b[^>]*\bname=["\']([^"\']+)["\']/',$mxml,$mm)){$mods[]=$mm[1];}}}}$mods=array_values(array_unique($mods));sort($mods);$pkgs[$n]=["version"=>$v,"composer_json"=>@json_decode(@file_get_contents("$pd/composer.json"),true)?:[],"modules"=>$mods];}$cv=$pkgs["magento/product-community-edition"]["version"]??$pkgs["magento/product-enterprise-edition"]["version"]??$pkgs["magento/magento2-base"]["version"]??"";if(!$cv){foreach(["magento/product-community-edition","magento/product-enterprise-edition","magento/magento2-base"] as $k){if(!empty($c["require"][$k])){$cv=ltrim((string)$c["require"][$k],"^~>=< v");break;}}}$cm=is_file("$r/vendor/composer/autoload_classmap.php")?(array)@include "$r/vendor/composer/autoload_classmap.php":[];$cmf=[];$rp=$r."/";foreach($cm as $fp){if(is_string($fp)&&0===strpos($fp,$rp)){$cmf[]=substr($fp,strlen($rp));}}$fs=[];foreach(json_decode(base64_decode($argv[1]),true)?:[] as $rel){$fp="$r/$rel";if(is_file($fp)){$fs[$rel]=base64_encode(file_get_contents($fp));}}$tr=[];$sc=[];$st=[];$al=[];$dbe="";$dn="";$gr=[];$tmpOk=false;$tmpErr="";$skipDb=!empty($argv[2])&&"1"===$argv[2];$dv="setup/src/Magento/Setup/Validator/DbValidator.php";if(!$skipDb&&!isset($fs[$dv])&&is_file("$r/$dv")&&false!==($dvb=@file_get_contents("$r/$dv"))){$fs[$dv]=base64_encode($dvb);}$env=is_file("$r/app/etc/env.php")?@include "$r/app/etc/env.php":null;$db=is_array($env)?($env["db"]["connection"]["default"]??null):null;if(!$skipDb&&is_array($db)){try{$pfx=$env["db"]["table_prefix"]??"";$h=trim((string)($db["host"]??"127.0.0.1"));$dn=(string)($db["dbname"]??"");if(!empty($db["unix_socket"])){$dsn="mysql:unix_socket=".$db["unix_socket"].";dbname=".$dn;}elseif(0===strpos($h,"/")){$dsn="mysql:unix_socket=".$h.";dbname=".$dn;}elseif(false!==strrpos($h,":")&&ctype_digit(substr($h,strrpos($h,":")+1))){$dsn="mysql:host=".trim(substr($h,0,strrpos($h,":")),"[]").";port=".substr($h,strrpos($h,":")+1).";dbname=".$dn;}else{$dsn="mysql:host=".$h.";dbname=".$dn;}$pdo=new PDO($dsn,(string)($db["username"]??""),(string)($db["password"]??""),[PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);$tr=$pdo->query("SELECT theme_id,parent_id,theme_path AS code,area FROM {$pfx}theme")->fetchAll(PDO::FETCH_ASSOC)?:[];$sc=$pdo->query("SELECT scope,scope_id,path,value FROM {$pfx}core_config_data WHERE path IN ('design/theme/theme_id','general/locale/code','dev/js/minify_files','dev/css/minify_files','dev/static/sign')")->fetchAll(PDO::FETCH_ASSOC)?:[];$st=$pdo->query("SELECT store_id,website_id,is_active FROM {$pfx}store")->fetchAll(PDO::FETCH_ASSOC)?:[];$al=$pdo->query("SELECT DISTINCT interface_locale FROM {$pfx}admin_user WHERE is_active=1")->fetchAll(PDO::FETCH_COLUMN)?:[];foreach($tr as $trow){if("frontend"===strtolower((string)($trow["area"]??""))&&!empty($trow["code"])){$cr="app/design/frontend/".trim((string)$trow["code"],"/")."/web/css/styles.css";if(!isset($fs[$cr])&&is_file("$r/$cr")){$fs[$cr]=base64_encode(file_get_contents("$r/$cr"));}}}$gr=$pdo->query("SHOW GRANTS FOR CURRENT_USER()")->fetchAll(PDO::FETCH_COLUMN)?:[];$curRole="";try{$curRole=(string)($pdo->query("SELECT CURRENT_ROLE()")->fetchColumn()?:"");}catch(\Throwable $e){}if($curRole&&"NONE"!==strtoupper($curRole)&&"NULL"!==strtoupper($curRole)){$rls=array_values(array_filter(array_map("trim",explode(",",$curRole))));if($rls){$u=[];foreach($rls as $rl){$u[]=preg_match('/^`.*`$/',$rl)||false!==strpos($rl,"@")?$rl:"`".str_replace("`","``",$rl)."`";}try{foreach($pdo->query("SHOW GRANTS FOR CURRENT_USER() USING ".implode(",",$u))->fetchAll(PDO::FETCH_COLUMN)?:[] as $g){$gr[]=$g;}}catch(\Throwable $e){}}}try{$tn="_df_pf_tmp_".bin2hex(random_bytes(4));$pdo->exec("CREATE TEMPORARY TABLE `{$tn}` (id INT NOT NULL)");$pdo->exec("DROP TEMPORARY TABLE IF EXISTS `{$tn}`");$tmpOk=true;}catch(\Throwable $e){$tmpErr=$e->getMessage();}}catch(\Throwable $e){$dbe=$e->getMessage();}}elseif(!$skipDb&&is_file("$r/app/etc/env.php")){$dbe="Missing db.connection.default in app/etc/env.php";}echo json_encode(["admin_locales"=>$al,"autoload_classmap_files"=>array_values(array_unique($cmf)),"classmap_authoritative"=>!empty($c["config"]["classmap-authoritative"]),"core_version"=>$cv,"db_checked"=>!$skipDb,"db_error"=>$dbe,"db_grants"=>array_values(array_unique($gr)),"db_name"=>$dn,"db_temp_table_error"=>$tmpErr,"db_temp_table_ok"=>$tmpOk,"files_b64"=>$fs,"installed_packages"=>$pkgs,"store_configs"=>$sc,"stores"=>$st,"theme_rows"=>$tr]);"""
	REQUIRED_PRIVILEGES = ('ALTER', 'ALTER ROUTINE', 'CREATE', 'CREATE ROUTINE', 'CREATE TEMPORARY TABLES', 'CREATE VIEW', 'DELETE', 'DROP', 'EXECUTE', 'INDEX', 'INSERT', 'LOCK TABLES', 'SELECT', 'SHOW VIEW', 'TRIGGER', 'UPDATE')
	# 2026-12-29
	# "Make MagentoDeployPlanBuilder rollback-safe for generated/ and pre-DB-mutation setup:upgrade failures":
	# https://github.com/dmitry-ai/harness/issues/1230
	ROUTINE_ONLY_PRIVILEGES = frozenset({'ALTER ROUTINE', 'CREATE ROUTINE'})
	# 2026-12-29
	# "Derive Magento DB preflight privileges from target DbValidator.php":
	# https://github.com/dmitry-ai/harness/issues/1233
	__DBV_ARRAY_RE = re.compile(r'\$requiredPrivileges\s*=\s*(?:\[|array\s*\()(.*?)(?:\]|\))\s*;', re.DOTALL)
	__DBV_COMMENT_RE = re.compile(r'/\*.*?\*/|(?://|#)[^\n]*', re.DOTALL)
	__DBV_TOKEN_RE = re.compile(r"""['"]([A-Z][A-Z ]+)['"]""")
	__GRANT_RE = re.compile(r'^\s*GRANT\s+(.+?)\s+ON\s+(?:[A-Z]+\s+)?(.+?)\s+TO\s+', re.IGNORECASE)
	__SETUP_PHP_NAMES = frozenset({'installdata.php', 'installschema.php', 'recurring.php', 'recurringdata.php', 'upgradedata.php', 'upgradeschema.php'})
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__init__()`
	def __init__(self, transport: SshPosixTransport, store_root: Path) -> None:
		self.__transport = transport
		self.__store = store_root
	# 2026-12-29
	# "Derive Magento DB preflight privileges from target DbValidator.php":
	# https://github.com/dmitry-ai/harness/issues/1233
	# @used-by :meth:`MagentoDbPrivilegePreflight.missing_upgrade_privileges()`
	@classmethod
	def __collect_missing_grants(cls, preflight: Mapping[str, Any], required: tuple[str, ...]) -> list[str]:
		db_name, held = (str(preflight.get('db_name') or '').strip(), set())
		for line in preflight.get('db_grants') or ():
			held.update(cls.__parse_grant_privileges(str(line), db_name, required))
		return [p for p in required if p not in held]
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :meth:`MagentoDbPrivilegePreflight.__parse_grant_privileges()`
	@staticmethod
	def __extract_grant_schema(raw_target: str) -> str | None:
		clean = str(raw_target or '').strip()
		if not clean.endswith('.*'):
			r: str | None = None
		else:
			schema = clean[:-2].strip()
			if 2 <= len(schema) and schema.startswith('`') and schema.endswith('`'):
				schema = schema[1:-1].replace('``', '`')
			r = schema if schema else None
		return r
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :meth:`MagentoDbPrivilegePreflight.__parse_grant_privileges()`
	@classmethod
	def __extract_priv_tokens(cls, raw_privs: str, required: Sequence[str]=()) -> set[str]:
		# 2026-12-29
		# "Derive Magento DB preflight privileges from target DbValidator.php":
		# https://github.com/dmitry-ai/harness/issues/1233
		allowed = tuple(required) if required else cls.REQUIRED_PRIVILEGES
		out: set[str] = set()
		for raw in raw_privs.split(','):
			if '(' in raw or ')' in raw:
				continue
			tok = ' '.join(raw.strip().upper().split())
			if tok in ('ALL', 'ALL PRIVILEGES'):
				out.update(allowed)
			elif tok in allowed:
				out.add(tok)
		return out
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :meth:`MagentoDbPrivilegePreflight.__collect_missing_grants()`
	@classmethod
	def __parse_grant_privileges(cls, grant_sql: str, db_name: str, required: Sequence[str]=()) -> set[str]:
		m = cls.__GRANT_RE.match(str(grant_sql or '').strip())
		r: set[str] = set()
		if None is not m:
			schema = cls.__extract_grant_schema(m.group(2))
			if None is not schema and ('*' == schema or (bool(db_name) and cls.__sql_like_matches(schema, db_name))):
				# 2026-12-29
				# "Derive Magento DB preflight privileges from target DbValidator.php":
				# https://github.com/dmitry-ai/harness/issues/1233
				r = cls.__extract_priv_tokens(m.group(1), required)
		return r
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :meth:`MagentoDbPrivilegePreflight.may_require_upgrade()`
	@classmethod
	def __path_may_upgrade(cls, low: str) -> bool:
		parts = low.split('/')
		if (not low) or any((seg in ('test', 'tests') for seg in parts)):
			r = False
		else:
			r = low in ('app/etc/config.php', 'composer.json') or low.startswith('vendor/') or low.endswith(('/etc/db_schema.xml', '/etc/module.xml')) or ('/setup/patch/' in f'/{low}') or (parts[-1] in cls.__SETUP_PHP_NAMES)
		return r
	# 2026-12-29
	# "Derive Magento DB preflight privileges from target DbValidator.php":
	# https://github.com/dmitry-ai/harness/issues/1233
	# @used-by :meth:`MagentoDbPrivilegePreflight.missing_upgrade_privileges()`
	@classmethod
	def __resolve_required_privileges(cls, preflight: Mapping[str, Any], staged_files: Mapping[str, Any] | None) -> tuple[str, ...]:
		r = cls.REQUIRED_PRIVILEGES
		for src in (staged_files, preflight.get('files')):
			if isinstance(src, Mapping) and cls.DB_VALIDATOR_REL in src and (None is not src[cls.DB_VALIDATOR_REL]):
				r = cls.extract_required_privileges(src[cls.DB_VALIDATOR_REL]) or cls.REQUIRED_PRIVILEGES
				break
		return r
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :meth:`MagentoDbPrivilegePreflight.__parse_grant_privileges()`
	@staticmethod
	def __sql_like_matches(pattern: str, target: str) -> bool:
		r = pattern.casefold() == target.casefold()
		if not r:
			parts, idx, n = ([], 0, len(pattern))
			while idx < n:
				ch = pattern[idx]
				if '\\' == ch and idx + 1 < n:
					parts.append(re.escape(pattern[idx + 1]))
					idx += 2
				else:
					parts.append('.*' if '%' == ch else ('.' if '_' == ch else re.escape(ch)))
					idx += 1
			r = None is not re.fullmatch(''.join(parts), target, re.IGNORECASE)
		return r
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._capture_preflight()`
	def capture(self, env_cfg: Mapping[str, Any], workspace: PayloadWorkspace, *, skip_db: bool=False) -> dict[str, Any]:
		root_dir = SshPosixTransport.assert_confined(env_cfg['root_dir'], env_cfg['confinement_prefix'])
		paths_b64 = base64.b64encode(json.dumps(sorted(set(workspace.upload_paths).union(workspace.delete_paths))).encode('utf-8')).decode('ascii')
		script = f"cd {SshPosixTransport.posix_quote(root_dir)}\nphp -r {SshPosixTransport.posix_quote(self.PREFLIGHT_PHP)} {SshPosixTransport.posix_quote(paths_b64)} {SshPosixTransport.posix_quote('1' if skip_db else '0')}\n"
		res = self.__transport.run_script(env_cfg['ssh_target'], script, confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], ssh_options=env_cfg['ssh_options'])
		if not res.get('ok'):
			r: dict[str, Any] = {'core_version': '', 'errors': [f"PREFLIGHT_SSH_FAILED: {res.get('stderr') or res.get('exit_code')}"], 'files': {}, 'installed_packages': {}, 'topology': {}}
		else:
			r = self.parse_preflight_json(str(res.get('stdout') or ''), store_root=self.__store)
		return r
	# 2026-12-29
	# "Derive Magento DB preflight privileges from target DbValidator.php":
	# https://github.com/dmitry-ai/harness/issues/1233
	# @used-by :meth:`MagentoDbPrivilegePreflight.__resolve_required_privileges()`
	# @used-by tests/121–140/129.py::T129::t7
	@classmethod
	def extract_required_privileges(cls, source: bytes | str | None) -> tuple[str, ...] | None:
		r: tuple[str, ...] | None = None
		if None is not source:
			text = source.decode('utf-8', errors='replace') if isinstance(source, (bytes, bytearray)) else str(source)
			m = cls.__DBV_ARRAY_RE.search(cls.__DBV_COMMENT_RE.sub('', text))
			if None is not m:
				tokens = tuple(sorted({' '.join(tok.upper().split()) for tok in cls.__DBV_TOKEN_RE.findall(m.group(1))}))
				r = tokens if tokens else None
		return r
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :meth:`MagentoDbPrivilegePreflight.should_skip_db()`
	# @used-by tests/101–120/118.py::T118::t1
	@classmethod
	def may_require_upgrade(cls, paths: Sequence[str]) -> bool:
		return any((cls.__path_may_upgrade(str(p or '').replace('\\', '/').lstrip('/').lower()) for p in paths))
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__build_remote_plan()`
	# @used-by tests/101–120/118.py::T118::t2
	# @used-by tests/121–140/129.py::T129::t2
	# @used-by tests/121–140/129.py::T129::t7
	@classmethod
	def missing_upgrade_privileges(cls, preflight: Mapping[str, Any], goal: Any, *, staged_files: Mapping[str, Any] | None=None) -> list[str]:
		errs: list[str] = []
		if bool(getattr(goal, 'upgrade', False)) and any((k in preflight for k in ('db_checked', 'db_grants', 'db_temp_table_ok'))):
			if 'db_checked' in preflight and (not bool(preflight.get('db_checked'))):
				errs.append('PREFLIGHT_DB_PRIVILEGES_UNCHECKED: setup:upgrade requires verified remote DB privileges before maintenance')
			else:
				# 2026-12-29
				# "Derive Magento DB preflight privileges from target DbValidator.php":
				# https://github.com/dmitry-ai/harness/issues/1233
				missing = cls.__collect_missing_grants(preflight, cls.__resolve_required_privileges(preflight, staged_files))
				if missing:
					note = ' (shared-hosting DbValidator routine-only gate; core DDL/DML/TRIGGER privileges present)' if set(missing).issubset(cls.ROUTINE_ONLY_PRIVILEGES) else ''
					errs.append(f"PREFLIGHT_DB_PRIVILEGES_MISSING: missing {', '.join(missing)} on database {str(preflight.get('db_name') or '').strip() or '<unknown>'}{note}")
				if False is preflight.get('db_temp_table_ok'):
					errs.append(f"PREFLIGHT_DB_TEMP_TABLE_FAILED: {str(preflight.get('db_temp_table_error') or 'CREATE TEMPORARY TABLE probe failed')}")
		return errs
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :meth:`MagentoDbPrivilegePreflight.capture()`
	@staticmethod
	def parse_preflight_json(raw_stdout: str, *, store_root: Path) -> dict[str, Any]:
		try:
			doc = json.loads(raw_stdout)
		except ValueError as exc:
			r: dict[str, Any] = {'core_version': '', 'errors': [f'PREFLIGHT_JSON_INVALID: {exc}'], 'files': {}, 'installed_packages': {}, 'topology': {}}
		else:
			if not isinstance(doc, Mapping):
				r = {'core_version': '', 'errors': ['PREFLIGHT_JSON_INVALID: expected JSON object'], 'files': {}, 'installed_packages': {}, 'topology': {}}
			else:
				errs = [f"PREFLIGHT_DB_ERROR: {doc['db_error']}"] if str(doc.get('db_error') or '').strip() else []
				files = {k: base64.b64decode(v) for k, v in (doc.get('files_b64') or {}).items()}
				topo = doc.get('topology') or ThemeTopologyResolver.resolve(theme_rows=doc.get('theme_rows') or (), store_configs=doc.get('store_configs') or (), stores=doc.get('stores') or (), admin_locales=doc.get('admin_locales') or (), magento_root=store_root)
				r = {'autoload_classmap_files': set(doc.get('autoload_classmap_files') or ()), 'classmap_authoritative': bool(doc.get('classmap_authoritative')), 'core_version': str(doc.get('core_version') or ''), 'db_checked': bool(doc.get('db_checked', True)), 'db_grants': tuple((str(g) for g in (doc.get('db_grants') or ()))), 'db_name': str(doc.get('db_name') or ''), 'db_temp_table_error': str(doc.get('db_temp_table_error') or ''), 'db_temp_table_ok': doc.get('db_temp_table_ok'), 'errors': errs, 'files': files, 'installed_packages': doc.get('installed_packages') or {}, 'topology': topo}
		return r
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__build_remote_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._capture_preflight()`
	@staticmethod
	def save_preflight_rollback(workspace: PayloadWorkspace, run_id: str, s_files: Mapping[str, Any], paths: Sequence[str] | None=None) -> None:
		for rel in sorted(set(workspace.upload_paths).union(workspace.delete_paths) if None is paths else set(paths)):
			if rel in s_files and None is not s_files[rel]:
				raw = s_files[rel] if isinstance(s_files[rel], bytes) else str(s_files[rel]).encode('utf-8')
				workspace.save_rollback_blob(run_id, rel, raw, existed=True)
			else:
				workspace.save_rollback_blob(run_id, rel, b'', existed=False)
	# 2026-12-28
	# "Extract Magento DB privilege preflight and gate setup:upgrade before maintenance":
	# https://github.com/dmitry-ai/harness/issues/1182
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._capture_preflight()`
	@classmethod
	def should_skip_db(cls, workspace: PayloadWorkspace, *, dry_run: bool) -> bool:
		all_paths = (*workspace.upload_paths, *workspace.delete_paths)
		return dry_run and (not HyvaLocalBuilder.needs_static_topology(all_paths)) and (not cls.may_require_upgrade(all_paths))
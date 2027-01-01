<?php
# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Refactor preflight.php into DbPrivilegePreflight class":
# https://github.com/dmitry-ai/harness/issues/1658
namespace Df\Harness\Magento\Php;
use FilesystemIterator;
use PDO;
use RecursiveDirectoryIterator;
use RecursiveIteratorIterator;
use Throwable;
if (!class_exists(DbPrivilegePreflight::class, false)) {
	/**
	 * 2027-01-01
	 * "Refactor preflight.php into DbPrivilegePreflight class":
	 * https://github.com/dmitry-ai/harness/issues/1658
	 * @used-by scripts/Df/Apps/Magento/Deploy/MagentoDbPrivilegePreflight.py
	 * @used-by scripts/Df/Apps/Magento/Php/DbPrivilegePreflight.php
	 */
	final class DbPrivilegePreflight {
		/**
		 * 2027-01-01
		 * @used-by self::run()
		 * @param mixed[] $requestedFiles
		 * @return mixed[]
		 */
		static function capture(string $rootDir, array $requestedFiles, bool $skipDb):array {
			$lock = self::readJson("$rootDir/composer.lock");
			$comp = self::readJson("$rootDir/composer.json");
			$pkgs = self::collectPackages($rootDir, $lock);
			$cv = self::resolveCoreVersion($pkgs, $comp);
			$cmf = self::collectClassmapFiles($rootDir);
			$fs = self::readRequestedFiles($rootDir, $requestedFiles, $skipDb);
			$db = $skipDb
				? ['al' => [], 'dbe' => '', 'dn' => '', 'fs' => $fs, 'gr' => [], 'sc' => [], 'st' => [], 'tmpErr' => '', 'tmpOk' => false, 'tr' => []]
				: self::probeDatabase($rootDir, $fs);
			return [
				'admin_locales' => $db['al']
				,'autoload_classmap_files' => $cmf
				,'classmap_authoritative' => !empty($comp['config']['classmap-authoritative'])
				,'core_version' => $cv
				,'db_checked' => !$skipDb
				,'db_error' => $db['dbe']
				,'db_grants' => array_values(array_unique($db['gr']))
				,'db_name' => $db['dn']
				,'db_temp_table_error' => $db['tmpErr']
				,'db_temp_table_ok' => $db['tmpOk']
				,'files_b64' => $db['fs']
				,'installed_packages' => $pkgs
				,'store_configs' => $db['sc']
				,'stores' => $db['st']
				,'theme_rows' => $db['tr']
			];
		}

		/**
		 * 2027-01-01
		 * @used-by scripts/Df/Apps/Magento/Php/DbPrivilegePreflight.php
		 * @param string[] $argv
		 */
		static function run(array $argv = []):void {
			$raw = isset($argv[1]) ? base64_decode((string)$argv[1], true) : false;
			$files = false !== $raw ? json_decode($raw, true) : [];
			$skipDb = !empty($argv[2]) && '1' === $argv[2];
			echo json_encode(self::capture((string)getcwd(), is_array($files) ? $files : [], $skipDb));
		}

		/**
		 * 2027-01-01
		 * @used-by self::probeDatabase()
		 * @param mixed[] $db
		 */
		private static function buildDsn(array $db):string {
			$h = trim((string)($db['host'] ?? '127.0.0.1'));
			$dn = (string)($db['dbname'] ?? '');
			if (!empty($db['unix_socket'])) {
				$r = 'mysql:unix_socket=' . $db['unix_socket'] . ';dbname=' . $dn;
			}
			elseif (0 === strpos($h, '/')) {
				$r = 'mysql:unix_socket=' . $h . ';dbname=' . $dn;
			}
			elseif (preg_match('/^(?:\[([^\]]+)\]|([^:]+)):(\d+)$/', $h, $m)) {
				$host = '' !== $m[1] ? $m[1] : $m[2];
				$r = 'mysql:host=' . $host . ';port=' . $m[3] . ';dbname=' . $dn;
			}
			else {
				$r = 'mysql:host=' . $h . ';dbname=' . $dn;
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::capture()
		 * @return string[]
		 */
		private static function collectClassmapFiles(string $root):array {
			$cm = is_file("$root/vendor/composer/autoload_classmap.php") ? (array)@include "$root/vendor/composer/autoload_classmap.php" : [];
			$cmf = [];
			$rp = $root . '/';
			foreach ($cm as $fp) {
				if (is_string($fp) && 0 === strpos($fp, $rp)) {
					$cmf[] = substr($fp, strlen($rp));
				}
			}
			return array_values(array_unique($cmf));
		}

		/**
		 * 2027-01-01
		 * @used-by self::capture()
		 * @param mixed[] $lock
		 * @return mixed[]
		 */
		private static function collectPackages(string $root, array $lock):array {
			$pkgs = [];
			foreach ($lock['packages'] ?? [] as $p) {
				if (!is_array($p)) {
					continue;
				}
				$n = strtolower((string)($p['name'] ?? ''));
				$v = ltrim((string)($p['version'] ?? ''), 'v');
				$mods = [];
				$pd = "$root/vendor/$n";
				if (is_dir($pd)) {
					$it = new RecursiveIteratorIterator(new RecursiveDirectoryIterator($pd, FilesystemIterator::SKIP_DOTS));
					foreach ($it as $fi) {
						if ($fi->isFile() && 'module.xml' === $fi->getFilename() && 'etc' === basename($fi->getPath())) {
							$mxml = @file_get_contents($fi->getPathname());
							if ($mxml && preg_match('/<module\b[^>]*\bname=["\']([^"\']+)["\']/', $mxml, $mm)) {
								$mods[] = $mm[1];
							}
						}
					}
				}
				$mods = array_values(array_unique($mods));
				sort($mods);
				$pkgs[$n] = ['composer_json' => self::readJson("$pd/composer.json"), 'modules' => $mods, 'version' => $v];
			}
			return $pkgs;
		}

		/**
		 * 2027-01-01
		 * @used-by self::capture()
		 * @param array<string, string> $fs
		 * @return mixed[]
		 */
		private static function probeDatabase(string $root, array $fs):array {
			$r = ['al' => [], 'dbe' => '', 'dn' => '', 'fs' => $fs, 'gr' => [], 'sc' => [], 'st' => [], 'tmpErr' => '', 'tmpOk' => false, 'tr' => []];
			$env = is_file("$root/app/etc/env.php") ? @include "$root/app/etc/env.php" : null;
			$db = is_array($env) ? ($env['db']['connection']['default'] ?? null) : null;
			if (!is_array($db)) {
				if (is_file("$root/app/etc/env.php")) {
					$r['dbe'] = 'Missing db.connection.default in app/etc/env.php';
				}
			}
			else {
				$pdo = null;
				try {
					$pfx = (string)($env['db']['table_prefix'] ?? '');
					if (!preg_match('/^[A-Za-z0-9_]*$/', $pfx)) {
						$r['dbe'] = 'Invalid db.table_prefix in app/etc/env.php';
					}
					else {
						$r['dn'] = (string)($db['dbname'] ?? '');
						$pdo = new PDO(self::buildDsn($db), (string)($db['username'] ?? ''), (string)($db['password'] ?? ''), [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
						$r['tr'] = $pdo->query("SELECT theme_id,parent_id,theme_path AS code,area FROM `{$pfx}theme`")->fetchAll(PDO::FETCH_ASSOC) ?: [];
						$r['sc'] = $pdo->query("SELECT scope,scope_id,path,value FROM `{$pfx}core_config_data` WHERE path IN ('design/theme/theme_id','general/locale/code','dev/js/minify_files','dev/css/minify_files','dev/static/sign')")->fetchAll(PDO::FETCH_ASSOC) ?: [];
						$r['st'] = $pdo->query("SELECT store_id,website_id,is_active FROM `{$pfx}store`")->fetchAll(PDO::FETCH_ASSOC) ?: [];
						$r['al'] = $pdo->query("SELECT DISTINCT interface_locale FROM `{$pfx}admin_user` WHERE 1 = is_active")->fetchAll(PDO::FETCH_COLUMN) ?: [];
						foreach ($r['tr'] as $trow) {
							if ('frontend' === strtolower((string)($trow['area'] ?? '')) && !empty($trow['code'])) {
								$cr = 'app/design/frontend/' . trim((string)$trow['code'], '/') . '/web/css/styles.css';
								if (!isset($r['fs'][$cr]) && is_file("$root/$cr") && false !== ($cb = @file_get_contents("$root/$cr"))) {
									$r['fs'][$cr] = base64_encode($cb);
								}
							}
						}
						$r['gr'] = self::probeGrants($pdo);
						[$r['tmpOk'], $r['tmpErr']] = self::probeTempTable($pdo);
					}
				}
				catch (Throwable $e) {
					$r['dbe'] = $e->getMessage();
				}
				finally {
					$pdo = null;
				}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::probeDatabase()
		 * @return string[]
		 */
		private static function probeGrants(PDO $pdo):array {
			$gr = $pdo->query('SHOW GRANTS FOR CURRENT_USER()')->fetchAll(PDO::FETCH_COLUMN) ?: [];
			$curRole = '';
			try {
				$curRole = (string)($pdo->query('SELECT CURRENT_ROLE()')->fetchColumn() ?: '');
			}
			catch (Throwable $e) {
			}
			if ($curRole && 'NONE' !== strtoupper($curRole) && 'NULL' !== strtoupper($curRole)) {
				$rls = array_values(array_filter(array_map('trim', explode(',', $curRole))));
				if ($rls) {
					$u = [];
					foreach ($rls as $rl) {
						$u[] = preg_match('/^`.*`$/', $rl) || false !== strpos($rl, '@') ? $rl : '`' . str_replace('`', '``', $rl) . '`';
					}
					try {
						foreach ($pdo->query('SHOW GRANTS FOR CURRENT_USER() USING ' . implode(',', $u))->fetchAll(PDO::FETCH_COLUMN) ?: [] as $g) {
							$gr[] = $g;
						}
					}
					catch (Throwable $e) {
					}
				}
			}
			return $gr;
		}

		/**
		 * 2027-01-01
		 * @used-by self::probeDatabase()
		 * @return array{0: bool, 1: string}
		 */
		private static function probeTempTable(PDO $pdo):array {
			$ok = false;
			$err = '';
			try {
				$tn = '_df_pf_tmp_' . bin2hex(random_bytes(4));
				$pdo->exec("CREATE TEMPORARY TABLE `{$tn}` (id INT NOT NULL)");
				$pdo->exec("DROP TEMPORARY TABLE IF EXISTS `{$tn}`");
				$ok = true;
			}
			catch (Throwable $e) {
				$err = $e->getMessage();
			}
			return [$ok, $err];
		}

		/**
		 * 2027-01-01
		 * @used-by self::capture()
		 * @used-by self::collectPackages()
		 * @return mixed[]
		 */
		private static function readJson(string $path):array {
			$raw = is_file($path) ? @file_get_contents($path) : false;
			$d = false !== $raw ? @json_decode($raw, true) : null;
			return is_array($d) ? $d : [];
		}

		/**
		 * 2027-01-01
		 * @used-by self::capture()
		 * @param mixed[] $requested
		 * @return array<string, string>
		 */
		private static function readRequestedFiles(string $root, array $requested, bool $skipDb):array {
			$fs = [];
			foreach ($requested as $rel) {
				if (is_string($rel)) {
					$fp = "$root/$rel";
					if (is_file($fp) && false !== ($b = @file_get_contents($fp))) {
						$fs[$rel] = base64_encode($b);
					}
				}
			}
			$dv = 'setup/src/Magento/Setup/Validator/DbValidator.php';
			if (!$skipDb && !isset($fs[$dv]) && is_file("$root/$dv") && false !== ($dvb = @file_get_contents("$root/$dv"))) {
				$fs[$dv] = base64_encode($dvb);
			}
			return $fs;
		}

		/**
		 * 2027-01-01
		 * @used-by self::capture()
		 * @param mixed[] $pkgs
		 * @param mixed[] $composer
		 */
		private static function resolveCoreVersion(array $pkgs, array $composer):string {
			$cv = $pkgs['magento/product-community-edition']['version'] ?? $pkgs['magento/product-enterprise-edition']['version'] ?? $pkgs['magento/magento2-base']['version'] ?? '';
			if ('' === $cv) {
				foreach (['magento/product-community-edition', 'magento/product-enterprise-edition', 'magento/magento2-base'] as $k) {
					if (!empty($composer['require'][$k])) {
						$cv = ltrim((string)$composer['require'][$k], '^~>=< v');
						break;
					}
				}
			}
			return $cv;
		}
	}
}
if ('' !== ($a0 = (string)($_SERVER['argv'][0] ?? '')) && false !== ($me = realpath(__FILE__)) && $me === realpath($a0)) {
	DbPrivilegePreflight::run($_SERVER['argv']);
}
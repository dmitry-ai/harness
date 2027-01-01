<?php
# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Refactor composer_extra_map.php and db_fingerprint.php into OOP probe classes":
# https://github.com/dmitry-ai/harness/issues/1657
namespace Df\Harness\Magento\Php;
use PDO;
use Throwable;
if (!class_exists(DbFingerprintProbe::class, false)) {
	/**
	 * 2027-01-01
	 * "Refactor composer_extra_map.php and db_fingerprint.php into OOP probe classes":
	 * https://github.com/dmitry-ai/harness/issues/1657
	 * @used-by scripts/Df/Apps/Magento/Deploy/MagentoDeployPlanBuilder.py
	 * @used-by scripts/Df/Apps/Magento/Php/DbFingerprintProbe.php
	 */
	final class DbFingerprintProbe {
		/**
		 * 2027-01-01
		 * @used-by self::run()
		 */
		static function fingerprint(string $envPath = 'app/etc/env.php'):string {
			$r = 'ERR';
			$pdo = null;
			try {
				$e = is_file($envPath) ? @include $envPath : null;
				$d = is_array($e) ? ($e['db']['connection']['default'] ?? null) : null;
				if (is_array($d)) {
					$pfx = (string)($e['db']['table_prefix'] ?? '');
					if (preg_match('/^[A-Za-z0-9_]*$/', $pfx)) {
						$pdo = new PDO(
							self::buildDsn($d)
							,(string)($d['username'] ?? '')
							,(string)($d['password'] ?? '')
							,[PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]
						);
						$m = $pdo->query("SELECT module,schema_version,data_version FROM `{$pfx}setup_module` ORDER BY module")->fetchAll(PDO::FETCH_NUM);
						$pl = $pdo->query("SELECT patch_id,patch_name FROM `{$pfx}patch_list` ORDER BY patch_id")->fetchAll(PDO::FETCH_NUM);
						$r = hash('sha256', (string)json_encode([$m, $pl]));
					}
				}
			}
			catch (Throwable $x) {
				$r = 'ERR';
			}
			finally {
				$pdo = null;
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by scripts/Df/Apps/Magento/Php/DbFingerprintProbe.php
		 * @param string[] $argv
		 */
		static function run(array $argv = []):void {
			$p = (string)($argv[1] ?? '');
			echo self::fingerprint('' !== $p ? $p : 'app/etc/env.php');
		}

		/**
		 * 2027-01-01
		 * @used-by self::fingerprint()
		 * @param mixed[] $d
		 */
		private static function buildDsn(array $d):string {
			$h = trim((string)($d['host'] ?? '127.0.0.1'));
			$dn = (string)($d['dbname'] ?? '');
			if (!empty($d['unix_socket'])) {
				$r = 'mysql:unix_socket=' . $d['unix_socket'] . ';dbname=' . $dn;
			}
			elseif (0 === strpos($h, '/')) {
				$r = 'mysql:unix_socket=' . $h . ';dbname=' . $dn;
			}
			elseif (false !== ($colon = strrpos($h, ':')) && ctype_digit(substr($h, $colon + 1))) {
				$r = 'mysql:host=' . trim(substr($h, 0, $colon), '[]') . ';port=' . substr($h, $colon + 1) . ';dbname=' . $dn;
			}
			else {
				$r = 'mysql:host=' . $h . ';dbname=' . $dn;
			}
			return $r;
		}
	}
}
if ('' !== ($a0 = (string)($_SERVER['argv'][0] ?? '')) && false !== ($me = realpath(__FILE__)) && $me === realpath($a0)) {
	DbFingerprintProbe::run($_SERVER['argv']);
}
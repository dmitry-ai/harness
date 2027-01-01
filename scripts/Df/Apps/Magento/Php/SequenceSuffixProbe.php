<?php
# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Refactor sequence_suffix_probe.php into SequenceSuffixProbe class":
# https://github.com/dmitry-ai/harness/issues/1651
namespace Df\Harness\Magento\Php;
use PDO;
use Throwable;
if (!class_exists(SequenceSuffixProbe::class, false)) {
	/**
	 * 2027-01-01
	 * "Refactor sequence_suffix_probe.php into SequenceSuffixProbe class":
	 * https://github.com/dmitry-ai/harness/issues/1651
	 * @used-by scripts/Df/Apps/Magento/Php/SequenceSuffixProbe.php
	 * @used-by scripts/Df/Apps/Magento/Verify/LocalSequenceSuffixVerifier.py
	 */
	final class SequenceSuffixProbe {
		/**
		 * 2027-01-01
		 * @used-by self::run()
		 * @return array{db_error: string, rows: mixed[]}
		 */
		static function probe(string $envPath):array {
			$err = '';
			$rows = [];
			$pdo = null;
			try {
				$env = is_file($envPath) ? @include $envPath : null;
				$db = is_array($env) ? ($env['db']['connection']['default'] ?? null) : null;
				if (!is_array($db)) {
					$err = 'Missing db.connection.default in app/etc/env.php';
				}
				else {
					$pfx = (string)($env['db']['table_prefix'] ?? '');
					if (!preg_match('/^[A-Za-z0-9_]*$/', $pfx)) {
						$err = 'Invalid db.table_prefix in app/etc/env.php';
					}
					else {
						$pdo = new PDO(
							self::buildDsn($db)
							,(string)($db['username'] ?? '')
							,(string)($db['password'] ?? '')
							,[PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION, PDO::ATTR_TIMEOUT => 5]
						);
						$rows = $pdo->query("SELECT profile_id, meta_id, suffix, is_active FROM `{$pfx}sales_sequence_profile` WHERE 1 = is_active ORDER BY profile_id")->fetchAll(PDO::FETCH_ASSOC) ?: [];
					}
				}
			}
			catch (Throwable $e) {
				$err = $e->getMessage();
			}
			finally {
				$pdo = null;
			}
			return ['db_error' => $err, 'rows' => $rows];
		}

		/**
		 * 2027-01-01
		 * @used-by scripts/Df/Apps/Magento/Php/SequenceSuffixProbe.php
		 * @param string[] $argv
		 */
		static function run(array $argv = []):void {
			echo json_encode(self::probe((string)($argv[1] ?? '')));
		}

		/**
		 * 2027-01-01
		 * @used-by self::probe()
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
	SequenceSuffixProbe::run($_SERVER['argv']);
}
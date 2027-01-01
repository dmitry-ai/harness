<?php
# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Refactor composer_extra_map.php and db_fingerprint.php into OOP probe classes":
# https://github.com/dmitry-ai/harness/issues/1657
namespace Df\Harness\Magento\Php;
if (!class_exists(ComposerExtraMapProbe::class, false)) {
	/**
	 * 2027-01-01
	 * "Refactor composer_extra_map.php and db_fingerprint.php into OOP probe classes":
	 * https://github.com/dmitry-ai/harness/issues/1657
	 * @used-by scripts/Df/Apps/Magento/Deploy/MagentoDeployPlanBuilder.py
	 * @used-by scripts/Df/Apps/Magento/Php/ComposerExtraMapProbe.php
	 */
	final class ComposerExtraMapProbe {
		/**
		 * 2027-01-01
		 * @used-by self::run()
		 */
		static function hasExtraMap(string $rawPackages, string $baseDir = '.'):bool {
			$r = false;
			$root = rtrim($baseDir, '/\\');
			$ps = array_filter(array_map('trim', explode("\n", $rawPackages)));
			$lk = self::readJson("$root/composer.lock");
			$by = [];
			foreach ($lk['packages'] ?? [] as $p) {
				if (is_array($p)) {
					$by[strtolower((string)($p['name'] ?? ''))] = $p;
				}
			}
			foreach ($ps as $n) {
				$ln = strtolower($n);
				$c = self::readJson("$root/vendor/$ln/composer.json");
				if (!empty($c['extra']['map']) || !empty($by[$ln]['extra']['map'])) {
					$r = true;
					break;
				}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by scripts/Df/Apps/Magento/Php/ComposerExtraMapProbe.php
		 * @param string[] $argv
		 */
		static function run(array $argv = []):void {
			echo self::hasExtraMap((string)($argv[1] ?? '')) ? '1' : '0';
		}

		/**
		 * 2027-01-01
		 * @used-by self::hasExtraMap()
		 * @return mixed[]
		 */
		private static function readJson(string $path):array {
			$raw = is_file($path) ? @file_get_contents($path) : false;
			$d = false !== $raw ? @json_decode($raw, true) : null;
			return is_array($d) ? $d : [];
		}
	}
}
if ('' !== ($a0 = (string)($_SERVER['argv'][0] ?? '')) && false !== ($me = realpath(__FILE__)) && $me === realpath($a0)) {
	ComposerExtraMapProbe::run($_SERVER['argv']);
}
<?php
# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Refactor snapshot sync PHP scripts into OOP command classes":
# https://github.com/dmitry-ai/harness/issues/1659
namespace Df\Harness\Magento\Php;
if (!class_exists(DriftHashesProbe::class, false)) {
	/**
	 * 2027-01-01
	 * "Refactor snapshot sync PHP scripts into OOP command classes":
	 * https://github.com/dmitry-ai/harness/issues/1659
	 * @used-by scripts/Df/Apps/Magento/Php/DriftHashesProbe.php
	 * @used-by scripts/Df/Apps/Magento/Sync/MagentoSnapshotReconciler.py
	 */
	final class DriftHashesProbe {
		/**
		 * 2027-01-01
		 * @used-by self::run()
		 * @param mixed[] $rels
		 * @return array{core_version: string, hashes: array<string, string>}
		 */
		static function probe(string $rootDir, array $rels):array {
			$rr = realpath($rootDir) ?: $rootDir;
			$cv = self::resolveCoreVersion($rr);
			$hs = [];
			$pfx = rtrim($rr, '/') . '/';
			foreach ($rels as $rel) {
				if (!is_string($rel) || '' === $rel || '/' === $rel[0] || false !== strpos($rel, '..') || false !== strpos($rel, "\0")) {
					continue;
				}
				$fp = "$rr/$rel";
				if (is_file($fp) && !is_link($fp)) {
					$rp = realpath($fp);
					if (false !== $rp && 0 === strpos($rp, $pfx) && null !== ($h = self::hashFile($rel, $rp))) {
						$hs[$rel] = $h;
					}
				}
			}
			return ['core_version' => $cv, 'hashes' => $hs];
		}

		/**
		 * 2027-01-01
		 * @used-by scripts/Df/Apps/Magento/Php/DriftHashesProbe.php
		 * @param string[] $argv
		 */
		static function run(array $argv = []):void {
			$raw = base64_decode((string)($argv[1] ?? ''), true);
			$rels = false !== $raw ? json_decode($raw, true) : [];
			echo json_encode(self::probe((string)getcwd(), is_array($rels) ? $rels : []));
		}

		/**
		 * 2027-01-01
		 * @used-by self::probe()
		 */
		private static function hashFile(string $rel, string $abs):?string {
			$r = null;
			$raw = @file_get_contents($abs);
			if (false !== $raw) {
				$ext = strtolower(strrchr($rel, '.') ?: '');
				$isb = isset(self::BINS[$ext]) || false !== strpos(substr($raw, 0, 8192), "\0");
				$norm = $isb ? $raw : str_replace(["\r\n", "\r"], "\n", $raw);
				$r = hash('sha256', $norm);
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::resolveCoreVersion()
		 * @return mixed[]
		 */
		private static function readJson(string $path):array {
			$raw = is_file($path) ? @file_get_contents($path) : false;
			$d = false !== $raw ? @json_decode($raw, true) : null;
			return is_array($d) ? $d : [];
		}

		/**
		 * 2027-01-01
		 * @used-by self::probe()
		 */
		private static function resolveCoreVersion(string $rr):string {
			$l = self::readJson("$rr/composer.lock");
			$c = self::readJson("$rr/composer.json");
			$pkgs = [];
			foreach ($l['packages'] ?? [] as $p) {
				if (is_array($p)) {
					$n = strtolower((string)($p['name'] ?? ''));
					if ('' !== $n) {
						$pkgs[$n] = ltrim((string)($p['version'] ?? ''), 'v');
					}
				}
			}
			$cv = $pkgs['magento/product-community-edition'] ?? $pkgs['magento/product-enterprise-edition'] ?? $pkgs['magento/magento2-base'] ?? '';
			if ('' === $cv) {
				foreach (['magento/product-community-edition', 'magento/product-enterprise-edition', 'magento/magento2-base'] as $k) {
					if (!empty($c['require'][$k])) {
						$cv = ltrim((string)$c['require'][$k], '^~>=< v');
						break;
					}
				}
			}
			return $cv;
		}

		private const BINS = [
			'.avif' => 1, '.bmp' => 1, '.eot' => 1, '.gif' => 1, '.gz' => 1, '.ico' => 1, '.jpeg' => 1, '.jpg' => 1,
			'.otf' => 1, '.pdf' => 1, '.png' => 1, '.tar' => 1, '.ttf' => 1, '.webp' => 1, '.woff' => 1, '.woff2' => 1,
			'.zip' => 1
		];
	}
}
if ('' !== ($a0 = (string)($_SERVER['argv'][0] ?? '')) && false !== ($me = realpath(__FILE__)) && $me === realpath($a0)) {
	DriftHashesProbe::run($_SERVER['argv']);
}
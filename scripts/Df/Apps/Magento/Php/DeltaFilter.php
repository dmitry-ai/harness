<?php
# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Refactor snapshot sync PHP scripts into OOP command classes":
# https://github.com/dmitry-ai/harness/issues/1659
namespace Df\Harness\Magento\Php;
if (!class_exists(DeltaFilter::class, false)) {
	/**
	 * 2027-01-01
	 * "Refactor snapshot sync PHP scripts into OOP command classes":
	 * https://github.com/dmitry-ai/harness/issues/1659
	 * @used-by scripts/Df/Apps/Magento/Php/DeltaFilter.php
	 * @used-by scripts/Df/Apps/Magento/Sync/MagentoSnapshotReconciler.py
	 */
	final class DeltaFilter {
		/**
		 * 2027-01-01
		 * @used-by self::run()
		 */
		static function filter(string $baselineFile, string $stdinData):string {
			$b = self::loadBaseline($baselineFile);
			$out = '';
			foreach (explode("\0", $stdinData) as $p) {
				if ('' === $p) {
					continue;
				}
				$c = ltrim((string)preg_replace('#^\./#', '', $p), '/');
				if (!self::isUnchanged($p, $c, $b)) {
					$out .= $p . "\0";
				}
			}
			return $out;
		}

		/**
		 * 2027-01-01
		 * @used-by scripts/Df/Apps/Magento/Php/DeltaFilter.php
		 * @param string[] $argv
		 */
		static function run(array $argv = []):void {
			$in = stream_get_contents(STDIN);
			echo self::filter((string)($argv[1] ?? ''), false !== $in ? $in : '');
		}

		/**
		 * 2027-01-01
		 * @used-by self::filter()
		 * @param mixed[] $b
		 */
		private static function isUnchanged(string $p, string $c, array $b):bool {
			$r = false;
			if (0 === strpos($c, 'vendor/magento/') && isset($b[$c]) && is_file($p) && !is_link($p)) {
				$sz = @filesize($p);
				if (false !== $sz && (int)$b[$c][0] === (int)$sz) {
					$raw = @file_get_contents($p);
					if (false !== $raw) {
						$ext = strtolower(strrchr($c, '.') ?: '');
						$isb = isset(self::BINS[$ext]) || false !== strpos(substr($raw, 0, 8192), "\0");
						$norm = $isb ? $raw : str_replace(["\r\n", "\r"], "\n", $raw);
						$r = substr(hash('sha256', $norm), 0, 16) === $b[$c][1];
					}
				}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::filter()
		 * @return mixed[]
		 */
		private static function loadBaseline(string $file):array {
			$r = [];
			if ('' !== $file && is_file($file)) {
				$raw = @file_get_contents($file);
				$bin = false !== $raw ? base64_decode(trim($raw), true) : false;
				$gz = false !== $bin ? @gzdecode($bin) : false;
				$dec = false !== $gz ? json_decode($gz, true) : null;
				if (is_array($dec)) {
					$r = $dec;
				}
			}
			return $r;
		}

		private const BINS = [
			'.avif' => 1, '.bmp' => 1, '.eot' => 1, '.gif' => 1, '.gz' => 1, '.ico' => 1, '.jpeg' => 1, '.jpg' => 1,
			'.otf' => 1, '.pdf' => 1, '.png' => 1, '.tar' => 1, '.ttf' => 1, '.webp' => 1, '.woff' => 1, '.woff2' => 1,
			'.zip' => 1
		];
	}
}
if ('' !== ($a0 = (string)($_SERVER['argv'][0] ?? '')) && false !== ($me = realpath(__FILE__)) && $me === realpath($a0)) {
	DeltaFilter::run($_SERVER['argv']);
}
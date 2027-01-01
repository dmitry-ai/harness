<?php
# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Refactor prune_logs.php into LogPruner class": https://github.com/dmitry-ai/harness/issues/1660
namespace Df\Harness\Magento\Php;
if (!class_exists(LogPruner::class, false)) {
	/**
	 * 2027-01-01
	 * "Refactor prune_logs.php into LogPruner class": https://github.com/dmitry-ai/harness/issues/1660
	 * @used-by scripts/Df/Apps/Magento/Php/LogPruner.php
	 * @used-by scripts/Df/Apps/Magento/Sync/MagentoLogPruner.py
	 */
	final class LogPruner {
		/**
		 * 2027-01-01
		 * @used-by self::run()
		 * @param mixed[] $list
		 * @return array{deleted_files: string[], missing_files: string[], rejected_files: string[]}
		 */
		static function prune(string $rr, array $list):array {
			$pfx = rtrim($rr, '/') . '/';
			$allowed = [$pfx . 'var/log/mage2.pro/', $pfx . 'var/report/'];
			$del = [];
			$miss = [];
			$rej = [];
			foreach ($list as $rel) {
				if (!is_string($rel)) {
					$rej[] = (string)$rel;
					continue;
				}
				$status = self::pruneOne($rr, $rel, $allowed);
				if ('deleted' === $status) {
					$del[] = $rel;
				}
				elseif ('missing' === $status) {
					$miss[] = $rel;
				}
				else {
					$rej[] = $rel;
				}
			}
			return ['deleted_files' => $del, 'missing_files' => $miss, 'rejected_files' => $rej];
		}

		/**
		 * 2027-01-01
		 * @used-by scripts/Df/Apps/Magento/Php/LogPruner.php
		 * @param string[] $argv
		 */
		static function run(array $argv = []):void {
			$r = getcwd();
			$rr = false === $r ? false : realpath($r);
			$cf = isset($argv[2]) ? realpath($argv[2]) : false;
			if (false === $rr || false === $cf || ($rr !== $cf && 0 !== strpos($rr, rtrim($cf, '/') . '/'))) {
				self::fail('CONFINEMENT_FAILED');
			}
			if (!isset($argv[1])) {
				self::fail('MISSING_PAYLOAD');
			}
			$raw = base64_decode($argv[1], true);
			$list = false === $raw ? null : json_decode($raw, true);
			if (!is_array($list) || array_values($list) !== $list) {
				self::fail('INVALID_PAYLOAD');
			}
			echo json_encode(self::prune($rr, $list));
		}

		/**
		 * 2027-01-01
		 * @used-by self::run()
		 */
		private static function fail(string $msg):void {
			fwrite(STDERR, $msg); # ATOMICITY-OK: diagnostic write to process STDERR stream, not a stateful file
			exit(2);
		}

		/**
		 * 2027-01-01
		 * @used-by self::prune()
		 * @param string[] $allowed
		 */
		private static function pruneOne(string $rr, string $rel, array $allowed):string {
			$r = 'rejected';
			if (
				'' !== $rel && '/' !== $rel[0] && false === strpos($rel, '..') && false === strpos($rel, "\0")
				&& (0 === strpos($rel, 'var/log/mage2.pro/') || 0 === strpos($rel, 'var/report/'))
			) {
				$cur = rtrim($rr, '/');
				$sym = false;
				foreach (explode('/', $rel) as $seg) {
					if ('' === $seg || '.' === $seg || '..' === $seg) {
						$sym = true;
						break;
					}
					$cur .= '/' . $seg;
					if (is_link($cur)) {
						$sym = true;
						break;
					}
				}
				if (!$sym) {
					if (!file_exists($cur)) {
						$r = 'missing';
					}
					else {
						$rp = realpath($cur);
						if (false === $rp || $rp !== $cur || (0 !== strpos($rp, $allowed[0]) && 0 !== strpos($rp, $allowed[1])) || !is_file($rp)) {
							$r = 'rejected';
						}
						elseif (@unlink($rp)) {
							$r = 'deleted';
						}
					}
				}
			}
			return $r;
		}
	}
}
if ('' !== ($a0 = (string)($_SERVER['argv'][0] ?? '')) && false !== ($me = realpath(__FILE__)) && $me === realpath($a0)) {
	LogPruner::run($_SERVER['argv']);
}
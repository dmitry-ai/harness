<?php
# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Refactor snapshot sync PHP scripts into OOP command classes":
# https://github.com/dmitry-ai/harness/issues/1659
namespace Df\Harness\Magento\Php;
use FilesystemIterator;
use RecursiveCallbackFilterIterator;
use RecursiveDirectoryIterator;
use RecursiveIteratorIterator;
if (!class_exists(RemoteStoreInspector::class, false)) {
	/**
	 * 2027-01-01
	 * "Refactor snapshot sync PHP scripts into OOP command classes":
	 * https://github.com/dmitry-ai/harness/issues/1659
	 * @used-by scripts/Df/Apps/Magento/Php/RemoteStoreInspector.php
	 * @used-by scripts/Df/Apps/Magento/Sync/MagentoSnapshotReconciler.py
	 */
	final class RemoteStoreInspector {
		/**
		 * 2027-01-01
		 * @used-by self::run()
		 * @param string[] $deniedDirs
		 * @return mixed[]
		 */
		static function inspect(string $rootDir, int $maxFileBytes, array $deniedDirs):array {
			$rr = realpath($rootDir) ?: $rootDir;
			$cv = self::resolveCoreVersion($rr);
			[$top, $junk] = self::scanTopLevel($rr);
			$sec = [];
			foreach (['app/etc/env.php', 'auth.json', '.env'] as $sp) {
				if (is_file("$rr/$sp")) {
					$sec[] = $sp;
				}
			}
			[$estF, $estB, $big] = self::scanAllowlist($rr, $maxFileBytes, $deniedDirs);
			return [
				'core_version' => $cv
				,'estimated_allowlist_bytes' => $estB
				,'estimated_allowlist_files' => $estF
				,'junk_hits' => $junk
				,'large_files' => $big
				,'secret_hits' => $sec
				,'top_level' => $top
			];
		}

		/**
		 * 2027-01-01
		 * @used-by scripts/Df/Apps/Magento/Php/RemoteStoreInspector.php
		 * @param string[] $argv
		 */
		static function run(array $argv = []):void {
			$maxF = (int)($argv[1] ?? 10485760);
			$dec = json_decode((string)($argv[2] ?? '[]'), true);
			$dd = is_array($dec) && $dec ? $dec : ['.git', '.idea', 'node_modules', 'bin'];
			echo json_encode(self::inspect((string)getcwd(), $maxF, $dd));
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
		 * @used-by self::inspect()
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

		/**
		 * 2027-01-01
		 * @used-by self::inspect()
		 * @param string[] $dd
		 * @return array{0: int, 1: int, 2: mixed[]}
		 */
		private static function scanAllowlist(string $rr, int $maxF, array $dd):array {
			$estF = 0;
			$estB = 0;
			$big = [];
			$rd = @stat($rr);
			$dev = $rd ? $rd['dev'] : null;
			foreach (['app', 'bin', 'lib', 'phpserver', 'setup', 'vendor', 'pub/errors'] as $ar) {
				$ap = "$rr/$ar";
				if (!is_dir($ap) || is_link($ap)) {
					continue;
				}
				$it = new RecursiveIteratorIterator(new RecursiveCallbackFilterIterator(
					new RecursiveDirectoryIterator($ap, FilesystemIterator::SKIP_DOTS)
					,function($cur) use($dev, $dd):bool {
						$ok = !$cur->isLink();
						if ($ok && $cur->isDir()) {
							$nm = strtolower($cur->getFilename());
							$st = in_array($nm, $dd, true) ? false : @stat($cur->getPathname());
							$ok = !in_array($nm, $dd, true) && (null === $dev || !$st || $st['dev'] === $dev);
						}
						return $ok;
					}
				));
				foreach ($it as $fi) {
					if (!$fi->isFile()) {
						continue;
					}
					$estF++;
					$sz = (int)$fi->getSize();
					$estB += $sz;
					if (0 < $maxF && $sz > $maxF && 50 > count($big)) {
						$big[] = ['bytes' => $sz, 'path' => ltrim(substr($fi->getPathname(), strlen($rr)), '/')];
					}
				}
			}
			return [$estF, $estB, $big];
		}

		/**
		 * 2027-01-01
		 * @used-by self::inspect()
		 * @return array{0: mixed[], 1: string[]}
		 */
		private static function scanTopLevel(string $rr):array {
			$top = [];
			$junk = [];
			foreach (@scandir($rr) ?: [] as $e) {
				if ('.' === $e || '..' === $e) {
					continue;
				}
				$fp = "$rr/$e";
				$isd = is_dir($fp) && !is_link($fp);
				$sz = $isd ? 0 : (int)(@filesize($fp) ?: 0);
				$top[] = ['bytes' => $sz, 'name' => $e, 'type' => $isd ? 'dir' : (is_link($fp) ? 'link' : 'file')];
				$el = strtolower($e);
				if (!$isd) {
					foreach (self::JUNK_SUFFIXES as $sf) {
						if (substr($el, -strlen($sf)) === $sf) {
							$junk[] = $e;
							break;
						}
					}
				}
			}
			return [$top, $junk];
		}

		private const JUNK_SUFFIXES = [
			'.7z', '.bak', '.backup', '.dmp', '.dump', '.log', '.old', '.orig',
			'.rar', '.sql', '.sql.gz', '.tar', '.tar.gz', '.tgz', '.zip'
		];
	}
}
if ('' !== ($a0 = (string)($_SERVER['argv'][0] ?? '')) && false !== ($me = realpath(__FILE__)) && $me === realpath($a0)) {
	RemoteStoreInspector::run($_SERVER['argv']);
}
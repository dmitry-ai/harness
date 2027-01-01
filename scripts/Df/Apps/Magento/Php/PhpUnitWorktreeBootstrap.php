<?php
# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Add Composer worktree bootstrap and import pre-warming to PhpUnitDurationGate":
# https://github.com/dmitry-ai/harness/issues/1421
# 2027-01-01
# "Refactor phpunit_worktree_bootstrap.php into PhpUnitWorktreeBootstrap class":
# https://github.com/dmitry-ai/harness/issues/1654
namespace Df\Harness\PhpUnit;
use Composer\Autoload\ClassLoader;
use FilesystemIterator;
use RecursiveDirectoryIterator;
use RecursiveIteratorIterator;
use Throwable as Th;
if (!class_exists(PhpUnitWorktreeBootstrap::class, false)) {
	/**
	 * 2027-01-01
	 * "Refactor phpunit_worktree_bootstrap.php into PhpUnitWorktreeBootstrap class":
	 * https://github.com/dmitry-ai/harness/issues/1654
	 * @used-by scripts/Df/Apps/Magento/Php/Test/PhpUnitBootstrap.php
	 * @used-by scripts/Df/Apps/Magento/Verify/PhpUnitDurationGate.py
	 * @used-by scripts/Df/Apps/Magento/Verify/PhpUnitWorktreeBootstrap.py
	 */
	final class PhpUnitWorktreeBootstrap {
		/**
		 * 2026-12-31
		 * "Support root Magento worktree autoloading in phpunit_worktree_bootstrap.php":
		 * https://github.com/dmitry-ai/harness/issues/1478
		 * 2027-01-01
		 * "Refactor phpunit_worktree_bootstrap.php into PhpUnitWorktreeBootstrap class":
		 * https://github.com/dmitry-ai/harness/issues/1654
		 * @used-by self::bootstrap()
		 * @used-by \Df\Harness\PhpUnit\Test\PhpUnitBootstrap::t02()
		 * @param mixed $loader
		 * @param mixed[] $mf
		 */
		static function applyOverride($loader, array $mf, string $wtRoot, string $pkg):void {
			$wtLoader = new ClassLoader();
			$needle = '' !== $pkg ? "/vendor/{$pkg}/" : '';
			$isCl = $loader instanceof ClassLoader;
			$ex4 = $isCl ? $loader->getPrefixesPsr4() : [];
			foreach (self::collectAutoloadPaths($mf, $wtRoot, 'psr-4') as $prefix => $rawAbs) {
				$abs = array_values(array_unique($rawAbs));
				$wtLoader->addPsr4($prefix, $abs, true);
				if ($isCl) {
					$loader->setPsr4($prefix, array_merge($abs, self::filterOutPackageDirs((array)($ex4[$prefix] ?? []), $needle)));
				}
			}
			$ex0 = $isCl ? $loader->getPrefixes() : [];
			foreach (self::collectAutoloadPaths($mf, $wtRoot, 'psr-0') as $prefix => $rawAbs) {
				$abs = array_values(array_unique($rawAbs));
				$wtLoader->add($prefix, $abs, true);
				if ($isCl) {
					$cur = '' === $prefix ? $loader->getFallbackDirs() : (array)($ex0[$prefix] ?? []);
					$loader->set($prefix, array_merge($abs, self::filterOutPackageDirs($cur, $needle)));
				}
			}
			$wtLoader->register(true);
			foreach (array_merge((array)($mf['autoload']['files'] ?? []), (array)($mf['autoload-dev']['files'] ?? [])) as $rel) {
				$relNorm = ltrim(str_replace('\\', '/', (string)$rel), '/');
				if ('app/etc/noncomposercomponentregistration.php' !== strtolower($relNorm) && is_file($f = "{$wtRoot}/{$relNorm}")) {
					require_once $f;
				}
			}
		}

		/**
		 * 2027-01-01
		 * "Refactor phpunit_worktree_bootstrap.php into PhpUnitWorktreeBootstrap class":
		 * https://github.com/dmitry-ai/harness/issues/1654
		 * @used-by scripts/Df/Apps/Magento/Php/PhpUnitWorktreeBootstrap.php
		 */
		static function bootstrap():void {
			if (!defined('DF_PHPUNIT_WORKTREE_BOOTSTRAPPED')) {
				define('DF_PHPUNIT_WORKTREE_BOOTSTRAPPED', true);
				$mRoot = rtrim((string)getenv('DF_PHPUNIT_MAGENTO_ROOT'), '/\\');
				$wtRoot = rtrim((string)getenv('DF_PHPUNIT_WORKTREE_ROOT'), '/\\');
				$target = (string)getenv('DF_PHPUNIT_TARGET_FILE');
				$mf = ('' !== $wtRoot && is_file("{$wtRoot}/composer.json"))
					? json_decode((string)file_get_contents("{$wtRoot}/composer.json"), true)
					: null
				;
				$pkgEnv = strtolower(trim((string)getenv('DF_PHPUNIT_PACKAGE_NAME')));
				$pkg = '' !== $pkgEnv ? $pkgEnv : (is_array($mf) ? strtolower(trim((string)($mf['name'] ?? ''))) : '');
				$vendorPkg = ('' !== $mRoot && '' !== $pkg) ? "{$mRoot}/vendor/{$pkg}" : '';
				$override = '' !== $wtRoot
					&& is_array($mf)
					&& ('' === $vendorPkg || self::normPath((string)(realpath($wtRoot) ?: $wtRoot)) !== self::normPath((string)(realpath($vendorPkg) ?: $vendorPkg)))
				;
				if ($override && '' !== $mRoot) {self::markAutoloadFiles($mRoot, $pkg);}
				# 2026-12-31
				# "Define BP constant in phpunit_worktree_bootstrap.php":
				# https://github.com/dmitry-ai/harness/issues/1477
				# @used-by scripts/Df/Apps/Magento/Php/Test/PhpUnitBootstrap.php
				if ('' !== $mRoot && !defined('BP')) {define('BP', $mRoot);}
				$loader = ('' !== $mRoot && is_file("{$mRoot}/vendor/autoload.php")) ? (require "{$mRoot}/vendor/autoload.php") : null;
				if ($override) {self::applyOverride($loader, $mf, $wtRoot, $pkg);}
				if ('' !== $target) {self::prewarm($target);}
			}
		}

		/**
		 * 2027-01-01
		 * "Refactor phpunit_worktree_bootstrap.php into PhpUnitWorktreeBootstrap class":
		 * https://github.com/dmitry-ai/harness/issues/1654
		 * @used-by \Df\Harness\PhpUnit\Test\PhpUnitBootstrap::t02()
		 * @used-by scripts/Df/Apps/Magento/Php/PhpUnitWorktreeBootstrap.php
		 */
		static function shiftCliTarget(string $entryFile):?string {
			$r = null;
			$a0 = (string)($_SERVER['argv'][0] ?? '');
			if (
				isset($_SERVER['argv'][1])
				&& '' !== $a0
				&& false !== ($me = realpath($entryFile))
				&& $me === realpath($a0)
			) {
				array_shift($_SERVER['argv']);
				$_SERVER['argc'] = count($_SERVER['argv']);
				$GLOBALS['argv'] = $_SERVER['argv'];
				$GLOBALS['argc'] = $_SERVER['argc'];
				$r = (string)$_SERVER['argv'][0];
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::applyOverride()
		 * @param mixed[] $mf
		 * @return array<string, string[]>
		 */
		private static function collectAutoloadPaths(array $mf, string $wtRoot, string $kind):array {
			$r = [];
			foreach ([$mf['autoload'][$kind] ?? [], $mf['autoload-dev'][$kind] ?? []] as $map) {
				if (is_array($map)) {
					foreach ($map as $prefix => $rels) {
						foreach ((array)$rels as $rel) {
							$relTrim = trim((string)$rel, '/\\');
							$r[(string)$prefix][] = '' === $relTrim ? $wtRoot : "{$wtRoot}/{$relTrim}";
						}
					}
				}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::prewarm()
		 * @return string[]
		 */
		private static function collectImports(string $file):array {
			$r = [];
			$tokens = token_get_all((string)file_get_contents($file));
			$count = count($tokens);
			$depth = 0;
			$declDepths = [];
			$pendingDecl = false;
			$prevSig = null;
			$declIds = defined('T_ENUM') ? [T_CLASS, T_INTERFACE, T_TRAIT, T_ENUM] : [T_CLASS, T_INTERFACE, T_TRAIT];
			for ($i = 0; $i < $count; $i++) {
				$tk = $tokens[$i];
				if (is_array($tk) && in_array($tk[0], [T_WHITESPACE, T_COMMENT, T_DOC_COMMENT], true)) {continue;}
				if ('{' === $tk || (is_array($tk) && in_array($tk[0], [T_CURLY_OPEN, T_DOLLAR_OPEN_CURLY_BRACES], true))) {
					$depth++;
					if ($pendingDecl) {
						$declDepths[] = $depth;
						$pendingDecl = false;
					}
					$prevSig = '{';
					continue;
				}
				if ('}' === $tk) {
					if (!empty($declDepths) && end($declDepths) === $depth) {array_pop($declDepths);}
					$depth = max(0, $depth - 1);
					$prevSig = '}';
					continue;
				}
				if (is_array($tk) && in_array($tk[0], $declIds, true) && T_DOUBLE_COLON !== $prevSig) {
					$pendingDecl = true;
					$prevSig = $tk[0];
					continue;
				}
				if (is_array($tk) && T_USE === $tk[0] && empty($declDepths)) {
					$i = self::parseUseClause($tokens, $i + 1, $r);
					$prevSig = $i < $count && ';' === $tokens[$i] ? ';' : T_USE;
					continue;
				}
				$prevSig = is_array($tk) ? $tk[0] : $tk;
			}
			return array_values(array_unique($r));
		}

		/**
		 * 2027-01-01
		 * @used-by self::applyOverride()
		 * @param string[] $dirs
		 * @return string[]
		 */
		private static function filterOutPackageDirs(array $dirs, string $needle):array {return
			'' === $needle ? $dirs : array_values(array_filter($dirs, static function($d) use($needle):bool {return
				false === strpos(self::normPath((string)$d) . '/', $needle)
			;}))
		;}

		/**
		 * 2027-01-01
		 * @used-by self::bootstrap()
		 */
		private static function markAutoloadFiles(string $mRoot, string $pkg):void {
			$af = "{$mRoot}/vendor/composer/autoload_files.php";
			if ('' !== $pkg && is_file($af)) {
				$needle = "/vendor/{$pkg}/";
				foreach ((array)(require $af) as $hash => $path) {
					if (false !== strpos(self::normPath((string)$path), $needle)) {
						$GLOBALS['__composer_autoload_files'][$hash] = true;
					}
				}
			}
		}

		/**
		 * 2027-01-01
		 * @used-by self::bootstrap()
		 * @used-by self::filterOutPackageDirs()
		 * @used-by self::markAutoloadFiles()
		 */
		private static function normPath(string $p):string {return strtolower(str_replace('\\', '/', rtrim($p, '/\\')));}

		/**
		 * 2027-01-01
		 * @used-by self::collectImports()
		 * @param mixed[] $tokens
		 * @param string[] $out
		 */
		private static function parseUseClause(array $tokens, int $start, array &$out):int {
			$count = count($tokens);
			$j = $start;
			while ($j < $count && is_array($tokens[$j]) && in_array($tokens[$j][0], [T_WHITESPACE, T_COMMENT, T_DOC_COMMENT], true)) {
				$j++;
			}
			if ($j >= $count || '(' === $tokens[$j]) {
				$r = $start - 1;
			}
			elseif (is_array($tokens[$j]) && in_array($tokens[$j][0], [T_FUNCTION, T_CONST], true)) {
				while ($j < $count && ';' !== $tokens[$j]) {$j++;}
				$r = $j;
			}
			else {
				$base = '';
				$inGroup = false;
				$cur = '';
				$skipAlias = false;
				$skipItem = false;
				while ($j < $count && ';' !== $tokens[$j]) {
					$utk = $tokens[$j];
					if ('{' === $utk) {
						$base = trim($cur, '\\') . '\\';
						$cur = '';
						$inGroup = true;
						$skipAlias = false;
						$skipItem = false;
					}
					elseif ('}' === $utk || ',' === $utk) {
						if (!$skipItem && '' !== trim($cur, '\\')) {$out[] = $base . trim($cur, '\\');}
						$cur = '';
						$skipAlias = false;
						$skipItem = false;
						if ('}' === $utk) {$inGroup = false;}
					}
					elseif (is_array($utk) && T_AS === $utk[0]) {
						$skipAlias = true;
					}
					elseif (is_array($utk) && in_array($utk[0], [T_FUNCTION, T_CONST], true)) {
						$skipItem = true;
					}
					elseif (!$skipAlias && !$skipItem && is_array($utk) && in_array($utk[0], [T_STRING, T_NS_SEPARATOR, T_NAME_QUALIFIED, T_NAME_FULLY_QUALIFIED], true)) {
						$cur .= $utk[1];
					}
					$j++;
				}
				if (!$inGroup && !$skipItem && '' !== trim($cur, '\\')) {$out[] = $base . trim($cur, '\\');}
				$r = $j;
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::bootstrap()
		 */
		private static function prewarm(string $target):void {
			$files = [];
			if (is_file($target) && 'php' === strtolower(pathinfo($target, PATHINFO_EXTENSION))) {
				$files[] = $target;
			}
			elseif (is_dir($target)) {
				$it = new RecursiveIteratorIterator(new RecursiveDirectoryIterator($target, FilesystemIterator::SKIP_DOTS));
				foreach ($it as $fi) {
					if ($fi->isFile() && 'php' === strtolower($fi->getExtension())) {$files[] = $fi->getPathname();}
				}
			}
			foreach ($files as $f) {
				foreach (self::collectImports($f) as $fqn) {
					$cls = ltrim($fqn, '\\');
					if ('' !== $cls && !class_exists($cls, false) && !interface_exists($cls, false) && !trait_exists($cls, false) && (!function_exists('enum_exists') || !enum_exists($cls, false))) {
						try {class_exists($cls, true);}
						catch (Th $e) {}
					}
				}
			}
		}
	}
}
PhpUnitWorktreeBootstrap::bootstrap();
if (null !== ($bin = PhpUnitWorktreeBootstrap::shiftCliTarget(__FILE__))) {
	$argv = $_SERVER['argv'];
	$argc = $_SERVER['argc'];
	require $bin;
}
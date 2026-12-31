<?php
# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Add Composer worktree bootstrap and import pre-warming to PhpUnitDurationGate":
# https://github.com/dmitry-ai/harness/issues/1421
if (!function_exists('df_phpunit_apply_override')) {
	/**
	 * 2026-12-31
	 * "Support root Magento worktree autoloading in phpunit_worktree_bootstrap.php":
	 * https://github.com/dmitry-ai/harness/issues/1478
	 * @used-by \Df\Harness\PhpUnit\Test\PhpUnitBootstrap::t02()
	 * @used-by scripts/Df/Apps/Magento/Php/phpunit_worktree_bootstrap.php
	 * @param mixed $loader
	 * @param mixed[] $mf
	 */
	function df_phpunit_apply_override($loader, array $mf, string $wtRoot, string $pkg):void {
		$norm = static function(string $p):string {return strtolower(str_replace('\\', '/', rtrim($p, '/\\')));};
		$collect = static function(string $kind) use($mf, $wtRoot):array {
			$r = [];
			foreach ([$mf['autoload'][$kind] ?? [], $mf['autoload-dev'][$kind] ?? []] as $map) {
				if (is_array($map)) {
					foreach ($map as $prefix => $rels) {
						foreach ((array)$rels as $rel) {
							$relTrim = trim((string)$rel, '/\\');
							$r[(string)$prefix][] = '' === $relTrim ? $wtRoot : "$wtRoot/$relTrim";
						}
					}
				}
			}
			return $r;
		};
		$wtLoader = new \Composer\Autoload\ClassLoader();
		$needle = '' !== $pkg ? "/vendor/$pkg/" : '';
		$isCl = $loader instanceof \Composer\Autoload\ClassLoader;
		$keep = static function(array $dirs) use($needle, $norm):array {return
			'' === $needle ? $dirs : array_values(array_filter($dirs, static function($d) use($needle, $norm):bool {return
				false === strpos($norm((string)$d) . '/', $needle)
			;}))
		;};
		$ex4 = $isCl ? $loader->getPrefixesPsr4() : [];
		foreach ($collect('psr-4') as $prefix => $rawAbs) {
			$abs = array_values(array_unique($rawAbs));
			$wtLoader->addPsr4($prefix, $abs, true);
			if ($isCl) {
				$loader->setPsr4($prefix, array_merge($abs, $keep((array)($ex4[$prefix] ?? []))));
			}
		}
		$ex0 = $isCl ? $loader->getPrefixes() : [];
		foreach ($collect('psr-0') as $prefix => $rawAbs) {
			$abs = array_values(array_unique($rawAbs));
			$wtLoader->add($prefix, $abs, true);
			if ($isCl) {
				$cur = '' === $prefix ? $loader->getFallbackDirs() : (array)($ex0[$prefix] ?? []);
				$loader->set($prefix, array_merge($abs, $keep($cur)));
			}
		}
		$wtLoader->register(true);
		foreach (array_merge((array)($mf['autoload']['files'] ?? []), (array)($mf['autoload-dev']['files'] ?? [])) as $rel) {
			$relNorm = ltrim(str_replace('\\', '/', (string)$rel), '/');
			if ('app/etc/noncomposercomponentregistration.php' !== strtolower($relNorm) && is_file($f = "$wtRoot/$relNorm")) {
				require_once $f;
			}
		}
	}
}
(static function():void {
	if (!defined('DF_PHPUNIT_WORKTREE_BOOTSTRAPPED')) {
		define('DF_PHPUNIT_WORKTREE_BOOTSTRAPPED', true);
		$norm = static function(string $p):string {return strtolower(str_replace('\\', '/', rtrim($p, '/\\')));};
		$markAutoloadFiles = static function(string $mRoot, string $pkg, callable $norm):void {
			$af = "$mRoot/vendor/composer/autoload_files.php";
			if ('' !== $pkg && is_file($af)) {
				$needle = "/vendor/$pkg/";
				foreach ((array)(require $af) as $hash => $path) {
					if (false !== strpos($norm((string)$path), $needle)) {
						$GLOBALS['__composer_autoload_files'][$hash] = true;
					}
				}
			}
		};
		$collectImports = static function(string $file):array {
			$r = [];
			$tokens = token_get_all((string)file_get_contents($file));
			$count = count($tokens);
			$depth = 0;
			$declDepths = [];
			$pendingDecl = false;
			$prevSig = null;
			$declIds = [T_CLASS, T_INTERFACE, T_TRAIT];
			if (defined('T_ENUM')) {
				$declIds[] = T_ENUM;
			}
			for ($i = 0; $i < $count; $i++) {
				$tk = $tokens[$i];
				if (is_array($tk) && in_array($tk[0], [T_WHITESPACE, T_COMMENT, T_DOC_COMMENT], true)) {
					continue;
				}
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
					if (!empty($declDepths) && end($declDepths) === $depth) {
						array_pop($declDepths);
					}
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
					$j = $i + 1;
					while ($j < $count && is_array($tokens[$j]) && in_array($tokens[$j][0], [T_WHITESPACE, T_COMMENT, T_DOC_COMMENT], true)) {
						$j++;
					}
					if ($j >= $count || '(' === $tokens[$j]) {
						$prevSig = T_USE;
						continue;
					}
					if (is_array($tokens[$j]) && in_array($tokens[$j][0], [T_FUNCTION, T_CONST], true)) {
						while ($j < $count && ';' !== $tokens[$j]) {
							$j++;
						}
						$i = $j;
						$prevSig = ';';
						continue;
					}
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
							if (!$skipItem && '' !== trim($cur, '\\')) {
								$r[] = $base . trim($cur, '\\');
							}
							$cur = '';
							$skipAlias = false;
							$skipItem = false;
							if ('}' === $utk) {
								$inGroup = false;
							}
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
					if (!$inGroup && !$skipItem && '' !== trim($cur, '\\')) {
						$r[] = $base . trim($cur, '\\');
					}
					$i = $j;
					$prevSig = ';';
					continue;
				}
				$prevSig = is_array($tk) ? $tk[0] : $tk;
			}
			return array_values(array_unique($r));
		};
		$prewarm = static function(string $target, callable $collect):void {
			$files = [];
			if (is_file($target) && 'php' === strtolower(pathinfo($target, PATHINFO_EXTENSION))) {
				$files[] = $target;
			}
			elseif (is_dir($target)) {
				$it = new \RecursiveIteratorIterator(new \RecursiveDirectoryIterator($target, \FilesystemIterator::SKIP_DOTS));
				foreach ($it as $fi) {
					if ($fi->isFile() && 'php' === strtolower($fi->getExtension())) {
						$files[] = $fi->getPathname();
					}
				}
			}
			foreach ($files as $f) {
				foreach ($collect($f) as $fqn) {
					$cls = ltrim($fqn, '\\');
					if ('' !== $cls && !class_exists($cls, false) && !interface_exists($cls, false) && !trait_exists($cls, false) && (!function_exists('enum_exists') || !enum_exists($cls, false))) {
						try {
							class_exists($cls, true);
						}
						catch (\Throwable $e) {
						}
					}
				}
			}
		};
		$mRoot = rtrim((string)getenv('DF_PHPUNIT_MAGENTO_ROOT'), '/\\');
		$wtRoot = rtrim((string)getenv('DF_PHPUNIT_WORKTREE_ROOT'), '/\\');
		$target = (string)getenv('DF_PHPUNIT_TARGET_FILE');
		$mf = ('' !== $wtRoot && is_file("$wtRoot/composer.json")) ? json_decode((string)file_get_contents("$wtRoot/composer.json"), true) : null;
		$pkgEnv = strtolower(trim((string)getenv('DF_PHPUNIT_PACKAGE_NAME')));
		$pkg = '' !== $pkgEnv ? $pkgEnv : (is_array($mf) ? strtolower(trim((string)($mf['name'] ?? ''))) : '');
		$vendorPkg = ('' !== $mRoot && '' !== $pkg) ? "$mRoot/vendor/$pkg" : '';
		$override = '' !== $wtRoot && is_array($mf) && ('' === $vendorPkg || $norm((string)(realpath($wtRoot) ?: $wtRoot)) !== $norm((string)(realpath($vendorPkg) ?: $vendorPkg)));
		if ($override && '' !== $mRoot) {
			$markAutoloadFiles($mRoot, $pkg, $norm);
		}
		# 2026-12-31
		# "Define BP constant in phpunit_worktree_bootstrap.php":
		# https://github.com/dmitry-ai/harness/issues/1477
		# @used-by scripts/Df/Apps/Magento/Php/Test/PhpUnitBootstrap.php
		if ('' !== $mRoot && !defined('BP')) {
			define('BP', $mRoot);
		}
		$loader = ('' !== $mRoot && is_file("$mRoot/vendor/autoload.php")) ? (require "$mRoot/vendor/autoload.php") : null;
		# 2026-12-31
		# "Support root Magento worktree autoloading in phpunit_worktree_bootstrap.php":
		# https://github.com/dmitry-ai/harness/issues/1478
		if ($override) {
			df_phpunit_apply_override($loader, $mf, $wtRoot, $pkg);
		}
		if ('' !== $target) {
			$prewarm($target, $collectImports);
		}
	}
})();
if (isset($_SERVER['argv'][1]) && realpath(__FILE__) === realpath((string)$_SERVER['argv'][0])) {
	array_shift($_SERVER['argv']);
	$_SERVER['argc'] = count($_SERVER['argv']);
	$argv = $_SERVER['argv'];
	$argc = $_SERVER['argc'];
	require $_SERVER['argv'][0];
}
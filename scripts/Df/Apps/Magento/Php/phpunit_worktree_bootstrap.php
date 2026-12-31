<?php
# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Add Composer worktree bootstrap and import pre-warming to PhpUnitDurationGate":
# https://github.com/dmitry-ai/harness/issues/1421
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
		$registerPsr4 = static function($loader, array $ctx, callable $norm):void {
			$mf = $ctx['mf'];
			$wtRoot = $ctx['wtRoot'];
			$pkg = $ctx['pkg'];
			$byPrefix = [];
			foreach ([$mf['autoload']['psr-4'] ?? [], $mf['autoload-dev']['psr-4'] ?? []] as $map) {
				if (is_array($map)) {
					foreach ($map as $prefix => $rels) {
						$pKey = (string)$prefix;
						foreach ((array)$rels as $rel) {
							$relTrim = ltrim((string)$rel, '/\\');
							$byPrefix[$pKey][] = '' === $relTrim ? $wtRoot : "$wtRoot/$relTrim";
						}
					}
				}
			}
			$wtLoader = new \Composer\Autoload\ClassLoader();
			$needle = '' !== $pkg ? "/vendor/$pkg/" : '';
			$existing = ($loader instanceof \Composer\Autoload\ClassLoader) ? $loader->getPrefixesPsr4() : [];
			foreach ($byPrefix as $prefix => $rawAbs) {
				$abs = array_values(array_unique($rawAbs));
				$wtLoader->addPsr4($prefix, $abs, true);
				if ($loader instanceof \Composer\Autoload\ClassLoader) {
					$kept = [];
					foreach ((array)($existing[$prefix] ?? []) as $dir) {
						if ('' === $needle || false === strpos($norm((string)$dir) . '/', $needle)) {
							$kept[] = $dir;
						}
					}
					$loader->setPsr4($prefix, array_merge($abs, $kept));
				}
			}
			$wtLoader->register(true);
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
		if ($override) {
			$registerPsr4($loader, ['mf' => $mf, 'pkg' => $pkg, 'wtRoot' => $wtRoot], $norm);
			foreach (array_merge((array)($mf['autoload']['files'] ?? []), (array)($mf['autoload-dev']['files'] ?? [])) as $rel) {
				$f = "$wtRoot/" . ltrim((string)$rel, '/\\');
				if (is_file($f)) {
					require_once $f;
				}
			}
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
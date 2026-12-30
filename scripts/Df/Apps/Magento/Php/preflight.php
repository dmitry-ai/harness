<?php
# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Extract MagentoDbPrivilegePreflight remote PHP blob into preflight.php":
# https://github.com/dmitry-ai/harness/issues/1368
$r = getcwd();
$l = @json_decode(@file_get_contents("$r/composer.lock"), true) ?: [];
$c = @json_decode(@file_get_contents("$r/composer.json"), true) ?: [];
$pkgs = [];
foreach ($l['packages'] ?? [] as $p) {
	$n = strtolower($p['name'] ?? '');
	$v = ltrim($p['version'] ?? '', 'v');
	$mods = [];
	$pd = "$r/vendor/$n";
	if (is_dir($pd)) {
		$it = new RecursiveIteratorIterator(new RecursiveDirectoryIterator($pd, FilesystemIterator::SKIP_DOTS));
		foreach ($it as $fi) {
			if ($fi->isFile() && 'module.xml' === $fi->getFilename() && 'etc' === basename($fi->getPath())) {
				$mxml = @file_get_contents($fi->getPathname());
				if ($mxml && preg_match('/<module\b[^>]*\bname=["\']([^"\']+)["\']/', $mxml, $mm)) {
					$mods[] = $mm[1];
				}
			}
		}
	}
	$mods = array_values(array_unique($mods));
	sort($mods);
	$pkgs[$n] = ['version' => $v, 'composer_json' => @json_decode(@file_get_contents("$pd/composer.json"), true) ?: [], 'modules' => $mods];
}
$cv = $pkgs['magento/product-community-edition']['version'] ?? $pkgs['magento/product-enterprise-edition']['version'] ?? $pkgs['magento/magento2-base']['version'] ?? '';
if (!$cv) {
	foreach (['magento/product-community-edition', 'magento/product-enterprise-edition', 'magento/magento2-base'] as $k) {
		if (!empty($c['require'][$k])) {
			$cv = ltrim((string)$c['require'][$k], '^~>=< v');
			break;
		}
	}
}
$cm = is_file("$r/vendor/composer/autoload_classmap.php") ? (array)@include "$r/vendor/composer/autoload_classmap.php" : [];
$cmf = [];
$rp = $r . '/';
foreach ($cm as $fp) {
	if (is_string($fp) && 0 === strpos($fp, $rp)) {
		$cmf[] = substr($fp, strlen($rp));
	}
}
$fs = [];
foreach (json_decode(base64_decode($argv[1]), true) ?: [] as $rel) {
	$fp = "$r/$rel";
	if (is_file($fp)) {
		$fs[$rel] = base64_encode(file_get_contents($fp));
	}
}
$tr = [];
$sc = [];
$st = [];
$al = [];
$dbe = '';
$dn = '';
$gr = [];
$tmpOk = false;
$tmpErr = '';
$skipDb = !empty($argv[2]) && '1' === $argv[2];
$dv = 'setup/src/Magento/Setup/Validator/DbValidator.php';
if (!$skipDb && !isset($fs[$dv]) && is_file("$r/$dv") && false !== ($dvb = @file_get_contents("$r/$dv"))) {
	$fs[$dv] = base64_encode($dvb);
}
$env = is_file("$r/app/etc/env.php") ? @include "$r/app/etc/env.php" : null;
$db = is_array($env) ? ($env['db']['connection']['default'] ?? null) : null;
if (!$skipDb && is_array($db)) {
	try {
		$pfx = $env['db']['table_prefix'] ?? '';
		$h = trim((string)($db['host'] ?? '127.0.0.1'));
		$dn = (string)($db['dbname'] ?? '');
		if (!empty($db['unix_socket'])) {
			$dsn = 'mysql:unix_socket=' . $db['unix_socket'] . ';dbname=' . $dn;
		}
		elseif (0 === strpos($h, '/')) {
			$dsn = 'mysql:unix_socket=' . $h . ';dbname=' . $dn;
		}
		elseif (false !== strrpos($h, ':') && ctype_digit(substr($h, strrpos($h, ':') + 1))) {
			$dsn = 'mysql:host=' . trim(substr($h, 0, strrpos($h, ':')), '[]') . ';port=' . substr($h, strrpos($h, ':') + 1) . ';dbname=' . $dn;
		}
		else {
			$dsn = 'mysql:host=' . $h . ';dbname=' . $dn;
		}
		$pdo = new PDO($dsn, (string)($db['username'] ?? ''), (string)($db['password'] ?? ''), [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
		$tr = $pdo->query("SELECT theme_id,parent_id,theme_path AS code,area FROM {$pfx}theme")->fetchAll(PDO::FETCH_ASSOC) ?: [];
		$sc = $pdo->query("SELECT scope,scope_id,path,value FROM {$pfx}core_config_data WHERE path IN ('design/theme/theme_id','general/locale/code','dev/js/minify_files','dev/css/minify_files','dev/static/sign')")->fetchAll(PDO::FETCH_ASSOC) ?: [];
		$st = $pdo->query("SELECT store_id,website_id,is_active FROM {$pfx}store")->fetchAll(PDO::FETCH_ASSOC) ?: [];
		$al = $pdo->query("SELECT DISTINCT interface_locale FROM {$pfx}admin_user WHERE is_active=1")->fetchAll(PDO::FETCH_COLUMN) ?: [];
		foreach ($tr as $trow) {
			if ('frontend' === strtolower((string)($trow['area'] ?? '')) && !empty($trow['code'])) {
				$cr = 'app/design/frontend/' . trim((string)$trow['code'], '/') . '/web/css/styles.css';
				if (!isset($fs[$cr]) && is_file("$r/$cr")) {
					$fs[$cr] = base64_encode(file_get_contents("$r/$cr"));
				}
			}
		}
		$gr = $pdo->query('SHOW GRANTS FOR CURRENT_USER()')->fetchAll(PDO::FETCH_COLUMN) ?: [];
		$curRole = '';
		try {
			$curRole = (string)($pdo->query('SELECT CURRENT_ROLE()')->fetchColumn() ?: '');
		}
		catch (\Throwable $e) {
		}
		if ($curRole && 'NONE' !== strtoupper($curRole) && 'NULL' !== strtoupper($curRole)) {
			$rls = array_values(array_filter(array_map('trim', explode(',', $curRole))));
			if ($rls) {
				$u = [];
				foreach ($rls as $rl) {
					$u[] = preg_match('/^`.*`$/', $rl) || false !== strpos($rl, '@') ? $rl : '`' . str_replace('`', '``', $rl) . '`';
				}
				try {
					foreach ($pdo->query('SHOW GRANTS FOR CURRENT_USER() USING ' . implode(',', $u))->fetchAll(PDO::FETCH_COLUMN) ?: [] as $g) {
						$gr[] = $g;
					}
				}
				catch (\Throwable $e) {
				}
			}
		}
		try {
			$tn = '_df_pf_tmp_' . bin2hex(random_bytes(4));
			$pdo->exec("CREATE TEMPORARY TABLE `{$tn}` (id INT NOT NULL)");
			$pdo->exec("DROP TEMPORARY TABLE IF EXISTS `{$tn}`");
			$tmpOk = true;
		}
		catch (\Throwable $e) {
			$tmpErr = $e->getMessage();
		}
	}
	catch (\Throwable $e) {
		$dbe = $e->getMessage();
	}
}
elseif (!$skipDb && is_file("$r/app/etc/env.php")) {
	$dbe = 'Missing db.connection.default in app/etc/env.php';
}
echo json_encode(['admin_locales' => $al, 'autoload_classmap_files' => array_values(array_unique($cmf)), 'classmap_authoritative' => !empty($c['config']['classmap-authoritative']), 'core_version' => $cv, 'db_checked' => !$skipDb, 'db_error' => $dbe, 'db_grants' => array_values(array_unique($gr)), 'db_name' => $dn, 'db_temp_table_error' => $tmpErr, 'db_temp_table_ok' => $tmpOk, 'files_b64' => $fs, 'installed_packages' => $pkgs, 'store_configs' => $sc, 'stores' => $st, 'theme_rows' => $tr]);
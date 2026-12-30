<?php
# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Extract MagentoDeployPlanBuilder remote PHP blobs into native PHP files":
# https://github.com/dmitry-ai/harness/issues/1369
$e = @include 'app/etc/env.php';
$d = is_array($e) ? ($e['db']['connection']['default'] ?? null) : null;
if (!is_array($d)) {
	echo 'ERR';
	exit(0);
}
try {
	$pfx = $e['db']['table_prefix'] ?? '';
	$h = trim((string)($d['host'] ?? '127.0.0.1'));
	$dn = (string)($d['dbname'] ?? '');
	if (!empty($d['unix_socket'])) {
		$dsn = 'mysql:unix_socket=' . $d['unix_socket'] . ';dbname=' . $dn;
	}
	elseif (0 === strpos($h, '/')) {
		$dsn = 'mysql:unix_socket=' . $h . ';dbname=' . $dn;
	}
	else {
		$dsn = 'mysql:host=' . $h . ';dbname=' . $dn;
	}
	$p = new PDO($dsn, (string)($d['username'] ?? ''), (string)($d['password'] ?? ''), [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
	$m = $p->query("SELECT module,schema_version,data_version FROM {$pfx}setup_module ORDER BY module")->fetchAll(PDO::FETCH_NUM);
	$pl = $p->query("SELECT patch_id,patch_name FROM {$pfx}patch_list ORDER BY patch_id")->fetchAll(PDO::FETCH_NUM);
	echo hash('sha256', json_encode([$m, $pl]));
}
catch (\Throwable $x) {
	echo 'ERR';
}
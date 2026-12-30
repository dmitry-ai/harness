<?php
# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Extract LocalSequenceSuffixVerifier PHP probe blob into sequence_suffix_probe.php":
# https://github.com/dmitry-ai/harness/issues/1366
$p = $argv[1] ?? '';
$err = '';
$rows = [];
$pdo = null;
try {
	$env = is_file($p) ? @include $p : null;
	$db = is_array($env) ? ($env['db']['connection']['default'] ?? null) : null;
	if (!is_array($db)) {
		$err = 'Missing db.connection.default in app/etc/env.php';
	}
	else {
		$pfx = (string)($env['db']['table_prefix'] ?? '');
		if (!preg_match('/^[A-Za-z0-9_]*$/', $pfx)) {
			$err = 'Invalid db.table_prefix in app/etc/env.php';
		}
		else {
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
			$pdo = new PDO($dsn, (string)($db['username'] ?? ''), (string)($db['password'] ?? ''), [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION, PDO::ATTR_TIMEOUT => 5]);
			$rows = $pdo->query("SELECT profile_id, meta_id, suffix, is_active FROM `{$pfx}sales_sequence_profile` WHERE is_active = 1 ORDER BY profile_id")->fetchAll(PDO::FETCH_ASSOC) ?: [];
		}
	}
}
catch (\Throwable $e) {
	$err = $e->getMessage();
}
finally {
	$pdo = null;
}
echo json_encode(['db_error' => $err, 'rows' => $rows]);
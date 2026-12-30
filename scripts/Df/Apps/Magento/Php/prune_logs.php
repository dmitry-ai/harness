<?php
# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Extract MagentoLogPruner remote PHP blob into prune_logs.php":
# https://github.com/dmitry-ai/harness/issues/1367
$r = getcwd();
$rr = false === $r ? false : realpath($r);
$cf = isset($argv[2]) ? realpath($argv[2]) : false;
if (false === $rr || false === $cf || ($rr !== $cf && 0 !== strpos($rr, rtrim($cf, '/') . '/'))) {
	fwrite(STDERR, 'CONFINEMENT_FAILED');
	exit(2);
}
if (!isset($argv[1])) {
	fwrite(STDERR, 'MISSING_PAYLOAD');
	exit(2);
}
$raw = base64_decode($argv[1], true);
$list = false === $raw ? null : json_decode($raw, true);
if (!is_array($list) || array_values($list) !== $list) {
	fwrite(STDERR, 'INVALID_PAYLOAD');
	exit(2);
}
$pfx = rtrim($rr, '/') . '/';
$a1 = $pfx . 'var/log/mage2.pro/';
$a2 = $pfx . 'var/report/';
$del = [];
$miss = [];
$rej = [];
foreach ($list as $rel) {
	if (!is_string($rel) || '' === $rel || '/' === $rel[0] || false !== strpos($rel, '..') || false !== strpos($rel, "\0")) {
		$rej[] = (string)$rel;
		continue;
	}
	if (0 !== strpos($rel, 'var/log/mage2.pro/') && 0 !== strpos($rel, 'var/report/')) {
		$rej[] = $rel;
		continue;
	}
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
	if ($sym) {
		$rej[] = $rel;
		continue;
	}
	if (!file_exists($cur)) {
		$miss[] = $rel;
		continue;
	}
	$rp = realpath($cur);
	if (false === $rp || $rp !== $cur || (0 !== strpos($rp, $a1) && 0 !== strpos($rp, $a2)) || !is_file($rp)) {
		$rej[] = $rel;
		continue;
	}
	if (@unlink($rp)) {
		$del[] = $rel;
	}
	else {
		$rej[] = $rel;
	}
}
echo json_encode(['deleted_files' => $del, 'missing_files' => $miss, 'rejected_files' => $rej]);
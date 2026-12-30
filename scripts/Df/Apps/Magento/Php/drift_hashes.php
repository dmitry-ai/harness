<?php
# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Extract MagentoSnapshotReconciler remote PHP blobs into native PHP files":
# https://github.com/dmitry-ai/harness/issues/1371
$r = getcwd();
$rr = realpath($r) ?: $r;
$l = @json_decode(@file_get_contents("$rr/composer.lock"), true) ?: [];
$c = @json_decode(@file_get_contents("$rr/composer.json"), true) ?: [];
$pkgs = [];
foreach ($l['packages'] ?? [] as $p) {
	$n = strtolower($p['name'] ?? '');
	$v = ltrim($p['version'] ?? '', 'v');
	if ($n) {
		$pkgs[$n] = $v;
	}
}
$cv = $pkgs['magento/product-community-edition'] ?? $pkgs['magento/product-enterprise-edition'] ?? $pkgs['magento/magento2-base'] ?? '';
if (!$cv) {
	foreach (['magento/product-community-edition', 'magento/product-enterprise-edition', 'magento/magento2-base'] as $k) {
		if (!empty($c['require'][$k])) {
			$cv = ltrim((string)$c['require'][$k], '^~>=< v');
			break;
		}
	}
}
$bins = ['.avif' => 1, '.bmp' => 1, '.eot' => 1, '.gif' => 1, '.gz' => 1, '.ico' => 1, '.jpeg' => 1, '.jpg' => 1, '.otf' => 1, '.pdf' => 1, '.png' => 1, '.tar' => 1, '.ttf' => 1, '.webp' => 1, '.woff' => 1, '.woff2' => 1, '.zip' => 1];
$hs = [];
$pfx = rtrim($rr, '/') . '/';
foreach (json_decode(base64_decode((string)($argv[1] ?? '')), true) ?: [] as $rel) {
	if (!is_string($rel) || '' === $rel || '/' === $rel[0] || false !== strpos($rel, '..') || false !== strpos($rel, "\0")) {
		continue;
	}
	$fp = "$rr/$rel";
	if (is_file($fp) && !is_link($fp)) {
		$rp = realpath($fp);
		if (false !== $rp && 0 === strpos($rp, $pfx)) {
			$raw = @file_get_contents($rp);
			if (false !== $raw) {
				$ext = strtolower(strrchr($rel, '.') ?: '');
				$isb = isset($bins[$ext]) || false !== strpos(substr($raw, 0, 8192), "\0");
				$norm = $isb ? $raw : str_replace(["\r\n", "\r"], "\n", $raw);
				$hs[$rel] = hash('sha256', $norm);
			}
		}
	}
}
echo json_encode(['core_version' => $cv, 'hashes' => $hs]);
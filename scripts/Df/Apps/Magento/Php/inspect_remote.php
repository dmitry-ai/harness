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
$top = [];
$junk = [];
$sec = [];
$big = [];
$est_f = 0;
$est_b = 0;
$max_f = (int)($argv[1] ?? 10485760);
$dd = json_decode($argv[2] ?? '[]', true) ?: ['.git', '.idea', 'node_modules', 'bin'];
$jsuf = ['.sql', '.sql.gz', '.tar', '.tar.gz', '.tgz', '.zip', '.7z', '.rar', '.bak', '.backup', '.old', '.orig', '.log', '.dump', '.dmp'];
foreach (@scandir($rr) ?: [] as $e) {
	if ('.' === $e || '..' === $e) {
		continue;
	}
	$fp = "$rr/$e";
	$isd = is_dir($fp) && !is_link($fp);
	$sz = $isd ? 0 : (int)(@filesize($fp) ?: 0);
	$top[] = ['name' => $e, 'type' => $isd ? 'dir' : (is_link($fp) ? 'link' : 'file'), 'bytes' => $sz];
	$el = strtolower($e);
	if (!$isd) {
		foreach ($jsuf as $sf) {
			if (substr($el, -strlen($sf)) === $sf) {
				$junk[] = $e;
				break;
			}
		}
	}
}
foreach (['app/etc/env.php', 'auth.json', '.env'] as $sp) {
	if (is_file("$rr/$sp")) {
		$sec[] = $sp;
	}
}
$rd = @stat($rr);
$dev = $rd ? $rd['dev'] : null;
foreach (['app', 'bin', 'lib', 'phpserver', 'setup', 'vendor', 'pub/errors'] as $ar) {
	$ap = "$rr/$ar";
	if (!is_dir($ap) || is_link($ap)) {
		continue;
	}
	$it = new RecursiveIteratorIterator(new RecursiveCallbackFilterIterator(new RecursiveDirectoryIterator($ap, FilesystemIterator::SKIP_DOTS), function($cur) use($dev, $dd) {
		$ok = !$cur->isLink();
		if ($ok && $cur->isDir()) {
			$nm = strtolower($cur->getFilename());
			$st = in_array($nm, $dd, true) ? false : @stat($cur->getPathname());
			$ok = !in_array($nm, $dd, true) && (null === $dev || !$st || $st['dev'] === $dev);
		}
		return $ok;
	}));
	foreach ($it as $fi) {
		if (!$fi->isFile()) {
			continue;
		}
		$est_f++;
		$sz = (int)$fi->getSize();
		$est_b += $sz;
		if (0 < $max_f && $sz > $max_f && 50 > count($big)) {
			$big[] = ['path' => ltrim(substr($fi->getPathname(), strlen($rr)), '/'), 'bytes' => $sz];
		}
	}
}
echo json_encode(['core_version' => $cv, 'top_level' => $top, 'junk_hits' => $junk, 'secret_hits' => $sec, 'large_files' => $big, 'estimated_allowlist_files' => $est_f, 'estimated_allowlist_bytes' => $est_b]);
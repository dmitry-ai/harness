<?php
# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Extract MagentoSnapshotReconciler remote PHP blobs into native PHP files":
# https://github.com/dmitry-ai/harness/issues/1371
$b = json_decode(gzdecode(base64_decode(trim((string)@file_get_contents((string)($argv[1] ?? ''))))), true) ?: [];
$bins = ['.avif' => 1, '.bmp' => 1, '.eot' => 1, '.gif' => 1, '.gz' => 1, '.ico' => 1, '.jpeg' => 1, '.jpg' => 1, '.otf' => 1, '.pdf' => 1, '.png' => 1, '.tar' => 1, '.ttf' => 1, '.webp' => 1, '.woff' => 1, '.woff2' => 1, '.zip' => 1];
$in = stream_get_contents(STDIN);
foreach (explode("\0", $in) as $p) {
	if ('' === $p) {
		continue;
	}
	$c = ltrim(preg_replace('#^\./#', '', $p), '/');
	if (0 === strpos($c, 'vendor/magento/') && isset($b[$c]) && is_file($p) && !is_link($p)) {
		$sz = @filesize($p);
		if (false !== $sz && (int)$b[$c][0] === (int)$sz) {
			$raw = @file_get_contents($p);
			if (false !== $raw) {
				$ext = strtolower(strrchr($c, '.') ?: '');
				$isb = isset($bins[$ext]) || false !== strpos(substr($raw, 0, 8192), "\0");
				$norm = $isb ? $raw : str_replace(["\r\n", "\r"], "\n", $raw);
				if (substr(hash('sha256', $norm), 0, 16) === $b[$c][1]) {
					continue;
				}
			}
		}
	}
	echo $p . "\0";
}
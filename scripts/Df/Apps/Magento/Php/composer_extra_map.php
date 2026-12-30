<?php
# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Extract MagentoDeployPlanBuilder remote PHP blobs into native PHP files":
# https://github.com/dmitry-ai/harness/issues/1369
$ps = array_filter(array_map('trim', explode("\n", (string)($argv[1] ?? ''))));
$lk = @json_decode(@file_get_contents('composer.lock'), true) ?: [];
$by = [];
foreach ($lk['packages'] ?? [] as $p) {
	$by[strtolower($p['name'] ?? '')] = $p;
}
foreach ($ps as $n) {
	$ln = strtolower($n);
	$c = @json_decode(@file_get_contents("vendor/$ln/composer.json"), true) ?: [];
	if (!empty($c['extra']['map']) || !empty($by[$ln]['extra']['map'])) {
		echo '1';
		exit(0);
	}
}
echo '0';
<?php
# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Extract MagentoCommentDiffSpecification tokenizer PHP blob into comment_diff_tokenize.php":
# https://github.com/dmitry-ai/harness/issues/1358
$in = json_decode(stream_get_contents(STDIN), true);
$o = [];
foreach ($in as $s) {
	try {
		$ts = PhpToken::tokenize($s, TOKEN_PARSE);
	}
	catch (Throwable $e) {
		exit(2);
	}
	$r = [];
	foreach ($ts as $t) {
		if (T_BAD_CHARACTER === $t->id) {
			exit(3);
		}
		$r[] = [$t->getTokenName(), $t->pos, strlen($t->text)];
	}
	$o[] = $r;
}
echo json_encode($o);
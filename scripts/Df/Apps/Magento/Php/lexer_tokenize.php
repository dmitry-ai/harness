<?php
# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Extract PhpLexer tokenizer PHP blob into lexer_tokenize.php":
# https://github.com/dmitry-ai/harness/issues/1365
set_error_handler(fn() => throw new \ParseError());
try {
	$t = PhpToken::tokenize(stream_get_contents(STDIN), TOKEN_PARSE);
	echo json_encode(array_map(fn($x) => [$x->getTokenName(), $x->text], $t), JSON_THROW_ON_ERROR);
}
catch (\ParseError) {
	echo '{"parse_error":true}';
}
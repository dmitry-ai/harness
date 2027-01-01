<?php
# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Refactor lexer_tokenize.php into LexerTokenizer class":
# https://github.com/dmitry-ai/harness/issues/1648
namespace Df\Harness\Magento\Php;
use ParseError;
use PhpToken;
if (!class_exists(LexerTokenizer::class, false)) {
	/**
	 * 2027-01-01
	 * "Refactor lexer_tokenize.php into LexerTokenizer class":
	 * https://github.com/dmitry-ai/harness/issues/1648
	 * @used-by scripts/Df/Apps/Magento/Common/PhpLexer.py
	 * @used-by scripts/Df/Apps/Magento/Php/LexerTokenizer.php
	 */
	final class LexerTokenizer {
		/**
		 * 2027-01-01
		 * @used-by scripts/Df/Apps/Magento/Php/LexerTokenizer.php
		 * @param string[] $argv
		 */
		static function run(array $argv = []):void {
			$raw = stream_get_contents(STDIN);
			echo self::tokenize(false === $raw ? '' : $raw);
		}

		/**
		 * 2027-01-01
		 * @used-by self::run()
		 */
		static function tokenize(string $source):string {
			set_error_handler(static function ():bool {
				throw new ParseError;
			});
			try {
				$t = PhpToken::tokenize($source, TOKEN_PARSE);
				$r = json_encode(array_map(static fn(PhpToken $x):array => [$x->getTokenName(), $x->text], $t), JSON_THROW_ON_ERROR);
			}
			catch (ParseError $e) {
				$r = '{"parse_error":true}';
			}
			finally {
				restore_error_handler();
			}
			return $r;
		}
	}
}
if ('' !== ($a0 = (string)($_SERVER['argv'][0] ?? '')) && false !== ($me = realpath(__FILE__)) && $me === realpath($a0)) {
	LexerTokenizer::run($_SERVER['argv']);
}
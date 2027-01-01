<?php
# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Refactor PHP lexer helper scripts into one-class PascalCase commands":
# https://github.com/dmitry-ai/harness/issues/1644
namespace Df\Harness\Magento\Php;
use PhpToken;
use Throwable;
if (!class_exists(CommentDiffTokenizer::class, false)) {
	/**
	 * 2027-01-01
	 * "Refactor PHP lexer helper scripts into one-class PascalCase commands":
	 * https://github.com/dmitry-ai/harness/issues/1644
	 * @used-by scripts/Df/Apps/Magento/Aspect/MagentoCommentDiffSpecification.py
	 * @used-by scripts/Df/Apps/Magento/Php/CommentDiffTokenizer.php
	 */
	final class CommentDiffTokenizer {
		/**
		 * 2027-01-01
		 * @used-by scripts/Df/Apps/Magento/Php/CommentDiffTokenizer.php
		 * @param string[] $argv
		 */
		static function run(array $argv = []):void {
			$raw = stream_get_contents(STDIN);
			$in = json_decode(false === $raw ? '' : $raw, true);
			if (!is_array($in)) {
				exit(2);
			}
			$out = self::tokenizeAll($in);
			if (is_int($out)) {
				exit($out);
			}
			echo json_encode($out);
		}

		/**
		 * 2027-01-01
		 * @used-by self::run()
		 * @param mixed[] $sources
		 * @return mixed[]|int
		 */
		static function tokenizeAll(array $sources) {
			$r = [];
			foreach ($sources as $s) {
				$one = self::tokenizeOne((string)$s);
				if (is_int($one)) {
					$r = $one;
					break;
				}
				$r[] = $one;
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::tokenizeAll()
		 * @return mixed[]|int
		 */
		private static function tokenizeOne(string $s) {
			$r = [];
			try {
				$ts = PhpToken::tokenize($s, TOKEN_PARSE);
				foreach ($ts as $t) {
					if (T_BAD_CHARACTER === $t->id) {
						$r = 3;
						break;
					}
					$r[] = [$t->getTokenName(), $t->pos, strlen($t->text)];
				}
			}
			catch (Throwable $e) {
				$r = 2;
			}
			return $r;
		}
	}
}
if ('' !== ($a0 = (string)($_SERVER['argv'][0] ?? '')) && false !== ($me = realpath(__FILE__)) && $me === realpath($a0)) {
	CommentDiffTokenizer::run($_SERVER['argv']);
}
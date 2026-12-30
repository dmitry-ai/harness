<?php
# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
# https://github.com/dmitry-ai/harness/issues/1451
namespace Df\Harness\PhpStan;
use PhpParser\Comment\Doc;
use PhpParser\Node;
use PhpParser\NodeVisitorAbstract as _P;
if (class_exists(_P::class) && !class_exists(Mage2ProPhpDocNodeVisitor::class, false)) {
	/**
	 * 2026-12-31
	 * "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
	 * https://github.com/dmitry-ai/harness/issues/1451
	 */
	final class Mage2ProPhpDocNodeVisitor extends _P {
		/**
		 * 2026-12-31
		 * @override
		 * @see \PhpParser\NodeVisitorAbstract::enterNode()
		 * @used-by \PhpParser\NodeTraverser::traverseNode()
		 * @return null
		 */
		function enterNode(Node $node) {
			$comments = $node->getComments();
			if ($comments) {
				$changed = false;
				$updated = [];
				foreach ($comments as $c) {
					if ($c instanceof Doc && false !== stripos($t = $c->getText(), 'array(') && false !== strpos($t, '=>')) {
						$n = self::normalizeDoc($t);
						if ($n !== $t) {
							$c = new Doc($n, $c->getStartLine(), $c->getStartFilePos(), $c->getStartTokenPos(), $c->getEndLine(), $c->getEndFilePos(), $c->getEndTokenPos());
							$changed = true;
						}
					}
					$updated[] = $c;
				}
				if ($changed) {
					$node->setAttribute('comments', $updated);
				}
			}
			return null;
		}

		/**
		 * 2026-12-31
		 * @used-by self::enterNode()
		 * @used-by self::normalizeDoc()
		 */
		static function normalizeDoc(string $doc):string {
			$r = '';
			$len = strlen($doc);
			$pos = 0;
			while ($pos < $len) {
				$hit = stripos($doc, 'array(', $pos);
				if (false === $hit) {
					$r .= substr($doc, $pos);
					break;
				}
				$prev = 0 < $hit ? $doc[$hit - 1] : ' ';
				if (ctype_alnum($prev) || '_' === $prev || '\\' === $prev) {
					$r .= substr($doc, $pos, $hit + 6 - $pos);
					$pos = $hit + 6;
					continue;
				}
				$split = self::findTopArrowAndClose($doc, $hit + 6, $len);
				if (null === $split) {
					$r .= substr($doc, $pos, $hit + 6 - $pos);
					$pos = $hit + 6;
				}
				else {
					[$arrow, $close] = $split;
					$k = self::normalizeDoc(trim(substr($doc, $hit + 6, $arrow - ($hit + 6))));
					$v = self::normalizeDoc(trim(substr($doc, $arrow + 2, $close - ($arrow + 2))));
					$r .= substr($doc, $pos, $hit - $pos) . "array<{$k}, {$v}>";
					$pos = $close + 1;
				}
			}
			return $r;
		}

		/**
		 * 2026-12-31
		 * @used-by self::normalizeDoc()
		 * @return int[]|null
		 */
		private static function findTopArrowAndClose(string $s, int $start, int $len):?array {
			$depth = 0;
			$arrow = null;
			$r = null;
			for ($i = $start; $i < $len; $i++) {
				$ch = $s[$i];
				if (('=' === $ch || '-' === $ch) && $i + 1 < $len && '>' === $s[$i + 1]) {
					if ('=' === $ch && 0 === $depth && null === $arrow) {
						$arrow = $i;
					}
					$i++;
				}
				elseif ('(' === $ch || '<' === $ch || '{' === $ch || '[' === $ch) {
					$depth++;
				}
				elseif (')' === $ch) {
					if (0 === $depth) {
						$r = null !== $arrow ? [$arrow, $i] : null;
						break;
					}
					$depth--;
				}
				elseif ('>' === $ch || '}' === $ch || ']' === $ch) {
					if (0 < $depth) {
						$depth--;
					}
				}
			}
			return $r;
		}
	}
}
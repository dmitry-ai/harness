<?php
# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Split PHPStan bootstrap and stub into one-class PascalCase files":
# https://github.com/dmitry-ai/harness/issues/1638
namespace Df\Harness\PhpStan;
use PhpParser\Comment\Doc;
use PhpParser\Node;
use PhpParser\NodeVisitorAbstract as _P;
if (class_exists(_P::class) && !class_exists(Mage2ProPhpDocNodeVisitor::class, false)) {
	/**
	 * 2026-12-31
	 * "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
	 * https://github.com/dmitry-ai/harness/issues/1451
	 * 2027-01-01
	 * "Split PHPStan bootstrap and stub into one-class PascalCase files":
	 * https://github.com/dmitry-ai/harness/issues/1638
	 * @used-by scripts/Df/Apps/Magento/Php/Test/PhpStanBootstrap.php
	 * @used-by scripts/Df/Apps/Magento/Verify/PhpStanRunner.py
	 */
	final class Mage2ProPhpDocNodeVisitor extends _P {
		/**
		 * 2026-12-31
		 * "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
		 * https://github.com/dmitry-ai/harness/issues/1475
		 * @override
		 * @see \PhpParser\NodeVisitorAbstract::beforeTraverse()
		 * @used-by \PhpParser\NodeTraverser::traverse()
		 * @param Node[] $nodes
		 * @return null
		 */
		function beforeTraverse(array $nodes) {
			self::relocateTrailingVarDocs($nodes);
			return null;
		}

		/**
		 * 2026-12-31
		 * @override
		 * @see \PhpParser\NodeVisitorAbstract::enterNode()
		 * @used-by \PhpParser\NodeTraverser::traverseNode()
		 * @return null
		 */
		function enterNode(Node $node) {
			# 2026-12-31
			# "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
			# https://github.com/dmitry-ai/harness/issues/1475
			if (property_exists($node, 'stmts') && is_array($node->stmts)) {
				self::relocateTrailingVarDocs($node->stmts);
			}
			$comments = $node->getComments();
			if ($comments) {
				$changed = false;
				$updated = [];
				foreach ($comments as $c) {
					# 2026-12-31
					# "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
					# https://github.com/dmitry-ai/harness/issues/1475
					if ($c instanceof Doc && false !== stripos($t = $c->getText(), 'array(')) {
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
		 * @used-by \Df\Harness\PhpStan\Test\PhpStanBootstrap::t01()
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
					# 2026-12-31
					# "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
					# https://github.com/dmitry-ai/harness/issues/1475
					if (null === $arrow && '' === ($inner = trim(substr($doc, $hit + 6, $close - ($hit + 6))))) {
						$r .= substr($doc, $pos, $close + 1 - $pos);
					}
					elseif (null === $arrow) {
						$v = self::normalizeDoc($inner);
						$r .= substr($doc, $pos, $hit - $pos) . "array<int, {$v}>";
					}
					else {
						$k = self::normalizeDoc(trim(substr($doc, $hit + 6, $arrow - ($hit + 6))));
						$v = self::normalizeDoc(trim(substr($doc, $arrow + 2, $close - ($arrow + 2))));
						$r .= substr($doc, $pos, $hit - $pos) . "array<{$k}, {$v}>";
					}
					$pos = $close + 1;
				}
			}
			return $r;
		}

		/**
		 * 2026-12-31
		 * @used-by self::normalizeDoc()
		 * @return mixed[]|null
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
				elseif ("\n" === $ch || "\r" === $ch) {
					break;
				}
				elseif ('(' === $ch || '<' === $ch || '{' === $ch || '[' === $ch) {
					$depth++;
				}
				elseif (')' === $ch) {
					if (0 === $depth) {
						# 2026-12-31
						# "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
						# https://github.com/dmitry-ai/harness/issues/1475
						$r = [$arrow, $i];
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

		/**
		 * 2026-12-31
		 * "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
		 * https://github.com/dmitry-ai/harness/issues/1475
		 * @used-by self::beforeTraverse()
		 * @used-by self::enterNode()
		 * @param mixed[] $stmts
		 */
		private static function relocateTrailingVarDocs(array $stmts):void {
			$list = array_values($stmts);
			$n = count($list);
			for ($i = 0; $i + 1 < $n; $i++) {
				$prev = $list[$i];
				$next = $list[$i + 1];
				if ($prev instanceof Node && $next instanceof Node && 0 < ($end = $prev->getEndLine())) {
					$comments = $next->getComments();
					if ($comments) {
						$kept = [];
						$moved = [];
						foreach ($comments as $c) {
							if ($c instanceof Doc && $c->getStartLine() === $end && false !== strpos($c->getText(), '@var')) {
								$moved[] = $c;
							}
							else {
								$kept[] = $c;
							}
						}
						if ($moved) {
							$prev->setAttribute('comments', array_merge($prev->getComments(), $moved));
							$next->setAttribute('comments', $kept);
						}
					}
				}
			}
		}
	}
}
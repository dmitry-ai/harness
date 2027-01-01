<?php
# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
# https://github.com/dmitry-ai/harness/issues/1451
namespace Df\Harness\PhpStan;
use PhpParser\Comment\Doc;
use PhpParser\Node;
use PhpParser\NodeVisitorAbstract as _P;
use PHPStan\Analyser\NameScope;
use PHPStan\PhpDoc\TypeNodeResolver;
use PHPStan\PhpDoc\TypeNodeResolverAwareExtension as IAware;
use PHPStan\PhpDoc\TypeNodeResolverExtension as IExt;
use PHPStan\PhpDocParser\Ast\Type\TypeNode;
use PHPStan\PhpDocParser\Ast\Type\UnionTypeNode;
use PHPStan\Type\BenevolentUnionType;
use PHPStan\Type\ObjectType;
use PHPStan\Type\Type;
use PHPStan\Type\UnionType;
if (class_exists(_P::class) && !class_exists(Mage2ProPhpDocNodeVisitor::class, false)) {
	/**
	 * 2026-12-31
	 * "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
	 * https://github.com/dmitry-ai/harness/issues/1451
	 * @used-by scripts/Df/Apps/Magento/Php/Test/PhpStanBootstrap.php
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
if (interface_exists(IExt::class) && interface_exists(IAware::class) && !class_exists(Mage2ProUnionTypeNodeResolverExtension::class, false)) {
	/**
	 * 2027-01-01
	 * "Preserve Interface|Concrete unions in PhpStanRunner via BenevolentUnionType resolver":
	 * https://github.com/dmitry-ai/harness/issues/1618
	 * @used-by scripts/Df/Apps/Magento/Php/Test/PhpStanBootstrap.php
	 * @used-by scripts/Df/Apps/Magento/Verify/PhpStanRunner.py
	 */
	final class Mage2ProUnionTypeNodeResolverExtension implements IAware, IExt {
		/**
		 * 2027-01-01
		 * @override
		 * @see \PHPStan\PhpDoc\TypeNodeResolverExtension::resolve()
		 * @used-by \PHPStan\PhpDoc\TypeNodeResolver::resolve()
		 * @used-by \Df\Harness\PhpStan\Test\PhpStanBootstrap::t03()
		 */
		function resolve(TypeNode $typeNode, NameScope $nameScope):?Type {
			$r = null;
			$id = spl_object_id($typeNode);
			if ($typeNode instanceof UnionTypeNode && null !== $this->_resolver && !isset($this->_resolving[$id])) {
				$this->_resolving[$id] = true;
				try {$r = $this->resolveUnion($typeNode, $nameScope);}
				finally {unset($this->_resolving[$id]);}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @override
		 * @see \PHPStan\PhpDoc\TypeNodeResolverAwareExtension::setTypeNodeResolver()
		 * @used-by \PHPStan\PhpDoc\TypeNodeResolver::__construct()
		 * @used-by \Df\Harness\PhpStan\Test\PhpStanBootstrap::t03()
		 */
		function setTypeNodeResolver(TypeNodeResolver $typeNodeResolver):void {$this->_resolver = $typeNodeResolver;}

		/**
		 * 2027-01-01
		 * @used-by self::resolveUnion()
		 * @param TypeNode[] $nodes
		 * @return ObjectType[]|null
		 */
		private function flattenObjectTypes(array $nodes, NameScope $scope):?array {
			$r = [];
			foreach ($nodes as $sub) {
				$resolved = $this->_resolver->resolve($sub, $scope);
				$parts = $resolved instanceof UnionType ? $resolved->getTypes() : [$resolved];
				foreach ($parts as $part) {
					if (!($part instanceof ObjectType)) {
						$r = null;
						break 2;
					}
					$r[] = $part;
				}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::resolve()
		 */
		private function resolveUnion(UnionTypeNode $node, NameScope $scope):?Type {
			$r = null;
			if (null !== ($flat = $this->flattenObjectTypes($node->types, $scope))) {
				$unique = self::deduplicateTypes($flat);
				if (2 <= count($unique) && self::hasHierarchyPair($unique)) {
					$r = new BenevolentUnionType($unique, true);
				}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::resolveUnion()
		 * @param ObjectType[] $types
		 * @return ObjectType[]
		 */
		private static function deduplicateTypes(array $types):array {
			$r = [];
			foreach ($types as $t) {
				$dup = false;
				foreach ($r as $prev) {
					if ($prev->equals($t)) {
						$dup = true;
						break;
					}
				}
				if (!$dup) {
					$r[] = $t;
				}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::resolveUnion()
		 * @param ObjectType[] $types
		 */
		private static function hasHierarchyPair(array $types):bool {
			$r = false;
			$n = count($types);
			for ($i = 0; $i < $n && !$r; $i++) {
				for ($j = 0; $j < $n; $j++) {
					if ($i !== $j && $types[$i]->isSuperTypeOf($types[$j])->yes() && !$types[$j]->isSuperTypeOf($types[$i])->yes()) {
						$r = true;
						break;
					}
				}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::flattenObjectTypes()
		 * @used-by self::resolve()
		 * @used-by self::setTypeNodeResolver()
		 * @var TypeNodeResolver|null
		 */
		private $_resolver = null;

		/**
		 * 2027-01-01
		 * @used-by self::resolve()
		 * @var array(int => bool)
		 */
		private $_resolving = [];
	}
}
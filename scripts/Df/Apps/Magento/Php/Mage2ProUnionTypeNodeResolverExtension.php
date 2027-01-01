<?php
# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Split PHPStan bootstrap and stub into one-class PascalCase files":
# https://github.com/dmitry-ai/harness/issues/1638
namespace Df\Harness\PhpStan;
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
if (interface_exists(IExt::class) && interface_exists(IAware::class) && !class_exists(Mage2ProUnionTypeNodeResolverExtension::class, false)) {
	/**
	 * 2027-01-01
	 * "Preserve Interface|Concrete unions in PhpStanRunner via BenevolentUnionType resolver":
	 * https://github.com/dmitry-ai/harness/issues/1618
	 * "Split PHPStan bootstrap and stub into one-class PascalCase files":
	 * https://github.com/dmitry-ai/harness/issues/1638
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
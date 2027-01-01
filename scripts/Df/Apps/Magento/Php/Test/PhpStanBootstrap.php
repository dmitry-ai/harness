<?php
# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
namespace Df\Harness\PhpStan\Test;
use Acme\Block\Bad as AcmeBad;
use Acme\Block\Clean as AcmeClean;
use Acme\Block\NoInt as AcmeNoInt;
use Acme\Block\Proxied as AcmeProxied;
use Acme\Plugin\Blk as AcmePluginBlk;
use Acme\Plugin\Virt as AcmePluginVirt;
use Composer\Autoload\ClassLoader;
use Df\Harness\PhpStan\Mage2ProCodegenFinalRule as F;
use Df\Harness\PhpStan\Mage2ProPhpDocNodeVisitor as V;
use Df\Harness\PhpStan\Mage2ProUnionTypeNodeResolverExtension as U;
use Magento\Framework\ObjectManager\NoninterceptableInterface as INonInt;
use Magento\Framework\View\Element\AbstractBlock as MBlock;
use PhpParser\Comment;
use PhpParser\Comment\Doc;
use PhpParser\Node\Arg;
use PhpParser\Node\Expr\Assign;
use PhpParser\Node\Expr\ConstFetch;
use PhpParser\Node\Expr\FuncCall;
use PhpParser\Node\Expr\Variable;
use PhpParser\Node\Name;
use PhpParser\Node\Param;
use PhpParser\Node\Scalar\String_;
use PhpParser\Node\Stmt\Class_;
use PhpParser\Node\Stmt\ClassMethod;
use PhpParser\Node\Stmt\Else_;
use PhpParser\Node\Stmt\Expression;
use PhpParser\Node\Stmt\Foreach_;
use PhpParser\Node\Stmt\Function_;
use PhpParser\Node\Stmt\If_;
use PhpParser\Node\Stmt\Nop;
use PhpParser\Node\Stmt\Return_;
use PhpParser\Node\Stmt\TryCatch;
use PhpParser\NodeTraverser;
use PHPStan\Analyser\ConstantResolver;
use PHPStan\Analyser\NameScope;
use PHPStan\Analyser\Scope;
use PHPStan\PhpDoc\TypeNodeResolver;
use PHPStan\PhpDoc\TypeNodeResolverExtension;
use PHPStan\PhpDoc\TypeNodeResolverExtensionRegistry;
use PHPStan\PhpDoc\TypeNodeResolverExtensionRegistryProvider;
use PHPStan\PhpDocParser\Ast\Type\IdentifierTypeNode;
use PHPStan\PhpDocParser\Ast\Type\TypeNode;
use PHPStan\PhpDocParser\Ast\Type\UnionTypeNode;
use PHPStan\Reflection\ClassReflection;
use PHPStan\Reflection\ExtendedMethodReflection;
use PHPStan\Reflection\InitializerExprTypeResolver;
use PHPStan\Reflection\ReflectionProvider;
use PHPStan\Reflection\ReflectionProvider\ReflectionProviderProvider;
use PHPStan\TrinaryLogic;
use PHPStan\Type\BenevolentUnionType;
use PHPStan\Type\NullType;
use PHPStan\Type\ObjectType;
use PHPStan\Type\Type;
use PHPStan\Type\TypeAliasResolverProvider;
use PHPUnit\Framework\Attributes\Test;
use PHPUnit\Framework\MockObject\Stub;
use PHPUnit\Framework\TestCase as _P;
use ReflectionClass as RC;
/**
 * 2026-12-31
 * "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
 * https://github.com/dmitry-ai/harness/issues/1475
 */
final class PhpStanBootstrap extends _P {
	/**
	 * 2026-12-31
	 * "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
	 * https://github.com/dmitry-ai/harness/issues/1475
	 * @test
	 */
	#[Test]
	function t01():void {
		# 2027-01-01
		# "Split PHPStan bootstrap and stub into one-class PascalCase files":
		# https://github.com/dmitry-ai/harness/issues/1638
		self::assertTrue((new RC(\Df\Harness\PhpStan\PhpStanAutoloader::class))->getMethod('load')->isPublic());
		self::assertSame('@param array<int, int|string> $a', V::normalizeDoc('@param array(int|string) $a'));
		self::assertSame(
			'@return array<int, array<string, mixed>>'
			,V::normalizeDoc('@return array(array(string => mixed))')
		);
		self::assertSame(
			'@var array<string, array<int, int>> $x'
			,V::normalizeDoc('@var array(string => array(int)) $x')
		);
		self::assertSame('@var array() $empty', V::normalizeDoc('@var array() $empty'));
		self::assertSame('df_array(int)', V::normalizeDoc('df_array(int)'));
	}

	/**
	 * 2026-12-31
	 * "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
	 * https://github.com/dmitry-ai/harness/issues/1475
	 * @test
	 */
	#[Test]
	function t02():void {
		$s1 = new Expression(new Variable('r'), ['endLine' => 10, 'startLine' => 10]);
		$s2 = new Foreach_(new Variable('items'), new Variable('item'), [], [
			'comments' => [
				new Doc('/** @var array(int|string) $r */', 10, -1, -1, 10)
				,new Comment('# keep', 11, -1, -1, 11)
			]
			,'endLine' => 13
			,'startLine' => 11
		]);
		$fn = new Function_('demo', ['stmts' => [$s1, $s2]], ['endLine' => 14, 'startLine' => 9]);
		$top1 = new Expression(new Variable('a'), ['endLine' => 2, 'startLine' => 2]);
		$top2 = new Foreach_(new Variable('a'), new Variable('v'), [], [
			'comments' => [new Doc('/** @var array(int) $a */', 2, -1, -1, 2)]
			,'endLine' => 4
			,'startLine' => 3
		]);
		$tr = new NodeTraverser();
		$tr->addVisitor(new V());
		$tr->traverse([$top1, $top2, $fn]);
		self::assertSame('/** @var array<int, int|string> $r */', $s1->getDocComment()?->getText());
		self::assertSame(['# keep'], array_map(static function(Comment $c):string {return $c->getText();}, $s2->getComments()));
		self::assertSame('/** @var array<int, int> $a */', $top1->getDocComment()?->getText());
		self::assertSame([], $top2->getComments());
	}

	/**
	 * 2027-01-01
	 * "Preserve Interface|Concrete unions in PhpStanRunner via BenevolentUnionType resolver":
	 * https://github.com/dmitry-ai/harness/issues/1618
	 * @test
	 */
	#[Test]
	function t03():void {
		$ext = new U(); /** @var U $ext */
		$scope = new NameScope(null, []);
		$iNode = new IdentifierTypeNode('IReq');
		$cNode = new IdentifierTypeNode('HttpReq');
		$oNode = new IdentifierTypeNode('Other');
		$nNode = new IdentifierTypeNode('null');
		$map = ['HttpReq' => self::stubObj('HttpReq', null), 'IReq' => self::stubObj('IReq', 'HttpReq'), 'Other' => self::stubObj('Other', null), 'null' => new NullType()];
		$leaf = self::createStub(TypeNodeResolverExtension::class); /** @var TypeNodeResolverExtension&Stub $leaf */
		$leaf->method('resolve')->willReturnCallback(static function(TypeNode $n) use($map):?Type {return $n instanceof IdentifierTypeNode ? ($map[$n->name] ?? null) : null;});
		$reg = self::createStub(TypeNodeResolverExtensionRegistry::class); /** @var TypeNodeResolverExtensionRegistry&Stub $reg */
		$reg->method('getExtensions')->willReturn([$ext, $leaf]);
		$regP = self::createStub(TypeNodeResolverExtensionRegistryProvider::class); /** @var TypeNodeResolverExtensionRegistryProvider&Stub $regP */
		$regP->method('getRegistry')->willReturn($reg);
		$res = new TypeNodeResolver(
			$regP
			,self::createStub(ReflectionProviderProvider::class)
			,self::createStub(TypeAliasResolverProvider::class)
			,(new RC(ConstantResolver::class))->newInstanceWithoutConstructor()
			,(new RC(InitializerExprTypeResolver::class))->newInstanceWithoutConstructor()
		);
		$ext->setTypeNodeResolver($res);
		$got = $ext->resolve(new UnionTypeNode([$iNode, $cNode]), $scope);
		self::assertInstanceOf(BenevolentUnionType::class, $got);
		self::assertCount(2, $got->getTypes());
		self::assertNull($ext->resolve(new UnionTypeNode([$iNode, $cNode, $nNode]), $scope));
		self::assertNull($ext->resolve(new UnionTypeNode([$iNode, $oNode]), $scope));
		self::assertNull($ext->resolve($iNode, $scope));
	}

	/**
	 * 2027-01-01
	 * "Extend Mage2ProPhpDocNodeVisitor for block-opening and scoped @var tags":
	 * https://github.com/dmitry-ai/harness/issues/1647
	 * @test
	 */
	#[Test]
	function t04():void {
		$ifS = new If_(new Variable('s'), [
			'else' => new Else_([new Expression(new Assign(new Variable('r'), new ConstFetch(new Name('null'))))])
			,'stmts' => [new Expression(new Assign(new Variable('r'), new Variable('s')))]
		], ['comments' => [new Doc('/** @var mixed|bool|null $r */', 1, -1, -1, 1)], 'endLine' => 3, 'startLine' => 2]);
		$f1 = new Function_('f1', ['params' => [new Param(new Variable('s'))], 'stmts' => [$ifS, new Return_(new Variable('r'))]]);
		$ePrev = new Expression(new Assign(new Variable('prev'), new ConstFetch(new Name('true'))), [
			'comments' => [new Doc('/** @var mixed $r */', 5, -1, -1, 5)]
			,'endLine' => 6
			,'startLine' => 6
		]);
		$tryS = new TryCatch([new Expression(new Assign(new Variable('r'), new Variable('f')))], [], null, [
			'comments' => [new Doc('/** @var bool $prev */', 6, -1, -1, 6)]
			,'endLine' => 8
			,'startLine' => 7
		]);
		$f2 = new Function_('f2', ['params' => [new Param(new Variable('f'))], 'stmts' => [$ePrev, $tryS, new Return_(new Variable('r'))]]);
		$ast = self::traverseAst([$f1, $f2]);
		self::assertInstanceOf(If_::class, $f1->stmts[0]);
		self::assertNull($f1->stmts[0]->getDocComment());
		self::assertInstanceOf(Nop::class, $f1->stmts[1]);
		self::assertSame('/** @var mixed|bool|null $r */', $f1->stmts[1]->getDocComment()?->getText());
		self::assertSame('/** @var bool $prev */', $f2->stmts[0]->getDocComment()?->getText());
		self::assertInstanceOf(TryCatch::class, $f2->stmts[1]);
		self::assertInstanceOf(Nop::class, $f2->stmts[2]);
		self::assertSame('/** @var mixed $r */', $f2->stmts[2]->getDocComment()?->getText());
		self::assertCount(2, $ast);
	}

	/**
	 * 2027-01-01
	 * "Extend Mage2ProPhpDocNodeVisitor for block-opening and scoped @var tags":
	 * https://github.com/dmitry-ai/harness/issues/1647
	 * @test
	 */
	#[Test]
	function t05():void {
		$nested = new Expression(new Assign(new Variable('t'), new FuncCall(new Name('trim'), [new Arg(new Assign(new Variable('m'), new Variable('x')))])), ['endLine' => 2, 'startLine' => 2]);
		$ret1 = new Return_(new Variable('m'), ['comments' => [new Doc('/** @var string $m */', 2, -1, -1, 2)], 'endLine' => 3, 'startLine' => 3]);
		$f3 = new Function_('f3', ['params' => [new Param(new Variable('x'))], 'stmts' => [$nested, $ret1]]);
		$ret2 = new Return_(new FuncCall(new Name('trim'), [new Arg(new Assign(new Variable('s'), new Variable('x')))]), [
			'comments' => [new Doc('/** @var string $s */', 6, -1, -1, 6)]
			,'endLine' => 6
			,'startLine' => 6
		]);
		$f4 = new Function_('f4', ['params' => [new Param(new Variable('x'))], 'stmts' => [$ret2]]);
		self::traverseAst([$f3, $f4]);
		self::assertNull($f3->stmts[0]->getDocComment());
		self::assertInstanceOf(Nop::class, $f3->stmts[1]);
		self::assertSame('/** @var string $m */', $f3->stmts[1]->getDocComment()?->getText());
		self::assertCount(1, $f4->stmts);
		self::assertNull($f4->stmts[0]->getDocComment());
	}

	/**
	 * 2027-01-01
	 * "Extend Mage2ProPhpDocNodeVisitor for block-opening and scoped @var tags":
	 * https://github.com/dmitry-ai/harness/issues/1647
	 * @test
	 */
	#[Test]
	function t06():void {
		$fe = new Foreach_(new Variable('items'), new Variable('it'), ['stmts' => []], [
			'comments' => [new Doc('/** @var string[] $items */', 2, -1, -1, 2)]
			,'endLine' => 4
			,'startLine' => 3
		]);
		$f5 = new Function_('f5', ['params' => [new Param(new Variable('items'))], 'stmts' => [$fe]]);
		$dead = new Return_(new Variable('x'), ['comments' => [new Doc('/** @var int $ghost */', 7, -1, -1, 7)], 'endLine' => 8, 'startLine' => 8]);
		$f6 = new Function_('f6', ['params' => [new Param(new Variable('x'))], 'stmts' => [$dead]]);
		self::traverseAst([$f5, $f6]);
		self::assertInstanceOf(Nop::class, $f5->stmts[0]);
		self::assertSame('/** @var string[] $items */', $f5->stmts[0]->getDocComment()?->getText());
		self::assertInstanceOf(Foreach_::class, $f5->stmts[1]);
		self::assertNull($f5->stmts[1]->getDocComment());
		self::assertCount(1, $f6->stmts);
		self::assertSame('/** @var int $ghost */', $f6->stmts[0]->getDocComment()?->getText());
	}

	/**
	 * 2027-01-01
	 * "Extend Mage2ProPhpDocNodeVisitor for block-opening and scoped @var tags":
	 * https://github.com/dmitry-ai/harness/issues/1647
	 * @test
	 */
	#[Test]
	function t07():void {
		$ifTop = new If_(new ConstFetch(new Name('true')), [
			'stmts' => [new Expression(new Assign(new Variable('top'), new String_('a')))]
		], ['comments' => [new Doc('/** @var string $top */', 2, -1, -1, 2)], 'endLine' => 3, 'startLine' => 3]);
		$ast = self::traverseAst([$ifTop, new Return_(new Variable('top'))]);
		self::assertInstanceOf(If_::class, $ast[0]);
		self::assertNull($ast[0]->getDocComment());
		self::assertInstanceOf(Nop::class, $ast[1]);
		self::assertSame('/** @var string $top */', $ast[1]->getDocComment()?->getText());
	}

	/**
	 * 2027-01-01
	 * "Extend Mage2ProPhpDocNodeVisitor for block-opening and scoped @var tags":
	 * https://github.com/dmitry-ai/harness/issues/1647
	 * @test
	 */
	#[Test]
	function t08():void {
		$callStmt = new Expression(new FuncCall(new Name('helper'), [new Arg(new Variable('x'))]), [
			'comments' => [new Doc('/** @var Concrete $x */', 2, -1, -1, 2)]
			,'endLine' => 2
			,'startLine' => 2
		]);
		$fDef = new Function_('fDef', ['params' => [new Param(new Variable('x'))], 'stmts' => [$callStmt, new Return_(new Variable('x'))]]);
		$feNested = new Foreach_(new Variable('items'), new Variable('it'), ['stmts' => []], [
			'comments' => [new Doc('/** @var string[] $items */', 6, -1, -1, 6)]
			,'endLine' => 7
			,'startLine' => 6
		]);
		$ifOuter = new If_(new Variable('c'), ['stmts' => [$feNested]], ['endLine' => 8, 'startLine' => 5]);
		$fNested = new Function_('fNested', ['params' => [new Param(new Variable('c'))], 'stmts' => [
			new Expression(new Assign(new Variable('items'), new FuncCall(new Name('getItems'))), ['endLine' => 4, 'startLine' => 4])
			,$ifOuter
		]]);
		self::traverseAst([$fDef, $fNested]);
		self::assertCount(2, $fDef->stmts);
		self::assertSame('/** @var Concrete $x */', $fDef->stmts[0]->getDocComment()?->getText());
		self::assertInstanceOf(Nop::class, $ifOuter->stmts[0]);
		self::assertSame('/** @var string[] $items */', $ifOuter->stmts[0]->getDocComment()?->getText());
		self::assertInstanceOf(Foreach_::class, $ifOuter->stmts[1]);
	}

	/**
	 * 2027-01-01
	 * "Extend Mage2ProPhpDocNodeVisitor for block-opening and scoped @var tags":
	 * https://github.com/dmitry-ai/harness/issues/1647
	 * @test
	 */
	#[Test]
	function t09():void {
		$ifMulti = new If_(new Variable('c'), ['stmts' => [
			new Expression(new Assign(new Variable('a'), new String_('x')), ['comments' => [new Doc('/** @var NarrowA $a */', 3, -1, -1, 3)], 'endLine' => 3, 'startLine' => 3])
			,new Expression(new Assign(new Variable('b'), new String_('y')), ['endLine' => 4, 'startLine' => 4])
			,new Return_(new Variable('a'), ['endLine' => 5, 'startLine' => 5])
		]], ['comments' => [
			new Doc('/** @var WideA $a */', 1, -1, -1, 1)
			,new Doc('/** @var callable(int $p): void $b */', 1, -1, -1, 1)
		], 'endLine' => 6, 'startLine' => 2]);
		$fMulti = new Function_('fMulti', ['params' => [new Param(new Variable('c'))], 'stmts' => [$ifMulti, new Return_(new Variable('b'))]]);
		$ifHdr = new If_(new Assign(new Variable('r'), new FuncCall(new Name('foo'))), ['stmts' => [new Return_(new Variable('r'))]], [
			'comments' => [new Doc('/** @var string $r */', 9, -1, -1, 9)]
			,'endLine' => 10
			,'startLine' => 9
		]);
		$fHdr = new Function_('fHdr', ['stmts' => [$ifHdr, new Return_(new Variable('r'))]]);
		self::traverseAst([$fMulti, $fHdr]);
		self::assertInstanceOf(Nop::class, $fMulti->stmts[1]);
		self::assertInstanceOf(Nop::class, $fMulti->stmts[2]);
		self::assertSame('/** @var WideA $a */', $fMulti->stmts[1]->getDocComment()?->getText());
		self::assertSame('/** @var callable(int $p): void $b */', $fMulti->stmts[2]->getDocComment()?->getText());
		self::assertSame('/** @var NarrowA $a */', $ifMulti->stmts[0]->getDocComment()?->getText());
		self::assertInstanceOf(Nop::class, $ifHdr->stmts[0]);
		self::assertInstanceOf(Nop::class, $fHdr->stmts[1]);
	}

	/**
	 * 2027-01-01
	 * "Add Mage2ProCodegenFinalRule PHPStan rule for Magento di.xml interception":
	 * https://github.com/dmitry-ai/harness/issues/1649
	 * @test
	 */
	#[Test]
	function t10():void {
		$blk = MBlock::class;
		$plg = AcmePluginBlk::class;
		$vPlg = AcmePluginVirt::class;
		$px = AcmeProxied::class;
		$cln = AcmeClean::class;
		$xml = "<config><virtualType name=\"{$vPlg}\" type=\"{$plg}\"/><type name=\"{$blk}\"><plugin name=\"p1\" type=\"{$vPlg}\"/></type><!-- {$cln}\\Proxy --><type name=\"X\"><arguments><argument name=\"a\" xsi:type=\"object\">{$cln}\\Proxy\\Helper</argument><argument name=\"b\" xsi:type=\"object\">{$px}\\Proxy</argument></arguments></type></config>";
		$rp = self::createStub(ReflectionProvider::class); /** @var ReflectionProvider&Stub $rp */
		$okCtor = self::stubCtor(false, true);
		$badCtor = self::stubCtor(true, true);
		$blkCr = self::stubCls(AcmeBad::class, [$blk], ['ctor' => $okCtor, 'final' => true]);
		$niCr = self::stubCls(AcmeNoInt::class, [$blk], ['final' => true, 'nonInt' => true]);
		$pxCr = self::stubCls($px, [$blk], ['ctor' => $badCtor]);
		$clnCr = self::stubCls($cln, [], ['ctor' => $okCtor, 'final' => true]);
		$pCr = self::createStub(ClassReflection::class); /** @var ClassReflection&Stub $pCr */
		$pCr->method('hasNativeMethod')->willReturnCallback(static fn(string $m):bool => 'afterexecute' === strtolower($m));
		$map = [AcmeBad::class => $blkCr, AcmeNoInt::class => $niCr, $px => $pxCr, $cln => $clnCr, $plg => $pCr];
		$rp->method('hasClass')->willReturnCallback(static fn(string $c):bool => isset($map[$c]));
		$rp->method('getClass')->willReturnCallback(static fn(string $c):ClassReflection => $map[$c]);
		$rule = new F($rp, '', [], static fn():array => [['vendor/acme/mod/etc/di.xml', $xml]]);
		$scope = self::createStub(Scope::class); /** @var Scope&Stub $scope */
		$badNode = new Class_('Bad', ['flags' => Class_::MODIFIER_FINAL, 'stmts' => [
			new ClassMethod('__construct', ['flags' => Class_::MODIFIER_PUBLIC])
			,new ClassMethod('execute', ['flags' => Class_::MODIFIER_FINAL | Class_::MODIFIER_PUBLIC])
			,new ClassMethod('helper', ['flags' => Class_::MODIFIER_FINAL | Class_::MODIFIER_PUBLIC | Class_::MODIFIER_STATIC])
		]]);
		$badNode->namespacedName = new Name(AcmeBad::class);
		self::assertCount(2, $rule->processNode($badNode, $scope));
		$pxNode = new Class_('Proxied', ['stmts' => [
			new ClassMethod('__construct', ['flags' => Class_::MODIFIER_FINAL | Class_::MODIFIER_PUBLIC])
			,new ClassMethod('run', ['flags' => Class_::MODIFIER_FINAL | Class_::MODIFIER_PUBLIC])
		]]);
		$pxNode->namespacedName = new Name($px);
		$pxErrs = $rule->processNode($pxNode, $scope);
		self::assertCount(2, $pxErrs);
		self::assertStringContainsString('Proxy', $pxErrs[1]->getMessage());
		$clnNode = new Class_('Clean', ['flags' => Class_::MODIFIER_FINAL]);
		$clnNode->namespacedName = new Name($cln);
		self::assertSame([], $rule->processNode($clnNode, $scope));
		$niNode = new Class_('NoInt', ['flags' => Class_::MODIFIER_FINAL]);
		$niNode->namespacedName = new Name(AcmeNoInt::class);
		self::assertSame([], $rule->processNode($niNode, $scope));
	}

	/**
	 * 2026-12-31
	 * "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
	 * https://github.com/dmitry-ai/harness/issues/1475
	 * 2027-01-01
	 * "Preserve Interface|Concrete unions in PhpStanRunner via BenevolentUnionType resolver":
	 * https://github.com/dmitry-ai/harness/issues/1618
	 * @override
	 * @see \PHPUnit\Framework\TestCase::setUpBeforeClass()
	 * @used-by \PHPUnit\Framework\TestCase::run()
	 */
	static function setUpBeforeClass():void {
		$v = str_replace('\\', '/', dirname((new RC(ClassLoader::class))->getFileName(), 2));
		if (is_file($phar = "{$v}/phpstan/phpstan/phpstan.phar")) {
			require_once "phar://{$phar}/vendor/autoload.php";
		}
		# 2027-01-01
		# "Split PHPStan bootstrap and stub into one-class PascalCase files":
		# https://github.com/dmitry-ai/harness/issues/1638
		require_once dirname(__DIR__) . '/PhpStanAutoloader.php';
	}

	/**
	 * 2027-01-01
	 * "Add Mage2ProCodegenFinalRule PHPStan rule for Magento di.xml interception":
	 * https://github.com/dmitry-ai/harness/issues/1649
	 * @used-by self::t10()
	 * @param string[] $parents
	 * @param array{ctor?: ExtendedMethodReflection, final?: bool, nonInt?: bool} $opts
	 */
	private static function stubCls(string $name, array $parents, array $opts = []):ClassReflection {
		$r = self::createStub(ClassReflection::class); /** @var ClassReflection&Stub $r */
		$r->method('getName')->willReturn($name);
		$r->method('isFinalByKeyword')->willReturn((bool)($opts['final'] ?? false));
		$r->method('isInterface')->willReturn(false);
		$r->method('isTrait')->willReturn(false);
		$r->method('isAbstract')->willReturn(false);
		$r->method('getParentClassesNames')->willReturn($parents);
		$r->method('getInterfaces')->willReturn([]);
		$nonInt = (bool)($opts['nonInt'] ?? false);
		$r->method('isSubclassOf')->willReturnCallback(static fn(string $c):bool => $nonInt && INonInt::class === $c);
		$ctor = $opts['ctor'] ?? null;
		$r->method('hasConstructor')->willReturn(null !== $ctor);
		if (null !== $ctor) {$r->method('getConstructor')->willReturn($ctor);}
		return $r;
	}

	/**
	 * 2027-01-01
	 * "Add Mage2ProCodegenFinalRule PHPStan rule for Magento di.xml interception":
	 * https://github.com/dmitry-ai/harness/issues/1649
	 * @used-by self::t10()
	 */
	private static function stubCtor(bool $isFinal, bool $isPublic):ExtendedMethodReflection {
		$r = self::createStub(ExtendedMethodReflection::class); /** @var ExtendedMethodReflection&Stub $r */
		$r->method('isFinalByKeyword')->willReturn($isFinal ? TrinaryLogic::createYes() : TrinaryLogic::createNo());
		$r->method('isFinal')->willReturn($isFinal ? TrinaryLogic::createYes() : TrinaryLogic::createNo());
		$r->method('isPublic')->willReturn($isPublic);
		return $r;
	}

	/**
	 * 2027-01-01
	 * "Preserve Interface|Concrete unions in PhpStanRunner via BenevolentUnionType resolver":
	 * https://github.com/dmitry-ai/harness/issues/1618
	 * @used-by self::t03()
	 */
	private static function stubObj(string $name, ?string $sub):ObjectType {
		$r = self::createStub(ObjectType::class); /** @var ObjectType&Stub $r */
		$r->method('getClassName')->willReturn($name);
		$r->method('equals')->willReturnCallback(static function($other) use($name):bool {
			return $other instanceof ObjectType && $name === $other->getClassName();
		});
		$r->method('isSuperTypeOf')->willReturnCallback(static function($other) use($name, $sub):TrinaryLogic {
			$hit = $other instanceof ObjectType && ($name === $other->getClassName() || $sub === $other->getClassName());
			return $hit ? TrinaryLogic::createYes() : TrinaryLogic::createNo();
		});
		return $r;
	}

	/**
	 * 2027-01-01
	 * "Extend Mage2ProPhpDocNodeVisitor for block-opening and scoped @var tags":
	 * https://github.com/dmitry-ai/harness/issues/1647
	 * @used-by self::t04()
	 * @used-by self::t05()
	 * @used-by self::t06()
	 * @used-by self::t07()
	 * @used-by self::t08()
	 * @used-by self::t09()
	 * @param \PhpParser\Node[] $stmts
	 * @return \PhpParser\Node[]
	 */
	private static function traverseAst(array $stmts):array {
		$tr = new NodeTraverser();
		$tr->addVisitor(new V());
		return $tr->traverse($stmts);
	}
}
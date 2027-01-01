<?php
# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Add Mage2ProCodegenFinalRule PHPStan rule for Magento di.xml interception":
# https://github.com/dmitry-ai/harness/issues/1649
namespace Df\Harness\PhpStan;
use DOMDocument;
use DOMElement;
use Magento\Framework\ObjectManager\NoninterceptableInterface as INonInt;
use PhpParser\Node;
use PhpParser\Node\Stmt\Class_;
use PHPStan\Analyser\Scope;
use PHPStan\Reflection\ClassReflection;
use PHPStan\Reflection\ReflectionProvider;
use PHPStan\Rules\Rule;
use PHPStan\Rules\RuleErrorBuilder;
if (interface_exists(Rule::class) && !class_exists(Mage2ProCodegenFinalRule::class, false)) {
	/**
	 * 2027-01-01
	 * "Add Mage2ProCodegenFinalRule PHPStan rule for Magento di.xml interception":
	 * https://github.com/dmitry-ai/harness/issues/1649
	 * @used-by scripts/Df/Apps/Magento/Php/Test/PhpStanBootstrap.php
	 * @used-by scripts/Df/Apps/Magento/Verify/PhpStanRunner.py
	 * @implements Rule<Class_>
	 */
	final class Mage2ProCodegenFinalRule implements Rule {
		/**
		 * 2027-01-01
		 * @used-by scripts/Df/Apps/Magento/Php/Test/PhpStanBootstrap.php
		 * @used-by scripts/Df/Apps/Magento/Verify/PhpStanRunner.py
		 * @param string[] $overlayDirs
		 */
		function __construct(ReflectionProvider $reflectionProvider, string $magentoRoot, array $overlayDirs = [], ?callable $xmlReader = null) {
			$this->_rp = $reflectionProvider;
			$this->_mRoot = rtrim(str_replace('\\', '/', $magentoRoot), '/');
			$this->_overlays = array_values(array_filter(array_map(static fn(string $d):string => rtrim(str_replace('\\', '/', $d), '/'), $overlayDirs)));
			$this->_xmlReader = $xmlReader;
		}

		/**
		 * 2027-01-01
		 * @override
		 * @see \PHPStan\Rules\Rule::getNodeType()
		 * @used-by \PHPStan\Rules\Registry::getRules()
		 */
		function getNodeType():string {return Class_::class;}

		/**
		 * 2027-01-01
		 * @override
		 * @see \PHPStan\Rules\Rule::processNode()
		 * @used-by \PHPStan\Analyser\FileAnalyser::analyseFile()
		 * @param Class_ $node
		 * @return \PHPStan\Rules\IdentifierRuleError[]
		 */
		function processNode(Node $node, Scope $scope):array {
			$r = [];
			$name = $node->namespacedName ? $node->namespacedName->toString() : null;
			if (null !== $name && !$node->isAbstract() && !preg_match('/(^|\\\\)Tests?(\\\\|$)/i', $name) && $this->_rp->hasClass($name)) {
				$cr = $this->_rp->getClass($name);
				if (!$cr->isInterface() && !$cr->isTrait() && !$cr->isAbstract() && !$cr->isSubclassOf(INonInt::class)) {
					$this->ensureIndex();
					$r = $this->checkClass($node, $cr);
				}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::processNode()
		 * @return \PHPStan\Rules\IdentifierRuleError[]
		 */
		private function checkClass(Class_ $node, ClassReflection $cr):array {
			$r = [];
			$name = $cr->getName();
			$nameL = strtolower($name);
			$chain = array_values(array_unique(array_merge([$name], $cr->getParentClassesNames(), array_keys($cr->getInterfaces()))));
			$pluginHits = [];
			foreach ($chain as $t) {
				foreach ($this->_plugins[strtolower($t)] ?? [] as $hit) {
					$pluginHits[] = $hit + ['target' => $t];
				}
			}
			$proxySrcs = $this->_proxies[$nameL] ?? [];
			$proxyReason = $proxySrcs ? "Magento 2 Proxy code generation extends it ({$proxySrcs[0]})" : null;
			$reason = $pluginHits
				? "{$pluginHits[0]['target']} is intercepted by plugin {$pluginHits[0]['plugin']} ({$pluginHits[0]['source']})"
				: $proxyReason
			;
			if (null !== $reason) {
				if ($cr->isFinalByKeyword()) {
					$r[] = RuleErrorBuilder::message(
						"Class {$name} cannot be final because {$reason}. Remove `final` and add `@final Unable to use the PHP «final» keyword here because of the M2 code generation.`"
					)->identifier('mage2pro.codegenFinalClass')->build();
				}
				if (null !== ($ctorNode = $node->getMethod('__construct'))) {
					if ($ctorNode->isFinal() || !$ctorNode->isPublic()) {
						$r[] = RuleErrorBuilder::message(
							"Constructor {$name}::__construct() cannot be final or non-public because {$reason}."
						)->identifier('mage2pro.codegenFinalCtor')->line($ctorNode->getStartLine())->build();
					}
				}
				elseif ($cr->hasConstructor()) {
					$ctor = $cr->getConstructor();
					$ctorFinal = method_exists($ctor, 'isFinalByKeyword') ? $ctor->isFinalByKeyword()->yes() : $ctor->isFinal()->yes();
					if ($ctorFinal || !$ctor->isPublic()) {
						$r[] = RuleErrorBuilder::message(
							"Constructor {$name}::__construct() cannot be final or non-public because {$reason}."
						)->identifier('mage2pro.codegenFinalCtor')->build();
					}
				}
				foreach ($node->getMethods() as $m) {
					$mn = $m->name->toString();
					if ($m->isFinal() && $m->isPublic() && !$m->isStatic() && '__construct' !== strtolower($mn) && 0 !== strpos($mn, '__')) {
						if (null !== $proxyReason) {
							$r[] = RuleErrorBuilder::message(
								"Method {$name}::{$mn}() cannot be final because {$proxyReason}; Magento 2 Proxy skips final methods."
							)->identifier('mage2pro.codegenFinalMethod')->line($m->getStartLine())->build();
						}
						elseif (null !== ($plg = $this->findPluginForMethod($pluginHits, $mn))) {
							$r[] = RuleErrorBuilder::message(
								"Method {$name}::{$mn}() cannot be final because plugin {$plg['plugin']} ({$plg['source']}) intercepts it; Magento 2 Interceptor silently skips final methods."
							)->identifier('mage2pro.codegenFinalMethod')->line($m->getStartLine())->build();
						}
					}
				}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::ensureIndex()
		 * @return list<array{0: string, 1: string}>
		 */
		private function collectDiXmlFiles():array {
			$files = [];
			$ovPkgs = [];
			foreach ($this->_overlays as $ov) {
				if (is_file("{$ov}/composer.json") && is_array($mf = @json_decode((string)@file_get_contents("{$ov}/composer.json"), true)) && !empty($mf['name'])) {
					$ovPkgs[strtolower((string)$mf['name'])] = true;
				}
				self::addModuleDiXmls($ov, 'overlay', $files);
			}
			if ('' !== $this->_mRoot) {
				self::addAreaDiXmls("{$this->_mRoot}/app/etc", 'app/etc', $files);
				foreach (glob("{$this->_mRoot}/app/code/*/*", GLOB_ONLYDIR) ?: [] as $mod) {
					$rel = ltrim(substr(str_replace('\\', '/', $mod), strlen($this->_mRoot)), '/');
					self::addModuleDiXmls($mod, $rel, $files);
				}
				foreach (glob("{$this->_mRoot}/vendor/*/*", GLOB_ONLYDIR) ?: [] as $pkgDir) {
					$norm = str_replace('\\', '/', $pkgDir);
					$rel = ltrim(substr($norm, strlen($this->_mRoot)), '/');
					$pkgName = strtolower(substr($rel, 7));
					if (!isset($ovPkgs[$pkgName])) {self::addModuleDiXmls($norm, $rel, $files);}
				}
			}
			return $files;
		}

		/**
		 * 2027-01-01
		 * @used-by self::processNode()
		 */
		private function ensureIndex():void {
			if (!$this->_indexed) {
				$this->_indexed = true;
				$state = ['plugins' => [], 'proxies' => [], 'vt' => []];
				if (null !== $this->_xmlReader) {
					foreach (($this->_xmlReader)() as [$rel, $raw]) {
						self::parseDiXmlRaw((string)$raw, (string)$rel, $state);
					}
				}
				else {
					foreach ($this->collectDiXmlFiles() as [$rel, $abs]) {
						if (false !== ($raw = @file_get_contents($abs)) && '' !== $raw) {
							self::parseDiXmlRaw($raw, $rel, $state);
						}
					}
				}
				foreach ($state['plugins'] as $tgt => $entries) {
					$res = strtolower(self::resolveVirtual($tgt, $state['vt']));
					foreach ($entries as $e) {
						$e['plugin'] = self::resolveVirtual($e['plugin'], $state['vt']);
						$this->_plugins[$res][] = $e;
					}
				}
				foreach ($state['proxies'] as $tgt => $srcs) {
					$res = strtolower(self::resolveVirtual($tgt, $state['vt']));
					foreach (array_unique($srcs) as $s) {$this->_proxies[$res][] = $s;}
				}
			}
		}

		/**
		 * 2027-01-01
		 * @used-by self::checkClass()
		 * @param list<array{plugin: string, source: string, target: string}> $hits
		 * @return array{plugin: string, source: string, target: string}|null
		 */
		private function findPluginForMethod(array $hits, string $method):?array {
			$r = null;
			$uc = ucfirst($method);
			foreach ($hits as $h) {
				if ($this->_rp->hasClass($h['plugin'])) {
					$pcr = $this->_rp->getClass($h['plugin']);
					if ($pcr->hasNativeMethod("before{$uc}") || $pcr->hasNativeMethod("around{$uc}") || $pcr->hasNativeMethod("after{$uc}")) {
						$r = $h;
						break;
					}
				}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::addModuleDiXmls()
		 * @used-by self::collectDiXmlFiles()
		 * @param list<array{0: string, 1: string}> $out
		 */
		private static function addAreaDiXmls(string $etcDir, string $relPfx, array &$out):void {
			if (is_file($f = "{$etcDir}/di.xml")) {$out[] = ["{$relPfx}/di.xml", $f];}
			foreach (glob("{$etcDir}/*/di.xml") ?: [] as $af) {
				$af = str_replace('\\', '/', $af);
				$area = basename(dirname($af));
				$out[] = ["{$relPfx}/{$area}/di.xml", $af];
			}
		}

		/**
		 * 2027-01-01
		 * @used-by self::collectDiXmlFiles()
		 * @param list<array{0: string, 1: string}> $out
		 */
		private static function addModuleDiXmls(string $modDir, string $relPfx, array &$out):void {
			if (is_dir($etc = "{$modDir}/etc")) {self::addAreaDiXmls($etc, "{$relPfx}/etc", $out);}
		}

		/**
		 * 2027-01-01
		 * @used-by self::parseDiXmlRaw()
		 * @param array{plugins: array<string, list<array{plugin: string, source: string}>>, proxies: array<string, list<string>>, vt: array<string, string>} $state
		 */
		private static function collectProxyRefs(string $text, string $rel, array &$state):void {
			if (false !== stripos($text, 'Proxy') && preg_match_all('/(?:^|[^\\\\A-Za-z0-9_])\\\\?([A-Za-z_][A-Za-z0-9_\\\\]+)\\\\Proxy(?:Deferred)?(?![\\\\A-Za-z0-9_])/', $text, $pm)) {
				foreach ($pm[1] as $pt) {$state['proxies'][strtolower(ltrim($pt, '\\'))][] = $rel;}
			}
		}

		/**
		 * 2027-01-01
		 * @used-by self::ensureIndex()
		 * @param array{plugins: array<string, list<array{plugin: string, source: string}>>, proxies: array<string, list<string>>, vt: array<string, string>} $state
		 */
		private static function parseDiXmlRaw(string $raw, string $rel, array &$state):void {
			if ('' !== $raw) {
				$prev = libxml_use_internal_errors(true);
				try {
					$dom = new DOMDocument();
					if ($dom->loadXML($raw, LIBXML_NONET | LIBXML_NOWARNING | LIBXML_NOERROR)) {
						foreach ($dom->getElementsByTagName('*') as $el) {
							foreach ($el->attributes as $attr) {self::collectProxyRefs($attr->value, $rel, $state);}
							foreach ($el->childNodes as $ch) {
								if (XML_TEXT_NODE === $ch->nodeType || XML_CDATA_SECTION_NODE === $ch->nodeType) {
									self::collectProxyRefs((string)$ch->nodeValue, $rel, $state);
								}
							}
						}
						foreach ($dom->getElementsByTagName('virtualType') as $el) {
							$vn = strtolower(ltrim(trim($el->getAttribute('name')), '\\'));
							$vt = ltrim(trim($el->getAttribute('type')), '\\');
							if ('' !== $vn && '' !== $vt) {$state['vt'][$vn] = $vt;}
						}
						foreach ($dom->getElementsByTagName('type') as $el) {
							$tn = strtolower(ltrim(trim($el->getAttribute('name')), '\\'));
							if ('' === $tn) {continue;}
							foreach ($el->childNodes as $ch) {
								if ($ch instanceof DOMElement && 'plugin' === $ch->localName) {
									$dis = strtolower(trim($ch->getAttribute('disabled')));
									$pt = ltrim(trim($ch->getAttribute('type')), '\\');
									if ('true' !== $dis && '1' !== $dis && '' !== $pt) {
										$state['plugins'][$tn][] = ['plugin' => $pt, 'source' => $rel];
									}
								}
							}
						}
					}
				}
				finally {
					libxml_clear_errors();
					libxml_use_internal_errors($prev);
				}
			}
		}

		/**
		 * 2027-01-01
		 * @used-by self::ensureIndex()
		 * @param array<string, string> $vtMap
		 */
		private static function resolveVirtual(string $name, array $vtMap):string {
			$cur = ltrim($name, '\\');
			$seen = [];
			while (isset($vtMap[$low = strtolower($cur)]) && !isset($seen[$low])) {
				$seen[$low] = true;
				$cur = $vtMap[$low];
			}
			return $cur;
		}

		/**
		 * 2027-01-01
		 * @used-by self::ensureIndex()
		 * @var bool
		 */
		private $_indexed = false;

		/**
		 * 2027-01-01
		 * @used-by self::__construct()
		 * @used-by self::collectDiXmlFiles()
		 * @var string
		 */
		private $_mRoot = '';

		/**
		 * 2027-01-01
		 * @used-by self::__construct()
		 * @used-by self::collectDiXmlFiles()
		 * @var string[]
		 */
		private $_overlays = [];

		/**
		 * 2027-01-01
		 * @used-by self::checkClass()
		 * @used-by self::ensureIndex()
		 * @var array<string, list<array{plugin: string, source: string}>>
		 */
		private $_plugins = [];

		/**
		 * 2027-01-01
		 * @used-by self::checkClass()
		 * @used-by self::ensureIndex()
		 * @var array<string, list<string>>
		 */
		private $_proxies = [];

		/**
		 * 2027-01-01
		 * @used-by self::__construct()
		 * @used-by self::findPluginForMethod()
		 * @used-by self::processNode()
		 * @var ReflectionProvider
		 */
		private $_rp;

		/**
		 * 2027-01-01
		 * @used-by self::__construct()
		 * @used-by self::ensureIndex()
		 * @var callable|null
		 */
		private $_xmlReader = null;
	}
}
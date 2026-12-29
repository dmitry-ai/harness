# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Gate.NonPySymbolScanner import NonPySymbolScanner
from Df.Harness.Xref.Java.Graph import Graph as JavaGraph
from Df.Harness.Xref.Java.Model import Model as JavaModel
from Df.Harness.Xref.Js.Graph import Graph as JsGraph
from Df.Harness.Xref.Js.Model import Model as JsModel
import tempfile
import time
import unittest
# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
class T13(unittest.TestCase):
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		files = {
			'adapter.js': 'class Adapter {\n\tcreateProject() {}\n\theaders() {}\n\topenSettings() {}\n\tselection() {}\n}\nconst createAdapter = () => new Adapter();\nmodule.exports = createAdapter;\n'
			,'dialogs.js': 'class Dialogs {\n\tconstructor(view) { Object.assign(this, {view}); }\n\topenCreate() { this.view.adapter.createProject(); this.view.getFolder(); }\n}\nmodule.exports = {Dialogs};\n'
			,'menu.js': 'const openCtx = (e, {view}) => { const v = view || null; v.adapter.openSettings(); };\nclass Menus {\n\tconstructor(view) { this.view = view; }\n\topenMenu() { const v = this.view; v.dialogs.openCreate(); v.adapter?.selection?.(); openCtx(null, {view: this.view}); }\n}\nmodule.exports = {Menus, openCtx};\n'
			,'view.js': "const createAdapter = require('./adapter');\nconst {Dialogs} = require('./dialogs');\nconst {Menus} = require('./menu');\nclass View {\n\tconstructor(opts = {}) {\n\t\tObject.assign(this, {dialogs: new Dialogs(this), menus: new Menus(this)});\n\t\tthis.adapter = opts.adapter || createAdapter();\n\t}\n\tgetFolder() {}\n}\nmodule.exports = {View};\n"
			,'noise.js': 'function unrelated(fn, res) { fn.bind(null); res.headers.get("x"); }\n'
		}
		used = self._js_graph(files)
		self.assertIn('dialogs.js::Dialogs#openCreate', used.get('adapter.js::Adapter#createProject', set()))
		self.assertIn('dialogs.js::Dialogs#openCreate', used.get('view.js::View#getFolder', set()))
		self.assertIn('menu.js::Menus#openMenu', used.get('dialogs.js::Dialogs#openCreate', set()))
		self.assertIn('menu.js::Menus#openMenu', used.get('adapter.js::Adapter#selection', set()))
		self.assertIn('menu.js::openCtx', used.get('adapter.js::Adapter#openSettings', set()))
		self.assertNotIn('noise.js::unrelated', used.get('adapter.js::Adapter#headers', set()))
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		files = {
			'repo.js': 'class Repo {\n\tupsert() {}\n}\nclass Prov {\n\tconstructor({repository = new Repo()} = {}) { this.repository = repository; }\n\tadd() { this.repository.upsert(); }\n}\n'
			,'guard.js': 'class Guard {\n\tgetFlag() { return true; }\n\tpatch() { const guard = this; return {get() { return guard.getFlag(); }}; }\n}\n'
			,'client.js': 'class Client {\n\tstatic async open() { return new Client(); }\n\tasync evalInspector() {}\n}\nasync function run() { const c = await Client.open(); await c.evalInspector(); }\n'
			,'proxy.js': 'class Rpc {\n\trpc() {}\n}\nconst makeRpc = () => new Rpc();\nclass Proxy {\n\tensure() { const s = {adapter: null}; s.adapter = makeRpc(); return s; }\n\tcallRpc() { const s = this.ensure(); return s.adapter.rpc(); }\n}\n'
		}
		used = self._js_graph(files)
		self.assertIn('repo.js::Prov#add', used.get('repo.js::Repo#upsert', set()))
		self.assertIn('guard.js::Guard#patch', used.get('guard.js::Guard#getFlag', set()))
		self.assertIn('client.js::run', used.get('client.js::Client#evalInspector', set()))
		self.assertIn('proxy.js::Proxy#callRpc', used.get('proxy.js::Rpc#rpc', set()))
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		files = {
			'mod.js': 'class Builder {\n\tbuild() {}\n}\nmodule.exports = {Builder};\n'
			,'oauth.js': 'class OAuth {\n\tpoll() {}\n}\nmodule.exports = {OAuth};\n'
			,'rt.js': 'const makeRt = () => ({});\nconst rendererSource = () => "";\nObject.assign(makeRt, {rendererSource});\nmodule.exports = makeRt;\n'
			,'svc.js': 'class Service {\n\twork() {}\n}\n/** @param {Service} svc */\nfunction callSvc(svc) { svc.work(); }\nfunction typedVar(x) { /** @type {Service} */ const s = x; s.work(); }\nlet shared = null;\nfunction init() { shared = new Service(); }\nfunction useShared() { shared.work(); }\n'
			,'app.test.js': "const mod = require('./mod');\nconst makeRt = require('./rt');\nfunction runCase() {\n\tconst {OAuth} = require('./oauth');\n\tconst o = new OAuth();\n\to.poll();\n\tconst b = new mod.Builder();\n\tb.build();\n\tmakeRt.rendererSource();\n}\n"
		}
		used = self._js_graph(files)
		self.assertIn('app.test.js::runCase', used.get('oauth.js::OAuth#poll', set()))
		self.assertIn('app.test.js::runCase', used.get('mod.js::Builder#build', set()))
		self.assertIn('app.test.js::runCase', used.get('rt.js::rendererSource', set()))
		self.assertIn('svc.js::callSvc', used.get('svc.js::Service#work', set()))
		self.assertIn('svc.js::typedVar', used.get('svc.js::Service#work', set()))
		self.assertIn('svc.js::useShared', used.get('svc.js::Service#work', set()))
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		files = {
			'spread.js': 'class Mgr {\n\tload() { return []; }\n\tlistAll(a = 1, b = {}) { return [...this.load()]; }\n}\nif (module === require.main) {\n\tconst m = new Mgr();\n\tm.listAll();\n}\n'
		}
		used = self._js_graph(files)
		self.assertIn('spread.js::Mgr#listAll', used.get('spread.js::Mgr#load', set()))
		self.assertIn('spread.js::*module*', used.get('spread.js::Mgr#listAll', set()))
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		files = {
			'svc.js': 'class Service {\n\trun() {}\n}\nmodule.exports = {Service};\n'
			,'app.js': "function unrelated() {\n\tconst {Service} = require('./svc');\n\tconst item = new Service();\n\treturn item;\n}\nfunction consume(item) { item.run(); }\nitem.run();\n"
			,'cyc.js': 'class A extends B {}\nclass B extends A {}\nfunction go() { const a = new A(); a.missing(); }\n'
			,'cmp.js': 'class B {\n\tping() {}\n}\nlet shared = null;\nclass C {\n\tconstructor(b) { if (this.a === b) { this.a.ping(); } }\n}\nfunction cmpFn(b) { if (shared === b) { shared.ping(); } }\nfunction feed() { const b = new B(); new C(b); cmpFn(b); }\n'
			,'rt.js': 'const makeRt = () => ({});\nconst rendererSource = () => "";\nObject.assign(makeRt, {rendererSource});\nmodule.exports = makeRt;\n'
		}
		used = self._js_graph(files)
		self.assertNotIn('app.js::consume', used.get('svc.js::Service#run', set()))
		self.assertNotIn('app.js::*module*', used.get('svc.js::Service#run', set()))
		self.assertNotIn('cmp.js::C#constructor', used.get('cmp.js::B#ping', set()))
		self.assertNotIn('cmp.js::cmpFn', used.get('cmp.js::B#ping', set()))
		self.assertNotIn('rt.js::*module*', used.get('rt.js::rendererSource', set()))
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		files = {
			'core.js': 'class Adapter {\n\trun() {}\n}\nconst make = () => new Adapter();\nmodule.exports = {Adapter, make};\n'
			,'barrel.js': "const {Adapter} = require('./core');\nmodule.exports = {Adapter};\n"
			,'esm.mjs': "export {Adapter} from './core';\n"
			,'fake.js': "function f() { const msg = 'Adapter'; return require('./core')['other']; }\n"
			,'use.mjs': "import {Adapter as EsmA} from './esm';\nconst {Adapter} = require('./barrel');\nconst {Adapter: FakeA} = require('./fake');\nconst mod = require('./core');\nfunction okUse() { new Adapter().run(); new EsmA().run(); const x = mod.make(); x.run(); }\nfunction fakeUse() { new FakeA().run(); }\n"
			,'ret.js': 'class Wrong { bad() {} }\nclass Right { ok() {} }\nfunction outer() { const cb = () => { return new Wrong(); }; return new Right(); }\nfunction callOuter() { const x = outer(); x.ok(); x.bad(); }\nfunction tern(w, flag) { const a = w || flag ? new Right() : null; a.ok(); a.bad(); }\nfunction feed() { tern(new Wrong(), true); }\n'
		}
		used = self._js_graph(files)
		self.assertIn('use.mjs::okUse', used.get('core.js::Adapter#run', set()))
		self.assertIn('use.mjs::okUse', used.get('core.js::make', set()))
		self.assertNotIn('use.mjs::fakeUse', used.get('core.js::Adapter#run', set()))
		self.assertIn('ret.js::callOuter', used.get('ret.js::Right#ok', set()))
		self.assertNotIn('ret.js::callOuter', used.get('ret.js::Wrong#bad', set()))
		self.assertIn('ret.js::tern', used.get('ret.js::Right#ok', set()))
		self.assertNotIn('ret.js::tern', used.get('ret.js::Wrong#bad', set()))
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		files = {
			'asi.js': 'class A { a() {} }\nclass B { b() {} }\nconst mkA = () => new A()\nclass C {\n\tconstructor(x) {\n\t\tthis.a = x\n\t\tthis.b = new B()\n\t}\n\tuse() { this.a.a(); this.b.b() }\n}\nfunction f() {\n\tconst a = mkA()\n\tconst b = new B()\n\ta.a()\n\tb.b()\n}\nfunction init() { new C(new A()) }\n'
			,'typed.ts': 'class Adapter { run() {} }\nfunction byParam(a: Adapter) { a.run(); }\nfunction byVar(raw: unknown) {\n\tconst b: Adapter = raw;\n\tb.run();\n\tconst c: Adapter = new Adapter();\n\tc.run();\n}\n'
		}
		used = self._js_graph(files)
		self.assertIn('asi.js::f', used.get('asi.js::A#a', set()))
		self.assertIn('asi.js::f', used.get('asi.js::B#b', set()))
		self.assertIn('asi.js::C#use', used.get('asi.js::A#a', set()))
		self.assertIn('asi.js::C#use', used.get('asi.js::B#b', set()))
		self.assertIn('typed.ts::byParam', used.get('typed.ts::Adapter#run', set()))
		self.assertIn('typed.ts::byVar', used.get('typed.ts::Adapter#run', set()))
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		files = {
			'p/Adapter.java': 'package p;\npublic class Adapter {\n\tpublic void run() {}\n\tpublic static Adapter make() { return new Adapter(); }\n}\n'
			,'p/Mode.java': 'package p;\npublic enum Mode {\n\tFAST;\n\tpublic Adapter adapter;\n\tpublic void modeOp() {}\n}\n'
			,'p/Outer.java': 'package p;\nimport static p.Adapter.make;\npublic class Outer {\n\tprivate Adapter field;\n\tpublic Adapter outerMake() { return field; }\n\tpublic class Inner {\n\t\tpublic void useField() { field.run(); }\n\t\tpublic void useEnclosingCall() { var a = outerMake(); a.run(); }\n\t}\n\tpublic void useStatic() { var a = make(); a.run(); }\n\tpublic void useLambdaCast(java.util.List<Object> xs) { xs.forEach(raw -> ((Adapter) raw).run()); }\n\tpublic void useEnumField() { Mode.FAST.adapter.run(); Mode.FAST.modeOp(); }\n\tpublic void useVarCast(Object raw) { var a = (Adapter) raw; a.run(); }\n\tpublic void useArray(Adapter[] arr) { arr.run(); }\n}\n'
		}
		_, used = self._java_index_and_graph(files)
		callers = used.get('p.Adapter#run()', set())
		self.assertTrue({'p.Outer.Inner#useField()', 'p.Outer.Inner#useEnclosingCall()', 'p.Outer#useStatic()', 'p.Outer#useLambdaCast(List)', 'p.Outer#useEnumField()', 'p.Outer#useVarCast(Object)'}.issubset(callers))
		self.assertIn('p.Outer#useEnumField()', used.get('p.Mode#modeOp()', set()))
		self.assertNotIn('p.Outer#useArray(Adapter[])', callers)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		cmp_lines = '\n'.join((f'\t\tif (a < {k}) {{ n += 1; }}' for k in range(200)))
		files = {'p/Big.java': f'package p;\npublic class Big {{\n\tpublic int f(int a) {{\n\t\tint n = 0;\n{cmp_lines}\n\t\treturn n;\n\t}}\n}}\n'}
		idx = JavaModel(Path('__virtual__'), overrides_map=files).build_repo_index()
		t0 = time.perf_counter()
		JavaGraph(idx).build()
		self.assertLess(time.perf_counter() - t0, 0.05)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		files = {
			'leak.js': 'class Foo { run() {} }\nfunction helper(x = new Foo()) {}\nfunction other(x) { x.run(); }\n'
			,'btn.js': 'class Btn { click() {} }\nfunction mkBtn() { const o = {class: "btn"}; return new Btn(o); }\nfunction useBtn(x) { const b = mkBtn(); return (x || b).click(); }\n'
			,'chain.js': 'class B { ping() {} }\nclass A { ping() {} getB() { return new B(); } }\nclass Client { static open() { return new Client(); } run() {} }\nfunction useChain(foo) { const b = new A().getB(); b.ping(); const x = foo.Client.open(); x.run(); }\n'
			,'base.js': 'class Base { op() {} }\nmodule.exports = {Base};\n'
			,'barrel.js': "const {Base} = require('./base');\nmodule.exports = {Base};\n"
			,'sub.js': "const {Base} = require('./barrel');\nclass Sub extends Base { op() {} }\n"
		}
		with tempfile.TemporaryDirectory() as td:
			idx = JsModel(Path(td), overrides_map=files).build_repo_index()
			used = JsGraph(idx).build()
			ov = JsGraph.find_overridden_method(idx['files']['sub.js'], idx['files']['sub.js']['defs'][0], idx)
		self.assertNotIn('leak.js::other', used.get('leak.js::Foo#run', set()))
		self.assertIn('btn.js::useBtn', used.get('btn.js::Btn#click', set()))
		self.assertIn('chain.js::useChain', used.get('chain.js::B#ping', set()))
		self.assertNotIn('chain.js::useChain', used.get('chain.js::A#ping', set()))
		self.assertNotIn('chain.js::useChain', used.get('chain.js::Client#run', set()))
		self.assertEqual('base.js::Base#op', ov)
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		files = {
			'p/Adapter.java': 'package p;\npublic class Adapter { public Object run() { return this; } }\n'
			,'p/Mode.java': 'package p;\npublic enum Mode { FAST; public String name; public boolean isEmpty() { return false; } }\n'
			,'p/Use.java': 'package p;\npublic class Use {\n\tpublic Object retCast(Object raw) { return ((Adapter) raw).run(); }\n\tpublic boolean enumStr() { return Mode.FAST.name.isEmpty(); }\n}\n'
		}
		idx, used = self._java_index_and_graph(files)
		self.assertIn('p.Use#retCast(Object)', used.get('p.Adapter#run()', set()))
		self.assertNotIn('p.Use#enumStr()', used.get('p.Mode#isEmpty()', set()))
		self.assertIn('_java_res', idx)
		r0 = idx['_java_res']
		JavaGraph.find_overridden_method(idx['files']['p/Use.java'], idx['files']['p/Use.java']['defs'][0], idx)
		self.assertIs(r0, idx['_java_res'])
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		files = {
			'lazy.js': 'class LazyCls { ping() {} }\nmodule.exports = {LazyCls};\n'
			,'index.js': "for (const k of ['LazyCls']) { Object.defineProperty(exports, k, {get: () => require('./lazy')[k]}); }\n"
			,'sub.js': "const {LazyCls} = require('./index');\nclass Sub extends LazyCls { ping() { super.ping(); } }\nfunction run() { const s = new Sub(); s.ping(); }\n"
		}
		used = self._js_graph(files)
		self.assertIn('sub.js::Sub#ping', used.get('lazy.js::LazyCls#ping', set()))
		self.assertIn('sub.js::run', used.get('sub.js::Sub#ping', set()))
	# 2026-12-28
	# "Extract Java EnumConstScanner to harden Java CODE-4 checks":
	# https://github.com/dmitry-ai/harness/issues/1167
	# @used-by :mod:`unittest`
	# @uses :class:`Df.Harness.Xref.Java.EnumConstScanner.EnumConstScanner`
	def t15(self) -> None:
		files = {
			'p/Adapter.java': 'package p;\npublic class Adapter { public void run() {} }\n'
			,'p/Api.java': 'package p;\npublic interface Api { int apply(int x); }\n'
			,'p/Calc.java': 'package p;\npublic enum Calc implements Api {\n\t@Deprecated SUM(1) {\n\t\t@Override\n\t\tpublic int apply(int x) { return x; }\n\t\tvoid helper(Adapter a) { a.run(); }\n\t};\n\tCalc(int k) {}\n\tpublic void after() {}\n}\n'
		}
		idx, used = self._java_index_and_graph(files)
		self.assertIn('p.Calc.SUM', idx['types'])
		self.assertEqual(['Calc', 'Api'], idx['types']['p.Calc.SUM']['bases'])
		self.assertTrue(idx['types']['p.Calc.SUM']['is_anon'])
		self.assertIn('p.Calc', used.get('p.Adapter#run()', set()))
		self.assertIn('p.Calc', used.get('p.Api#apply(int)', set()))
		self.assertIn('p.Calc#after()', idx['symbols'])
		self.assertNotIn('Calc.SUM', NonPySymbolScanner.build_info('p/Calc.java', files['p/Calc.java'], '.java')['symbols'])
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		files = {
			'p/Adapter.java': 'package p;\nimport java.util.Optional;\npublic class Adapter {\n\tpublic void run() {}\n\tpublic static Optional<Adapter> tryBind() { return Optional.of(new Adapter()); }\n\tpublic static Adapter shared() { return new Adapter(); }\n}\n'
			,'p/Caller.java': 'package p;\npublic class Caller {\n\tpublic void directChain() { Adapter.shared().run(); }\n\tpublic void optChain() { Adapter.tryBind().orElseThrow().run(); }\n\tpublic void varNew() { var a = new Adapter(); a.run(); }\n\tpublic void varFactory() { var a = Adapter.shared(); a.run(); }\n\tpublic void varOpt() { var opt = Adapter.tryBind(); var a = opt.orElse(null); a.run(); }\n}\n'
		}
		idx, used = self._java_index_and_graph(files)
		by_name = {d['name']: d for d in idx['files']['p/Adapter.java']['defs']}
		self.assertEqual('Optional<Adapter>', by_name['tryBind']['return_type'])
		self.assertEqual('Adapter', by_name['shared']['return_type'])
		callers = used.get('p.Adapter#run()', set())
		self.assertTrue({'p.Caller#directChain()', 'p.Caller#optChain()', 'p.Caller#varNew()', 'p.Caller#varFactory()', 'p.Caller#varOpt()'}.issubset(callers))
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		files = {
			'p/Bridge.java': 'package p;\nimport java.lang.reflect.Method;\npublic class Bridge {\n\tpublic interface Handler { long onMessage(int msg); }\n\tpublic interface Api { boolean allow(int msg); }\n\tpublic static final class Reflective {\n\t\tpublic static Api bind() { return null; }\n\t\tprivate static Object invoke(Method m, Object t) { return null; }\n\t}\n}\n'
			,'p/FakeApi.java': 'package p;\npublic class FakeApi {\n\tBridge.Handler handler;\n\tpublic void invalidate() {}\n}\n'
			,'p/Use.java': 'package p;\nimport java.lang.reflect.Method;\npublic class Use {\n\tpublic void nestedAndField(FakeApi fa, Object raw) {\n\t\tBridge.Api api = Bridge.Reflective.bind();\n\t\tapi.allow(1);\n\t\tfa.handler.onMessage(2);\n\t\t((FakeApi) raw).invalidate();\n\t}\n\tpublic void reflectNoise(Method m, Object t) throws Exception { m.invoke(t); }\n}\n'
		}
		_, used = self._java_index_and_graph(files)
		self.assertIn('p.Use#nestedAndField(FakeApi, Object)', used.get('p.Bridge.Reflective#bind()', set()))
		self.assertIn('p.Use#nestedAndField(FakeApi, Object)', used.get('p.Bridge.Api#allow(int)', set()))
		self.assertIn('p.Use#nestedAndField(FakeApi, Object)', used.get('p.Bridge.Handler#onMessage(int)', set()))
		self.assertIn('p.Use#nestedAndField(FakeApi, Object)', used.get('p.FakeApi#invalidate()', set()))
		self.assertNotIn('p.Use#reflectNoise(Method, Object)', used.get('p.Bridge.Reflective#invoke(Method, Object)', set()))
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`T13.t10()`
	# @used-by :meth:`T13.t13()`
	# @used-by :meth:`T13.t15()`
	# @used-by :meth:`T13.t4()`
	# @used-by :meth:`T13.t5()`
	def _java_index_and_graph(self, files: dict[str, str]) -> tuple[dict, dict[str, set[str]]]:
		with tempfile.TemporaryDirectory() as td:
			idx = JavaModel(Path(td), overrides_map=files).build_repo_index()
			return (idx, JavaGraph(idx).build())
	# 2026-12-26 "Implement sound lexical type inference for polyglot Xref graphs": https://github.com/dmitry-ai/harness/issues/949
	# @used-by :meth:`T13.t1()`
	# @used-by :meth:`T13.t14()`
	# @used-by :meth:`T13.t2()`
	# @used-by :meth:`T13.t3()`
	# @used-by :meth:`T13.t6()`
	# @used-by :meth:`T13.t7()`
	# @used-by :meth:`T13.t8()`
	# @used-by :meth:`T13.t9()`
	def _js_graph(self, files: dict[str, str]) -> dict[str, set[str]]:
		with tempfile.TemporaryDirectory() as td:
			idx = JsModel(Path(td), overrides_map=files).build_repo_index()
			return JsGraph(idx).build()

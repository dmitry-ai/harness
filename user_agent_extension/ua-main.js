// 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
// 2026-12-14 "Implement multi-profile Chrome 139 MV3 User-Agent and Client Hints extension": https://github.com/dmitry-ai/harness/issues/730
(() => {
	const DEFAULT_FULL = '159.0.8154.59';
	const EVENT_NAME = '__harness_ua_sync';
	const SUFFIX = '(Dmitrii Fediuk)';
	const VERSION_RE = /^\d+\.\d+\.\d+\.\d+$/;
	const state = {appVersion: '', ua: '', uaData: null};
	const applyVersion = fullVersion => {
		const clean = VERSION_RE.test(String(fullVersion || '').trim()) ? String(fullVersion).trim() : DEFAULT_FULL;
		const major = clean.split('.')[0];
		const brands = Object.freeze([
			Object.freeze({brand: 'Chromium', version: major}),
			Object.freeze({brand: 'Google Chrome', version: major}),
			Object.freeze({brand: 'Not;A=Brand', version: '99'})
		]);
		const fullVersionList = Object.freeze([
			Object.freeze({brand: 'Chromium', version: clean}),
			Object.freeze({brand: 'Google Chrome', version: clean}),
			Object.freeze({brand: 'Not;A=Brand', version: '99.0.0.0'})
		]);
		// 2026-12-14 "Harden user_agent_extension for standalone unpacked installation without CLI flags": https://github.com/dmitry-ai/harness/issues/736
		state.appVersion = `5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${major}.0.0.0 Safari/537.36 ${SUFFIX}`;
		state.ua = `Mozilla/${state.appVersion}`;
		state.uaData = Object.freeze({
			brands,
			mobile: false,
			platform: 'Windows',
			toJSON: () => ({brands, mobile: false, platform: 'Windows'}),
			getHighEntropyValues: async hints => {
				const table = {
					architecture: 'x86',
					bitness: '64',
					brands,
					formFactors: ['Desktop'],
					fullVersionList,
					mobile: false,
					model: '',
					platform: 'Windows',
					platformVersion: '10.0.0',
					uaFullVersion: clean,
					wow64: false
				};
				const r = {brands, mobile: false, platform: 'Windows'};
				for (const h of Array.isArray(hints) ? hints : []) {
					if (h in table) {
						r[h] = table[h];
					}
				}
				return r;
			}
		});
	};
	applyVersion(DEFAULT_FULL);
	const proto = Object.getPrototypeOf(navigator) || Navigator.prototype;
	// 2026-12-14 "Harden user_agent_extension for standalone unpacked installation without CLI flags": https://github.com/dmitry-ai/harness/issues/736
	Object.defineProperty(proto, 'appVersion', {configurable: true, get: () => state.appVersion});
	Object.defineProperty(proto, 'userAgent', {configurable: true, get: () => state.ua});
	Object.defineProperty(proto, 'userAgentData', {configurable: true, get: () => state.uaData});
	window.addEventListener(EVENT_NAME, e => {
		const ver = e && e.detail && 'string' === typeof e.detail.version ? e.detail.version : '';
		if (VERSION_RE.test(ver)) {
			applyVersion(ver);
		}
	});
})();

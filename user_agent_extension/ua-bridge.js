// 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
// 2026-12-14 "Implement multi-profile Chrome 139 MV3 User-Agent and Client Hints extension": https://github.com/dmitry-ai/harness/issues/730
(() => {
	const EVENT_NAME = '__harness_ua_sync';
	const VERSION_RE = /^\d+\.\d+\.\d+\.\d+$/;
	const emit = value => {
		const clean = String(value || '').trim();
		if (VERSION_RE.test(clean)) {
			window.dispatchEvent(new CustomEvent(EVENT_NAME, {detail: {version: clean}}));
		}
	};
	chrome.storage.local.get('stableVersion').then(res => {
		if (res && 'string' === typeof res.stableVersion) {
			emit(res.stableVersion);
		}
	}).catch(() => null);
	chrome.storage.onChanged.addListener((changes, area) => {
		if ('local' === area && changes && changes.stableVersion && 'string' === typeof changes.stableVersion.newValue) {
			emit(changes.stableVersion.newValue);
		}
	});
})();

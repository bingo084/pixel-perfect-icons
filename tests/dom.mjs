import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';

const { Window } = await import(process.env.HAPPY_DOM_MODULE || 'happy-dom');
const root = path.resolve(import.meta.dirname, '..');
const html = await fs.readFile(path.join(root, 'dist/webui-preview.html'), 'utf8');
const catalog = JSON.parse(await fs.readFile(path.join(root, 'build/module/webroot/catalog.json'), 'utf8'));
const inventory = JSON.parse(await fs.readFile(path.join(root, '.cache/inventory.json'), 'utf8'));
const expectedReplaced = catalog.apps.length;
const expectedAll = new Set([...inventory.apps, ...catalog.apps, ...catalog.themed].map(app => app.package)).size;
const waitFor = async condition => {
  for (let i = 0; i < 150; i++) {
    if (condition()) return;
    await new Promise(resolve => setTimeout(resolve, 10));
  }
  throw new Error('UI update timed out');
};

async function open(transform = source => source) {
  const window = new Window({ url: 'https://preview.invalid/', settings: { disableJavaScriptEvaluation: true } });
  window.document.write(html);
  const code = window.document.querySelector('script[nonce]').textContent;
  window.happyDOM.settings.disableJavaScriptEvaluation = false;
  window.eval(transform(code));
  return window;
}

const window = await open(code => code.replace('const sdk =', 'window.PCI_STATUS_HOLD = true;\nconst sdk ='));
const document = window.document;
const $ = selector => document.querySelector(selector);
const search = term => {
  $('#search').value = term;
  $('#search').dispatchEvent(new window.Event('input'));
};
try {
  await waitFor(() => document.querySelectorAll('.app-row').length === expectedReplaced);
  await waitFor(() => Boolean(window.PCI_PENDING_STATUS));
  const initialStatus = window[window.PCI_PENDING_STATUS];
  const initialStatusId = window.PCI_PENDING_STATUS;
  assert.deepEqual(Array.from(window.PCI_CALLS, c => c.split(' ').at(-1)), ['packages', 'status']);
  assert.equal(document.querySelectorAll('.comparison').length, expectedReplaced);
  assert.equal($('[aria-selected=true]').dataset.filter, 'replaced');
  assert.equal($('.app-reason').textContent, '移除营销装饰 · 补全计划');
  search('百度网盘');
  assert.equal(document.querySelectorAll('.app-row').length, 1);
  assert.equal($('.app-name').textContent, '百度网盘');
  assert.equal(document.querySelectorAll('.comparison > .icon img').length, 2);
  search('拼多多');
  assert.equal(document.querySelectorAll('.app-row').length, 1);
  assert.equal($('.app-reason').textContent, '移除营销装饰 · 补全计划');
  assert.equal(document.querySelectorAll('.comparison > .icon img').length, 2);
  search('闲鱼');
  assert.equal(document.querySelectorAll('.app-row').length, 1);
  assert.equal($('.app-reason').textContent, '适配自适应图标 · 补全计划');
  assert.equal(document.querySelectorAll('.comparison > .icon img').length, 2);
  for (const name of ['招商银行', '高德地图', 'QQ']) {
    search(name);
    assert.equal(document.querySelectorAll('.app-row').length, 1);
    assert.equal($('.app-reason').textContent, '适配自适应图标 · 补全计划');
    assert.equal(document.querySelectorAll('.comparison > .icon img').length, 2);
  }
  search('');
  $('[data-mode=themed]').click();
  assert.equal(document.querySelectorAll('.app-row').length, catalog.themed.length);
  assert.equal($('[data-mode=themed]').getAttribute('aria-pressed'), 'true');
  search('Dead Cells');
  assert.equal(document.querySelectorAll('.comparison > .icon img').length, 2);
  assert.match($('.app-reason').textContent, /Monocons/);
  search('');
  $('[data-mode=color]').click();
  assert.equal(document.querySelectorAll('.app-row').length, expectedReplaced);
  $('#tab-untouched').click();
  assert.ok(document.querySelectorAll('.untouched-row').length > 0);
  assert.equal($('#comparison-label').hidden, false);
  for (const row of document.querySelectorAll('.untouched-row')) {
    assert.deepEqual(Array.from(row.children, node => node.className), ['app-info', 'comparison']);
    assert.equal(row.querySelectorAll('.comparison > .icon').length, 2);
    assert.equal(row.querySelector('.icon-empty').textContent, '—');
    assert.equal(row.querySelector('.arrow').textContent, '');
    assert.equal(row.querySelector('.status').textContent, '未适配');
    assert.equal(row.querySelector('.app-reason'), null);
  }
  search('网易云');
  assert.equal(document.querySelectorAll('.app-row').length, 1);
  assert.equal(document.querySelectorAll('.reason-button').length, 0);
  search('not-an-installed-app');
  assert.equal($('#empty').hidden, false);
  search('');
  $('#tab-all').click();
  assert.equal(document.querySelectorAll('.app-row').length, expectedAll);
  for (const row of document.querySelectorAll('.app-row')) {
    assert.deepEqual(Array.from(row.children, node => node.className), ['app-info', 'comparison']);
    assert.equal(row.querySelectorAll('.comparison > .icon').length, 2);
  }
  search('com.taobao.taobao');
  assert.equal($('.app-name').textContent, '淘宝');
  assert.equal(document.querySelectorAll('.app-row').length, 1);
  search('');
  $('#tab-replaced').dispatchEvent(new window.KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
  assert.equal($('[aria-selected=true]').dataset.filter, 'inactive');
  assert.equal($('#empty-message').textContent, '正在检查覆盖状态…');
  window.PCI_CLEAR_HOLD = true;
  $('#clear-cache').click();
  $('#clear-cache').click();
  assert.equal($('#clear-cache').disabled, true);
  assert.equal($('#clear-cache').getAttribute('aria-busy'), 'true');
  assert.equal($('#clear-label').textContent, '正在清除…');
  assert.equal($('#cache-message').textContent, '正在清除图标缓存…');
  assert.equal($('#cache-elapsed').hidden, false);
  // Feedback is set before the command is dispatched, then remains interactive.
  assert.equal(window.PCI_CALLS.length, 2);
  await waitFor(() => Boolean(window.PCI_PENDING_CLEAR));
  $('#tab-inactive').click();
  search('tv.danmaku.bili');
  assert.equal($('#empty-message').textContent, '正在检查覆盖状态…');
  await new Promise(resolve => setTimeout(resolve, 1100));
  assert.match($('#cache-elapsed').textContent, /已用时 [1-9]\d* 秒/);
  window[window.PCI_PENDING_CLEAR].stdout.emit('data', 'SUCCESS (preview)');
  window[window.PCI_PENDING_CLEAR].emit('exit', 0);
  window.PCI_CLEAR_HOLD = false;
  await waitFor(() => $('#clear-label').textContent === '清除图标缓存');
  assert.match($('#cache-message').textContent, /预览模式：未执行清除/);
  assert.equal($('#cache-status').dataset.tone, 'success');
  assert.equal($('#cache-elapsed').hidden, true);
  assert.equal($('#clear-cache').getAttribute('aria-busy'), 'false');
  await waitFor(() => window.PCI_PENDING_STATUS !== initialStatusId);
  assert.deepEqual(Array.from(window.PCI_CALLS, c => c.split(' ').at(-1)), ['packages', 'status', 'clear-cache', 'status']);
  assert.deepEqual(Array.from(window.PCI_TRANSPORTS), ['spawn', 'spawn', 'spawn', 'spawn']);
  const refreshed = window[window.PCI_PENDING_STATUS];
  refreshed.stdout.emit('data', 'PIXEL_PERFECT_ICONS_V1\n__OVERLAY_STATES__\ntv.danmaku.bili\tinactive\tresource-not-selected\ncom.taobao.taobao\tunknown');
  refreshed.emit('exit', 0);
  await waitFor(() => $('[data-count="inactive"]').textContent === '1');
  assert.equal($('.status.inactive').textContent, '未生效');
  assert.equal($('[aria-selected=true]').dataset.filter, 'inactive');
  assert.equal($('#search').value, 'tv.danmaku.bili');
  initialStatus.stdout.emit('data', 'PIXEL_PERFECT_ICONS_V1\n__OVERLAY_STATES__\ntv.danmaku.bili\tactive');
  initialStatus.emit('exit', 0);
  await new Promise(resolve => setTimeout(resolve, 0));
  assert.equal($('[data-count="inactive"]').textContent, '1');
  window.PCI_CLEAR_FAIL = true;
  $('#clear-cache').click();
  await waitFor(() => $('#cache-message').textContent.includes('图标尚未生效'));
  assert.equal($('#clear-cache').disabled, false);
  assert.equal($('#cache-status').dataset.tone, 'error');
  assert.equal(window.PCI_CALLS.at(-1).split(' ').at(-1), 'clear-cache');

  window.PCI_CLEAR_FAIL = false;
  const refreshedStatusId = window.PCI_PENDING_STATUS;
  $('#clear-cache').click();
  await waitFor(() => window.PCI_PENDING_STATUS !== refreshedStatusId);
  const recovered = window[window.PCI_PENDING_STATUS];
  recovered.stdout.emit('data', 'PIXEL_PERFECT_ICONS_V1\n__OVERLAY_STATES__\ntv.danmaku.bili\tactive');
  recovered.emit('exit', 0);
  await waitFor(() => $('[data-count="inactive"]').textContent === '0');
  assert.equal(document.querySelectorAll('.app-row').length, 0);
  assert.equal($('#empty-message').textContent, '暂无已确认未生效的图标');
} finally {
  window.happyDOM.abort();
  window.close();
}

const hostile = await open(code => code.replace('const sdk =',
  'fixture.infos.find(i => i.packageName === "tv.danmaku.bili").appLabel = "<img src=x onerror=alert(1)>";\nconst sdk ='));
try {
  await waitFor(() => hostile.document.querySelectorAll('.app-row').length === expectedReplaced);
  assert.equal(hostile.document.querySelectorAll('img[onerror]').length, 0);
  assert.ok([...hostile.document.querySelectorAll('.app-name')].some(n => n.textContent === '<img src=x onerror=alert(1)>'));
} finally {
  hostile.happyDOM.abort(); hostile.close();
}

const failed = await open(code => code.replace('const sdk =',
  `fixture.snapshot = fixture.snapshot.replace(${JSON.stringify('tv.danmaku.bili\tactive')}, ${JSON.stringify('tv.danmaku.bili\tinactive\tresource-not-selected')});\nconst sdk =`));
try {
  await waitFor(() => failed.document.querySelector('.reason-button') !== null);
  const explanation = failed.document.querySelector('.reason-button');
  assert.equal(failed.document.querySelectorAll('.reason-button').length, 1);
  assert.equal(explanation.textContent, '说明');
  explanation.click();
  assert.equal(failed.document.querySelector('#reason-dialog').open, true);
  assert.equal(failed.document.querySelector('#reason-text').textContent, '系统仍在使用原图标，当前替换未生效。');
  failed.document.querySelector('#close-dialog').click();
  assert.equal(failed.document.querySelector('#reason-dialog').open, false);
} finally {
  failed.happyDOM.abort(); failed.close();
}

const outside = await open(code => code.replace('const sdk =', 'delete window.ksu;\nconst sdk ='));
try {
  await waitFor(() => outside.document.querySelector('#load-error').hidden === false);
  assert.equal(outside.document.querySelector('#load-error').textContent, '请从 KernelSU 打开此界面');
  assert.equal(outside.document.querySelectorAll('.app-row').length, 0);
  assert.equal(outside.document.querySelector('#clear-cache').disabled, true);
} finally {
  outside.happyDOM.abort(); outside.close();
}

const paint = await open(code => code.replace('const sdk =', `
window.PCI_FRAMES = [];
window.requestAnimationFrame = callback => { window.PCI_FRAMES.push(callback); return window.PCI_FRAMES.length; };
delete window.ksu.spawn;
const beforeExec = window.ksu.exec;
window.ksu.exec = function(command, options, callback) {
  if (command.endsWith(' clear-cache')) window.PCI_FEEDBACK_AT_CALL = document.querySelector('#cache-message').textContent;
  return beforeExec.call(this, command, options, callback);
};
const sdk =`));
try {
  await waitFor(() => paint.document.querySelectorAll('.app-row').length === expectedReplaced);
  paint.PCI_FRAMES.shift()();
  paint.PCI_FRAMES.shift()();
  await waitFor(() => paint.PCI_CALLS.length === 2);
  paint.document.querySelector('#clear-cache').click();
  assert.equal(paint.document.querySelector('#cache-message').textContent, '正在清除图标缓存…');
  assert.equal(paint.PCI_CALLS.length, 2);
  paint.PCI_FRAMES.shift()();
  assert.equal(paint.PCI_CALLS.length, 2);
  paint.PCI_FRAMES.shift()();
  await waitFor(() => paint.PCI_CALLS.length === 3);
  assert.equal(paint.PCI_FEEDBACK_AT_CALL, '正在清除图标缓存…');
  await waitFor(() => paint.document.querySelector('#cache-status').dataset.tone === 'success');
} finally {
  paint.happyDOM.abort(); paint.close();
}
await fs.writeFile(path.join(root, 'build/ui-preview/dom-results.json'), JSON.stringify({
  default_replaced: expectedReplaced, preview_apps: expectedAll, netdisk_comparison: 'passed', search_filters: 'passed', keyboard_tabs: 'passed',
  pdd_comparison: 'passed', idlefish_comparison: 'passed',
  cmb_amap_comparisons: 'passed',
  qq_comparison: 'passed',
  icon_sources_without_scope_labels: 'passed',
  unified_row_structure: 'passed', untouched_replacement_slot: 'dash_not_duplicate_icon',
  unadapted_apps_have_no_explanation: true, explanation_only_for_failed_replacements: 'passed',
  cache_button_progress_success_failure: 'passed', double_click: 'one_request', no_clear_on_open: true,
  list_usable_while_status_pending: 'passed', refresh_after_clear_and_stale_status: 'passed',
  async_spawn_transport: 'passed', feedback_before_dispatch: 'passed',
  legacy_feedback_painted_before_exec: 'passed',
  elapsed_time_and_interactive_page: 'passed', persistent_result: 'passed',
  untrusted_labels: 'text_only', missing_ksu_bridge: 'explicit_error',
  renderer: 'happy-dom; no browser layout or phone runtime verification',
}, null, 2) + '\n');
console.log('DOM interaction tests passed. No phone operations or browser layout checks.');

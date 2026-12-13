// Run with node tests/review-resources.mjs and an existing Playwright/Chromium.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const moduleFile = process.env.STAGE2_PLAYWRIGHT_MODULE;
const { chromium } = await import(moduleFile ? pathToFileURL(moduleFile).href : 'playwright');
const asset = path => readFileSync(new URL('../skills/' + path, import.meta.url), 'utf8');
const pointer = name => asset('pm-prototype/assets/annotation-pointer/' + name);

async function checkDialog(page) {
  await page.setContent(`
    <button id="toggle" onclick="const p = document.querySelector('#panel'); p.hidden = !p.hidden">Toggle</button>
    <div id="preview" style="width:540px;height:240px">
      <main style="width:300px;margin:auto">
        <section id="panel" role="dialog" hidden style="overflow:auto;height:180px">
          <div style="height:400px"></div>
          <button id="target">Submit</button>
        </section>
      </main>
    </div>
    <article id="note">Submission rules</article>`);
  await page.addStyleTag({ content: pointer('annotation-pointer.css') });
  await page.addScriptTag({ content: pointer('annotation-pointer.js') });
  await page.addScriptTag({ content: pointer('annotation-adapters.js') });
  await page.evaluate(() => {
    window.selections = [];
    window.bridge = AnnotationAdapters.installDocs({
      viewport: document.querySelector('#preview'), frame: document.querySelector('main'),
      getView: () => 'order', getPlatform: () => 'H5', getMode: () => 'review',
      getDocs: () => ({ ui: [{ id: 'submit' }] }), getMap: () => [{ sel: '#target' }],
      getDoc: () => document.querySelector('#note'),
      onSelect: (id, { source }) => window.selections.push([id, source])
    });
  });

  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(resolve)));
  const note = page.locator('#note');
  const marker = page.locator('.ap-pointer-marker:visible');
  async function checkClosed() {
    await page.locator('#note:not(.ap-doc-link)').waitFor();
    assert.equal(await note.getAttribute('role'), null);
    assert.equal(await note.getAttribute('tabindex'), null);
    assert.equal(await page.locator('.ap-doc-selected').count(), 0);
    assert.equal(await marker.count(), 0);
    assert.ok(await page.locator('.ap-pointer-line').evaluateAll(
      groups => groups.every(group => getComputedStyle(group).display === 'none')
    ));
    const before = await page.evaluate(() => selections.length);
    await note.click();
    assert.equal(await page.evaluate(() => bridge.select('order:submit')), false);
    assert.equal(await page.evaluate(() => selections.length), before);
    assert.equal(await page.evaluate(() => bridge.inspect().activeId), null);
  }

  await checkClosed();
  await page.locator('#toggle').click();
  await page.getByRole('button', { name: 'Submission rules' }).waitFor();
  assert.equal(await note.getAttribute('tabindex'), '0');
  assert.equal(await marker.count(), 0, 'A clipped target should have no marker');
  await note.press('Enter');
  await marker.waitFor();
  assert.ok(await page.locator('#panel').evaluate(el => el.scrollTop > 0));
  assert.equal(await marker.getAttribute('aria-pressed'), 'true');
  assert.equal((await marker.boundingBox()).width, 44);
  const anchor = await page.evaluate(() => {
    const box = document.querySelector('#target').getBoundingClientRect();
    const line = document.querySelector('.ap-pointer-line line');
    return {
      visible: getComputedStyle(line.parentElement).display !== 'none' && getComputedStyle(line).stroke !== 'none',
      arrow: line.x1.baseVal.value < line.x2.baseVal.value && getComputedStyle(line).markerEnd !== 'none',
      dx: line.x2.baseVal.value - box.left, dy: line.y2.baseVal.value - (box.top + box.height / 2)
    };
  });
  assert.ok(anchor.visible && anchor.arrow && Math.abs(anchor.dx) < 1 && Math.abs(anchor.dy) < 1,
    'A visible arrow must point from the marker to the real target');
  await marker.click();
  assert.deepEqual(await page.evaluate(() => selections), [['order:submit', 'doc'], ['order:submit', 'marker']]);
  assert.equal(await page.locator('#note.ap-doc-selected').count(), 1);
  await page.locator('#toggle').click();
  await checkClosed();
  await page.locator('#toggle').click();
  await page.getByRole('button', { name: 'Submission rules' }).waitFor();
  assert.equal(await page.locator('.ap-doc-selected').count(), 0, 'Reopening must not restore a stale selection');
  await page.evaluate(() => bridge.destroy());
  assert.equal(await page.locator('.ap-pointer-root').count(), 0);
}

async function checkReading(page) {
  const rows = '<tr><td>Long row</td></tr>'.repeat(50);
  await page.setContent(`
    <main data-prd-reading style="width:360px;height:200px">
      <div data-prd-table-scroll><table style="width:900px">${rows}</table></div>
    </main>`);
  await page.addStyleTag({ content: asset('pm-deliver/assets/reading-boundary.css') });
  const reader = page.locator('main');
  const table = page.locator('[data-prd-table-scroll]');
  assert.ok(await table.evaluate(el => el.scrollWidth > el.clientWidth && el.scrollHeight === el.clientHeight));
  const end = await reader.evaluate(el => el.scrollHeight - el.clientHeight);
  assert.ok(end > 0);
  const box = await reader.boundingBox();
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.wheel(120, 0);
  await page.waitForFunction(() => document.querySelector('[data-prd-table-scroll]').scrollLeft > 0);
  await page.mouse.wheel(0, end + 100);
  await page.waitForFunction(y => document.querySelector('main').scrollTop === y, end);
  await page.mouse.wheel(0, -end - 100);
  await page.waitForFunction(() => document.querySelector('main').scrollTop === 0);

  // Restore the old defect in memory. The same trusted wheel must now stop at the table.
  await table.evaluate(el => {
    el.style.overscrollBehaviorY = 'contain';
    el.addEventListener('wheel', e => { if (e.isTrusted) el.dataset.received = 'yes'; }, { once: true, passive: true });
  });
  await page.mouse.wheel(0, end + 100);
  await page.locator('[data-received="yes"]').waitFor();
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  assert.equal(await reader.evaluate(el => el.scrollTop), 0, 'Broken table must block the wheel');
}

const browser = await chromium.launch({ headless: true });
try {
  for (const check of [checkDialog, checkReading]) {
    const page = await browser.newPage({ offline: true });
    page.setDefaultTimeout(3000);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await check(page);
    assert.deepEqual(errors, []);
    await page.close();
    console.log(check.name + ' PASS');
  }
} finally {
  await browser.close();
}

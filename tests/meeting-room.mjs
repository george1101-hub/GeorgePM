// Run with an existing Playwright and Chromium. No server or package installation.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';

const modulePath = process.env.STAGE2_PLAYWRIGHT_MODULE;
const {chromium} = await import(modulePath ? pathToFileURL(modulePath).href : 'playwright');
const browser = await chromium.launch({headless: true});
const demo = new URL('../examples/meeting-room/demo.html', import.meta.url);

async function exercise(width, height) {
  const page = await browser.newPage({
    viewport: {width, height}, offline: true, hasTouch: width < 500,
    reducedMotion: width < 500 ? 'reduce' : 'no-preference'
  });
  page.setDefaultTimeout(4000);
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()); });
  page.on('request', req => { if (req.url() !== demo.href) errors.push(req.url()); });
  const byButton = name => page.getByRole('button', {name, exact: true});
  const start = page.getByRole('combobox', {name: '开始时间'});
  const end = page.getByRole('combobox', {name: '结束时间'});
  const submit = byButton('确认预约');
  const reset = byButton('重置示例');
  const records = page.getByRole('listitem');
  const status = page.getByRole('status');
  const values = async () => Promise.all([start, end].map(s => s.locator('option:checked').innerText()));
  const setTime = async (a, b) => {
    await start.selectOption({label: a});
    await end.selectOption({label: b});
  };
  const fits = async () => assert.ok(await page.evaluate(() =>
    document.documentElement.scrollWidth <= innerWidth &&
    [...document.querySelectorAll('button, select, .room')].every(el =>
      !el.getClientRects().length || el.getBoundingClientRect().height >= 44)
  ), 'Overflow or undersized target at ' + width);
  await page.goto(demo.href);
  await fits();
  const baseline = await records.allInnerTexts();
  assert.equal(baseline.length, 3);
  assert.deepEqual(await values(), ['11:30', '12:00']);

  // Replay the silent clip without resetting between submissions.
  await setTime('11:00', '12:00');
  await submit.click();
  assert.match(await status.innerText(), /时段冲突.*10:30–11:30/);
  assert.deepEqual(await values(), ['11:00','12:00']);
  assert.deepEqual(await records.allInnerTexts(), baseline);
  await start.selectOption({label:'11:30'});
  await submit.click();
  assert.match(await status.innerText(), /模拟预约成功.*11:30–12:00/);
  const booked = await records.allInnerTexts();
  assert.equal(booked.length, 4);
  assert.ok(booked.some(row => row.includes('11:30–12:00')));
  await submit.click();
  assert.match(await status.innerText(), /时段冲突.*11:30–12:00/);
  assert.deepEqual(await values(), ['11:30','12:00']);
  assert.deepEqual(await records.allInnerTexts(), booked);
  await reset.click();
  assert.deepEqual(await records.allInnerTexts(), baseline);

  // AC-005. Only my own future reservation has a cancel control.
  const cancel = byButton('取消预约 14:00–15:00');
  assert.equal(await records.getByRole('button').count(), 1);
  assert.ok(await cancel.isVisible());
  assert.match(baseline[0], /已开始/);
  assert.match(baseline[1], /他人预约/);

  // AC-002. Partial overlap, containment and exact matches preserve all inputs.
  for (const [a,b] of [['11:00','12:00'], ['10:00','11:00'], ['10:00','12:00'], ['10:30','11:30'], ['10:30','11:00']]) {
    await setTime(a,b);
    await submit.click();
    assert.match(await status.innerText(), /时段冲突.*10:30–11:30/);
    assert.deepEqual(await values(), [a,b]);
    assert.ok(await page.getByLabel('松间会议室').isChecked());
    assert.deepEqual(await records.allInnerTexts(), baseline);
  }
  await fits();

  // AC-006. Test a past time independent of existing reservations.
  await page.getByLabel('云栖会议室').check();
  assert.ok(await page.getByText(/暂无预约/).isVisible());
  for (const [a,b,reason] of [
    ['09:00','09:30',/不能早于/], ['12:00','12:00',/必须晚于/], ['12:30','12:00',/必须晚于/]
  ]) {
    await setTime(a,b);
    await submit.click();
    assert.match(await status.innerText(), reason);
    assert.deepEqual(await values(), [a,b]);
    assert.equal(await records.count(), 0);
  }

  // AC-001. Exactly "now" is valid. A booking in another room has no effect.
  const now = byButton('09:30 空闲');
  if (width < 500) await now.tap();
  else await now.click();
  assert.deepEqual(await values(), ['09:30', '10:00']);
  await submit.press('Enter');
  assert.match(await status.innerText(), /模拟预约成功/);
  assert.equal(await records.count(), 1);
  assert.equal(await records.getByRole('button').count(), 0);
  await page.getByLabel('松间会议室').check();
  assert.deepEqual(await records.allInnerTexts(), baseline);

  // AC-004. A meeting may touch its neighbors at either end.
  for (const [a,b] of [['11:30','12:00'], ['10:00','10:30']]) {
    await setTime(a,b);
    await submit.click();
    assert.match(await status.innerText(), /模拟预约成功/);
    assert.ok(await byButton('取消预约 ' + a + '–' + b).isVisible());
    await submit.click();
    assert.match(await status.innerText(), /时段冲突/);
  }
  assert.equal(await records.count(), 5);
  await reset.click();
  assert.deepEqual(await records.allInnerTexts(), baseline);

  // AC-003. Dismiss without mutation; confirm, retain history and rebook.
  const dialog = page.getByRole('dialog');
  for (const action of ['escape','keep','confirm']) {
    await cancel.press('Enter');
    assert.match(await dialog.innerText(), /松间会议室 14:00–15:00/);
    await fits();
    assert.ok(await byButton('保留预约').evaluate(el => el === document.activeElement));
    if (action === 'escape') await page.keyboard.press('Escape');
    if (action === 'keep') await byButton('保留预约').click();
    if (action === 'confirm') await byButton('确认取消').click();
    await dialog.waitFor({state:'hidden'});
    if (action !== 'confirm') assert.deepEqual(await records.allInnerTexts(), baseline);
  }
  const cancelled = records.filter({hasText: '已取消'});
  await cancelled.waitFor();
  assert.match(await cancelled.innerText(), /14:00–15:00/);
  assert.equal(await cancelled.getByRole('button').count(), 0);
  assert.equal(await cancel.count(), 0);
  assert.deepEqual(await values(), ['14:00','15:00']);
  await submit.click();
  assert.match(await status.innerText(), /模拟预约成功/);
  assert.equal(await records.count(), 4);
  assert.equal(await cancelled.count(), 1);
  assert.ok(await cancel.isVisible());
  await page.reload();
  assert.deepEqual(await records.allInnerTexts(), baseline);
  assert.deepEqual(await values(), ['11:30','12:00']);
  assert.deepEqual(errors, []);
  await page.close();
  console.log('PASS ' + width + 'x' + height + ' AC-001…006, recording replay, offline, reset, reload, keyboard, layout');
}

try {
  for (const [width, height] of [[1280,800], [768,1024], [414,896], [390,844], [375,812], [320,640]]) {
    await exercise(width, height);
  }
} finally {
  await browser.close();
}

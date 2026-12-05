#!/usr/bin/env node
// Screenshot preview-v5.html (five new Probols P logo variants) with real
// headless Chromium. Usage: node shot-v5.cjs
const puppeteer = require('/home/hatch/workspace/local-chrome/node_modules/puppeteer-core');

(async () => {
  const browser = await puppeteer.launch({
    executablePath: '/home/hatch/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
    headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage', '--force-device-scale-factor=1'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1100, height: 900 });
  const errors = [];
  page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('requestfailed', r => errors.push('reqfail: ' + r.url() + ' ' + (r.failure() || {}).errorText));
  const file = 'file:///home/hatch/workspace/hackathons/long-tail-token-watchdog/assets/logo-variants/preview-v5.html';
  await page.goto(file, { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('section.variant', { timeout: 15000 });
  await new Promise(r => setTimeout(r, 800));
  const imgs = await page.$$eval('img', els => els.map(e => ({
    src: e.getAttribute('src'), ok: e.complete && e.naturalWidth > 0,
  })));
  const bad = imgs.filter(i => !i.ok);
  console.log('images:', imgs.length, 'failed:', bad.length, JSON.stringify(bad));
  console.log('sections:', await page.$$eval('section.variant', els => els.length));
  console.log('errors:', JSON.stringify(errors));
  await page.screenshot({
    path: '/home/hatch/workspace/hackathons/long-tail-token-watchdog/shots/probols-logo-variants-v5-20261205.png',
    fullPage: true,
  });
  console.log('screenshot saved');
  await browser.close();
})().catch(e => { console.error('FATAL', e); process.exit(1); });

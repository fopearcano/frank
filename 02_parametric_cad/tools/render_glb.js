const { chromium } = require('playwright');
(async () => {
  const [,, out, ...specs] = process.argv;
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await browser.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 1 });
  page.on('console', m => { if (m.type() === 'error') console.log('console:', m.text()); });
  for (const spec of specs) {
    const [name, query] = spec.split('|');
    await page.goto(`http://127.0.0.1:${process.env.RENDER_PORT}/render.html?${query}`);
    await page.waitForFunction(() => window.__done, null, { timeout: 120000 });
    console.log(name, JSON.stringify(await page.evaluate(() => window.__done)));
    await page.screenshot({ path: `${out}/${name}.png` });
  }
  await browser.close();
})();

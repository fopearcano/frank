// Rasterise an SVG drawing to PNG with headless Chromium (playwright).
// Usage: node svg_to_png.js <in.svg> <out.png> [width_px]
const fs = require('fs');
const { chromium } = require('playwright');
(async () => {
  const [,, src, dst, wArg] = process.argv;
  const width = parseInt(wArg || '3300', 10);
  const svg = fs.readFileSync(src, 'utf8');
  const m = svg.match(/viewBox="0 0 ([\d.]+) ([\d.]+)"/);
  const height = Math.round(width * parseFloat(m[2]) / parseFloat(m[1]));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
  const body = svg.replace(/<svg ([^>]*?)width="[^"]*" height="[^"]*"/, `<svg $1width="${width}" height="${height}"`);
  await page.setContent(`<html><body style="margin:0;background:#fff">${body}</body></html>`);
  await page.screenshot({ path: dst, fullPage: false });
  await browser.close();
})();

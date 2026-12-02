// Builds the home-screen app icons in public/icons/ from Sam's hiking sketch (scripts/icons/app-icon-sketch.svg).
// Look (Sam, 2026-12-02): green linework on white, drawn as if in charcoal, benchmarked on a hand-drawn lightbulb
// sketch. This script renders the clean sketch as a big black-and-white mask, then charcoal.py adds the
// hand-made texture (uneven edges, a doubled stroke, paper grain) and writes the final PNGs and icon.svg.
// Run: node scripts/icons/make_app_icons.cjs   (needs Playwright, Python 3, numpy and Pillow; all preinstalled in
// Claude's cloud sessions)
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const MASK = 1024; // mask size in pixels; the texture is tuned for this
const sketch = fs.readFileSync(path.join(__dirname, 'app-icon-sketch.svg'), 'utf8');
const pathData = sketch.match(/<path[^>]* d="([^"]+)"/)[1];

// The sketch's outline box, in its own units (measured with getBBox).
const box = { x: 3.3, y: 13.1, w: 89.3, h: 69.75 };

/** Black sketch on white, 96 units square, art centred and using `fill` of the width, lines thickened by `grow`. */
function maskSvg(fill, grow) {
  const s = (96 * fill) / box.w;
  const tx = 48 - (box.x + box.w / 2) * s;
  const ty = 48 - (box.y + box.h / 2) * s;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="${MASK}" height="${MASK}">` +
    `<rect width="96" height="96" fill="#fff"/><g transform="translate(${tx} ${ty}) scale(${s})">` +
    `<path d="${pathData}" fill="#000" stroke="#000" stroke-width="${grow / s}" stroke-linejoin="round"/></g></svg>`;
}

const masks = {
  main: 0.8, // art width as a share of the icon (iPhone, Android, PWA)
  maskable: 0.62, // Android may crop to a circle, so keep inside the safe zone
  small: 0.9, // the browser tab icon is tiny, so use all the room
};

(async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'app-icon-'));
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.setViewportSize({ width: MASK, height: MASK });
  for (const [name, fill] of Object.entries(masks)) {
    await page.setContent(`<style>html,body{margin:0}svg{display:block}</style>${maskSvg(fill, 0.25)}`);
    await page.screenshot({ path: path.join(tmp, `${name}.png`) });
  }
  await browser.close();
  execFileSync('python3', [path.join(__dirname, 'charcoal.py'), tmp, path.join(__dirname, '../../public/icons')], { stdio: 'inherit' });
  fs.rmSync(tmp, { recursive: true });
})();

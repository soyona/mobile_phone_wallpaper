const fs = require('node:fs');
const path = require('node:path');
const sharp = require('sharp');
const { spawnSync } = require('node:child_process');
const root = path.resolve(__dirname, '..');
const d = JSON.parse(fs.readFileSync(path.join(root, 'device.json'), 'utf8').replace(/^\uFEFF/, ''));
const {width, height} = d.canvas;
const s = d.screen, c = s.camera;
async function main() {
  await sharp(path.join(root, d.assets.svg)).ensureAlpha().png().toFile(path.join(root, d.assets.bezel));
  const mask = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}"><rect width="${width}" height="${height}" fill="black"/><rect x="${s.x}" y="${s.y}" width="${s.width}" height="${s.height}" rx="${s.cornerRadius}" fill="white"/><circle cx="${c.cx}" cy="${c.cy}" r="${c.radius}" fill="black"/></svg>`;
  await sharp(Buffer.from(mask)).flatten({background:'#000'}).toColourspace('b-w').png().toFile(path.join(root, d.assets.mask));
  const python = process.env.PYTHON || 'python';
  const result = spawnSync(python, [path.join(root, d.assets.material)], {stdio: 'inherit'});
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error('Material pass failed; check Python, NumPy and Pillow.');
}
main().catch(e => { console.error(e); process.exit(1); });


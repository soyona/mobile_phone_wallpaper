// Studio-01 V2.0: render the original 3D mesh, mask and reusable RGBA asset.
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const python = process.env.PYTHON || 'python';
const result = spawnSync(python, [path.join(__dirname, 'render-3d.py'), ...process.argv.slice(2)], {stdio: 'inherit'});
if (result.error) throw result.error;
if (result.status !== 0) process.exit(result.status || 1);

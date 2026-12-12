// Expo SDK 52's Metro expects the image-size v1 API. Keep its existing
// path/Buffer behavior while using the patched v2 image parsers.
const fs = require('node:fs');
const path = require('node:path');

const packageFile = require.resolve('metro/package.json');
const metro = JSON.parse(fs.readFileSync(packageFile, 'utf8'));
if (metro.version !== '0.81.5') {
  throw new Error('Review the TripSync image-size adapter before changing Metro.');
}

const assetFile = path.join(path.dirname(packageFile), 'src', 'Assets.js');
const source = fs.readFileSync(assetFile, 'utf8');
const original = 'const getImageSize = require("image-size");';
const patched = [
  'const { imageSize } = require("image-size");',
  'const getImageSize = input => imageSize(typeof input === "string" ? fs.readFileSync(input) : input);',
].join('\n');

if (!source.includes(patched) && !source.replaceAll('\r\n', '\n').includes(patched)) {
  if (source.split(original).length !== 2) {
    throw new Error('Metro asset loader has changed; review the image-size adapter.');
  }
  fs.writeFileSync(assetFile, source.replace(original, patched), 'utf8');
}

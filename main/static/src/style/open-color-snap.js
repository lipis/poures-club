// Less plugin: keep every computed colour on the Open Color palette.
//
// Bootstrap and Cosmo derive hover, focus and border shades with darken(),
// lighten(), mix(), spin() and friends, which produce colours that are not
// in Open Color. This plugin wraps those functions: it runs the original and
// snaps the result to the nearest Open Color value (by CIE Lab distance).
// When darken() or lighten() would snap back to the colour it started from,
// it moves one step along that colour's scale instead, so hover states still
// differ from their base. Alpha is kept as it is, so fade() is untouched.
//
// The palette is read from open-color.less next to this file.

/* global fileInfo */
const fs = require('fs');
const path = require('path');

const hexToRgb = (hex) =>
  [1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16));

const linear = (channel) => {
  const value = channel / 255;
  return value > 0.04045
    ? Math.pow((value + 0.055) / 1.055, 2.4)
    : value / 12.92;
};

const labPivot = (value) =>
  value > 0.008856 ? Math.cbrt(value) : 7.787 * value + 16 / 116;

const rgbToLab = (rgb) => {
  const [red, green, blue] = rgb.map(linear);
  const lx = labPivot(
    (red * 0.4124 + green * 0.3576 + blue * 0.1805) / 0.95047,
  );
  const ly = labPivot(red * 0.2126 + green * 0.7152 + blue * 0.0722);
  const lz = labPivot(
    (red * 0.0193 + green * 0.1192 + blue * 0.9505) / 1.08883,
  );
  return [116 * ly - 16, 500 * (lx - ly), 200 * (ly - lz)];
};

// Less runs plugins with `fileInfo` (this file's location) in scope.
const source = fs.readFileSync(
  path.join(path.dirname(fileInfo.filename), 'open-color.less'),
  'utf8',
);

const palette = [
  {index: -1, rgb: [0, 0, 0], scale: null},
  {index: -1, rgb: [255, 255, 255], scale: null},
];
const listPattern = /@oc-[a-z]+-list:\s*([^;]+);/g;
let found = listPattern.exec(source);
while (found) {
  const scale = found[1].match(/#[0-9a-fA-F]{6}/g).map(hexToRgb);
  scale.forEach((rgb, index) => palette.push({index, rgb, scale}));
  found = listPattern.exec(source);
}
palette.forEach((entry) => {
  entry.lab = rgbToLab(entry.rgb);
});

const nearest = (rgb) => {
  const lab = rgbToLab(rgb);
  let best = null;
  let bestDistance = Infinity;
  palette.forEach((entry) => {
    const distance = entry.lab.reduce(
      (sum, value, axis) => sum + (value - lab[axis]) ** 2,
      0,
    );
    if (distance < bestDistance) {
      bestDistance = distance;
      best = entry;
    }
  });
  return best;
};

// Open Color scales run light (index 0) to dark (index 9).
const step = (entry, direction) => {
  if (entry.scale) {
    const index = Math.max(0, Math.min(9, entry.index + direction));
    return entry.scale[index];
  }
  return direction > 0 ? [0, 0, 0] : [255, 255, 255];
};

module.exports = {
  install(less, pluginManager, functions) {
    const registry = less.functions.functionRegistry;

    const snap = (color, from, direction) => {
      if (!color || !color.rgb) {
        return color;
      }
      const target = nearest(color.rgb.map(Math.round));
      let rgb = target.rgb;
      if (direction && from && from.rgb) {
        const start = nearest(from.rgb.map(Math.round));
        if (target === start) {
          rgb = step(start, direction);
        }
      }
      return new less.tree.Color(rgb.slice(), color.alpha);
    };

    const wrap = (name, direction) => {
      const original = registry.get(name);
      if (!original) {
        return;
      }
      functions.add(name, function (color, ...args) {
        return snap(original.call(this, color, ...args), color, direction);
      });
    };

    wrap('darken', 1);
    wrap('lighten', -1);
    wrap('shade', 1);
    wrap('tint', -1);
    wrap('mix');
    wrap('spin');
    wrap('saturate');
    wrap('desaturate');
  },
};

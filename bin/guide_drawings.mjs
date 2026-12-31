// Takes the drawings of the guide out of their Excalidraw files (main/drawings/) and makes the
// pictures of the page (main/static/img/guide/), with the library of Excalidraw itself:
//   npm i --prefix /tmp/draw @excalidraw/excalidraw@0.18.1 react@19 react-dom@19 esbuild svgo playwright
//   node bin/guide_drawings.mjs /tmp/draw/node_modules [map.wide ...]
// Run it whenever one of them has changed. To change one, open its file at
// https://excalidraw.com, and save it over the old one. What is in there:
// - There are two of each, .wide for computers and .tall for phones, and a rectangle that nobody
//   sees, with the id `paper`, is how big it is.
// - The words aren't in the picture. The page writes them over it, in the language of whoever
//   reads (main/guide.py), so a text in Excalidraw is a key of i18n.py, in Greek. The `box` in
//   its customData is how much room it has in every language, [x, y, width, height] from its own
//   corner, `valign` where it stands in there, and those with the same `stack` follow each other.
// - `spot` is where somebody can be, and `go` what opens with a tap there. Nobody sees those.
// It also writes the same file back, one element to a line and without what every element has, and
// how wide the letters are (letters.json), for the lines of the words.
import {createHash} from 'node:crypto';
import {
  mkdirSync,
  readdirSync,
  readFileSync,
  statSync,
  writeFileSync,
} from 'node:fs';
import http from 'node:http';
import {createRequire} from 'node:module';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';

const [modules, ...only] = process.argv.slice(2);
const HERE = fileURLToPath(new URL('..', import.meta.url));
const FILES = path.join(HERE, 'main/drawings');
const PICTURES = path.join(HERE, 'main/static/img/guide');
const FONTS = path.join(HERE, 'main/static/src/font');

const need = createRequire(pathToFileURL(path.resolve(modules, '_.js')));
const esbuild = need('esbuild');
const {optimize} = need('svgo');
const {chromium} = need('playwright');

// What an element has when its file doesn't say.
const USUAL = {
  angle: 0,
  backgroundColor: 'transparent',
  boundElements: null,
  containerId: null,
  elbowed: false,
  endArrowhead: null,
  endBinding: null,
  fillStyle: 'solid',
  frameId: null,
  groupIds: [],
  isDeleted: false,
  lastCommittedPoint: null,
  lineHeight: 1.25,
  link: null,
  locked: false,
  opacity: 100,
  polygon: false,
  roughness: 1,
  roundness: null,
  startArrowhead: null,
  startBinding: null,
  strokeStyle: 'solid',
  strokeWidth: 2,
  verticalAlign: 'top',
};
const LEFT_OUT = ['index', 'updated', 'version', 'versionNonce'];
const FIRST = ['id', 'type', 'x', 'y', 'width', 'height'];
const LETTERS =
  ' !"#%&\'()*+,-./0123456789:;=?ABCDEFGHIJKLMNOPQRSTUVWXYZ[]abcdefghijklmnopqrstuvwxyz' +
  '¡«°·»¿ÁÅÆÉÍÑÓØÚÜàáåæçèéêíñóöøúü–—‘’“”…€' +
  'ΆΈΉΊΌΎΏΐΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩΪΫάέήίΰαβγδεζηθικλμνξοπρςστυφχψωϊϋόύώ' +
  'ЁАБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдежзийклмнопрстуфхцчшщъыьэюяё';

const tidy = (key, value) => {
  if (typeof value === 'number' && key !== 'angle')
    return Math.round(value * 10) / 10 + 0;
  if (key === 'points') return value.map((at) => at.map((n) => tidy('', n)));
  return value;
};
const short = (element) => {
  const rest = Object.keys(element).filter((key) => !FIRST.includes(key));
  return Object.fromEntries(
    [...FIRST, ...rest.sort()]
      .filter((key) => !LEFT_OUT.includes(key))
      .map((key) => [key, tidy(key, element[key])])
      .filter(
        ([key, value]) =>
          !(
            value === undefined ||
            (key in USUAL &&
              JSON.stringify(value ?? null) === JSON.stringify(USUAL[key])) ||
            (key === 'boundElements' && !value?.length)
          ),
      ),
  );
};

const {outputFiles} = await esbuild.build({
  stdin: {
    contents: `import {exportToSvg, getCommonBounds, restoreElements} from '@excalidraw/excalidraw';
      Object.assign(window, {exportToSvg, getCommonBounds, restoreElements});`,
    resolveDir: path.resolve(modules, '..'),
  },
  bundle: true,
  write: false,
  outdir: '/tmp',
  format: 'iife',
  loader: {'.css': 'empty'},
  define: {'process.env.NODE_ENV': '"production"'},
});
const script = outputFiles.find((file) => file.path.endsWith('.js')).text;
const face = (name, file, range) =>
  `@font-face{font-family:Hand;src:url(/${file}.woff2);unicode-range:${range}}`;
const server = http
  .createServer((request, response) => {
    if (request.url.endsWith('.woff2'))
      return response.end(readFileSync(path.join(FONTS, request.url)));
    if (request.url === '/script.js') return response.end(script);
    response.setHeader('content-type', 'text/html; charset=utf-8');
    return response.end(
      `<style>${face('Hand', 'excalifont-latin', 'U+0-2FF,U+2000-20CF')}${face('Hand', 'excalifont-greek', 'U+370-393,U+395-3A8,U+3AA-3FF')}${face('Hand', 'poures-hand', 'U+394,U+3A9')}${face('Hand', 'excalifont-cyrillic', 'U+400-45F')}</style><script src="/script.js"></script>`,
    );
  })
  .listen(0);

const browser = await chromium.launch();
const page = await browser.newPage();
await page.goto(`http://localhost:${server.address().port}/`);

mkdirSync(PICTURES, {recursive: true});
const names = readdirSync(FILES)
  .filter((file) => file.endsWith('.excalidraw'))
  .map((file) => file.slice(0, -'.excalidraw'.length))
  .filter((name) => !only.length || only.includes(name));
for (const name of names) {
  const source = path.join(FILES, `${name}.excalidraw`);
  const {elements} = JSON.parse(readFileSync(source, 'utf8'));
  const file = [
    '{"type":"excalidraw","version":2,"source":"https://poures.club","elements":[',
    elements
      .filter((element) => !element.isDeleted)
      .map((element) => JSON.stringify(short(element)))
      .join(',\n'),
    ']}\n',
  ].join('\n');
  writeFileSync(source, file);
  const drawn = await page.evaluate(async (all) => {
    const PAD = 10; // exportToSvg() leaves that much around it when it is asked for none
    const isSeen = (one) =>
      one.strokeColor !== 'transparent' || one.backgroundColor !== 'transparent';
    const restored = window.restoreElements(all, null);
    const paper = restored.find((one) => one.id === 'paper');
    const shapes = [
      paper,
      ...restored.filter((one) => one.type !== 'text' && isSeen(one)),
    ];
    const svg = await window.exportToSvg({
      elements: shapes,
      appState: {exportBackground: false, exportPadding: 0},
      files: {},
      skipInliningFonts: true,
    });
    const [left, top] = window.getCommonBounds(shapes);
    svg.setAttribute(
      'viewBox',
      `${PAD - left} ${PAD - top} ${paper.width} ${paper.height}`,
    );
    for (const one of [...svg.childNodes])
      if (one.nodeType === 8 || ['defs', 'metadata'].includes(one.tagName))
        one.remove();
    svg.firstElementChild.remove(); // the paper
    return svg.outerHTML;
  }, JSON.parse(file).elements);
  // A child of the picture is an element of the drawing, in the order that somebody drew them:
  // site/guide.ts draws them again one by one.
  const {data} = optimize(drawn, {
    multipass: true,
    floatPrecision: 1,
    plugins: [
      {name: 'preset-default', params: {overrides: {mergePaths: false}}},
      {name: 'removeDimensions'},
    ],
  });
  const mark = createHash('sha256').update(file).digest('hex').slice(0, 12);
  const picture = path.join(PICTURES, `${name}.svg`);
  writeFileSync(picture, data.replace('<svg ', `<svg data-of="${mark}" `));
  console.log(name, Math.round(statSync(picture).size / 1024), 'KB');
}

const wide = await page.evaluate(async (letters) => {
  await Promise.all(
    [...document.fonts].map((one) => one.load()),
  );
  const pen = document.createElement('canvas').getContext('2d');
  pen.font = '1000px Hand';
  return Object.fromEntries(
    [...letters].map((one) => [one, Math.round(pen.measureText(one).width)]),
  );
}, LETTERS);
writeFileSync(
  path.join(FILES, 'letters.json'),
  `${JSON.stringify(wide, null, 2)}\n`,
);
await browser.close();
server.close();

// Builds main/static/src into main/static/dist with hashed file names.
// Templates find them through main/vite-manifest.json (see main/assets.py).
import {copyFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import browserslist from 'browserslist';
import {browserslistToTargets} from 'lightningcss';
import {defineConfig} from 'vite';

// Phones from the last few years: Safari 16.2+ is the oldest with color-mix().
const BROWSERS = [
  'safari >= 16.2',
  'ios_saf >= 16.2',
  'chrome >= 111',
  'firefox >= 113',
];

const here = (path) => fileURLToPath(new URL(path, import.meta.url));

// App Engine doesn't let the app read files it serves as static, so the
// manifest is copied next to the Python code.
const copyManifest = {
  name: 'copy-manifest',
  writeBundle() {
    copyFileSync(
      here('main/static/dist/.vite/manifest.json'),
      here('main/vite-manifest.json'),
    );
  },
};

export default defineConfig(({mode}) => ({
  plugins: [copyManifest],
  root: here('main/static/src'),
  base: '/p/dist/',
  publicDir: false,
  resolve: {
    // url('~/flag-icons/...') in the styles points into node_modules.
    alias: [{find: /^~\//, replacement: `${here('node_modules')}/`}],
  },
  css: {
    // Plain CSS, bundled by Lightning CSS: native nesting and @custom-media
    // are lowered for the phones in `targets`.
    transformer: 'lightningcss',
    lightningcss: {
      targets: browserslistToTargets(browserslist(BROWSERS)),
      drafts: {customMedia: true},
    },
  },
  build: {
    outDir: here('main/static/dist'),
    emptyOutDir: true,
    manifest: true,
    minify: mode !== 'development',
    cssMinify: mode !== 'development' ? 'lightningcss' : false,
    sourcemap: mode === 'development',
    target: 'es2020',
    assetsInlineLimit: 0,
    cssCodeSplit: false,
    rolldownOptions: {
      input: here('main/static/src/main.js'),
      output: {
        // A classic script, not a module: inline <script>s in the templates
        // run right after it and use its globals ($, EloChart...).
        format: 'iife',
      },
    },
  },
}));

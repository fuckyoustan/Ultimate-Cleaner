# WebUI development

The module uses Vue 3 single-file components. Vite bundles all runtime dependencies locally; the installed WebUI does not need a CDN.

Use Node.js 22.12 or newer:

```sh
npm ci
npm test
npm run build
python -m unittest discover -s tests -v
```

Install Python Playwright and its Chromium browser before running browser tests. `npm run dev` starts the development server. Root actions need a supported manager bridge; an ordinary browser shows a readable error instead of running device commands.

The production output is `dist/webroot/`. The packager requires this output and places it at `webroot/` inside the module ZIP. Pass `--webroot PATH` to `tools/package_module.py package` only when using a different built output directory. Source files, dependencies and the old WebUI are not packaged.

The Protected list stores package names in `exclude_list.txt`. App icons use the manager's `ksu://icon/` endpoint, then its optional `getPackagesIcons` API. Managers without icon support show a stable app initial. Real icon behavior and native actions still need testing on Android.

The visual direction uses PingPimp's grouped rows, tonal controls and compact bottom navigation. No PingPimp code, personal images, fonts or network-module logic is bundled.

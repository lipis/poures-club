#!/usr/bin/env node
// pnpm dev: Vite rebuilds main/static/dist on every change while the Flask
// dev server (python3 run.py -s) serves the site on http://127.0.0.1:8080/.
// Reload the page to see a change.
import {spawn} from 'node:child_process';

const run = (cmd, args) =>
  spawn(cmd, args, {stdio: 'inherit'}).on('exit', (code) =>
    process.exit(code ?? 0),
  );

run('pnpm', ['exec', 'vite', 'build', '--watch', '--mode', 'development']);
run('python3', ['run.py', '-s', ...process.argv.slice(2)]);

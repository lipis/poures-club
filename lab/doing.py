"""What a web process that didn't stop was doing: the heaviest way down through each sample."""

import glob
import os
import re
import sys

OUT = sys.argv[1]
for path in sorted(glob.glob(os.path.join(OUT, 'sample-*.txt'))):
  text = open(path, errors='replace').read()
  graph = text.split('Call graph:')[-1].split('Total number in stack')[0].splitlines()
  main = [line for line in graph if line.strip()]
  start = next((n for n, line in enumerate(main) if 'main-thread' in line), 0)
  print('DOING', os.path.basename(path), len(graph), 'lines')
  depth, shown = -1, 0
  for line in main[start:]:
    found = re.match(r'^([ +!:|]*)(\d+) (.*)$', line)
    if not found:
      continue
    level = len(found[1])
    if shown and level <= depth:
      break
    depth, shown = level, shown + 1
    print('DOING  ', found[2], re.sub(r'\s+', ' ', found[3])[:210])

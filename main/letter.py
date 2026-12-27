"""The admins' letter: what the admins of the club need to know and the public docs
don't say. It opens from Admin, and its words are only in the datastore
(model.AdminLetter), never in the repository.

A new admin finds it sealed on top of the Admin home, and breaks the seal there. For
whoever has opened it, or wrote in it, it is a line under Manage. Any admin can change
the words.

This is the little Markdown it takes: # and ## headings, lists with -, **bold** and
`code`. A line that goes on under another belongs to it. Everything else shows as it
was typed.

Plain module: no App Engine imports."""

import re

import markupsafe

LONGEST = 20000  # letters

INLINE = re.compile(r'\*\*(?P<b>.+?)\*\*|`(?P<code>[^`]+)`')


def inline(text):
  html, last = markupsafe.Markup(), 0
  for match in INLINE.finditer(text):
    tag = markupsafe.Markup(match.lastgroup)
    html += markupsafe.escape(text[last : match.start()])
    html += markupsafe.Markup('<%s>%s</%s>') % (tag, match[match.lastgroup], tag)
    last = match.end()
  return html + markupsafe.escape(text[last:])


def blocks(text):
  """[(h2, h3, li or p, its words)], with every line on the one it goes on from."""
  found, open_ = [], False
  for line in text.splitlines():
    line = line.strip()
    start = re.match(r'(##?|-)\s+(.+)', line)
    if start:
      found.append(({'#': 'h2', '##': 'h3', '-': 'li'}[start[1]], start[2]))
      open_ = start[1] == '-'
    elif line and open_:
      found[-1] = (found[-1][0], '%s %s' % (found[-1][1], line))
    elif line:
      found.append(('p', line))
      open_ = True
    else:
      open_ = False
  return found


def to_html(text):
  html, in_list = markupsafe.Markup(), False
  for tag, words in blocks(text):
    if (tag == 'li') != in_list:
      in_list = not in_list
      html += markupsafe.Markup('<ul>' if in_list else '</ul>')
    tag = markupsafe.Markup(tag)
    html += markupsafe.Markup('<%s>%s</%s>') % (tag, inline(words), tag)
  return html + markupsafe.Markup('</ul>' if in_list else '')

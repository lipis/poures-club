"""No emails to users, ever (docs/decisions.md): nothing in the app sends one, and no page
has a button that writes one."""

import os
import re
import unittest

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')

# The files that may send one: internal, to the admins alone, and really necessary.
FOR_ADMINS = set()

# App Engine's own mail, Python's, the services that people use for it, and the links.
SENDS = re.compile(
  r'google\.appengine\.api\.mail|google\.appengine\.api import [^\n]*\bmail\b'
  r'|\bsend_mail|\bEmailMessage\b|\bsmtplib\b|\bflask_mail\b'
  r'|\b(?:sendgrid|mailgun|mailjet|postmarkapp|mailchimp)\b|api\.resend\.com'
  r'|gmail\.googleapis|gmail/v1|auth/gmail|mail\.google\.com|mailto:'
)


def senders():
  for folder, folders, names in os.walk(MAIN):
    folders[:] = [one for one in folders if one not in ('dist', 'lib', 'node_modules')]
    for name in names:
      if name.endswith(('.py', '.html', '.ts', '.yaml')):
        path = os.path.join(folder, name)
        with open(path, encoding='utf-8') as text:
          if SENDS.search(text.read()):
            yield os.path.relpath(path, MAIN).replace(os.sep, '/')


class NoEmailTest(unittest.TestCase):
  def test_nothing_sends_an_email(self):
    self.assertEqual(set(senders()) - FOR_ADMINS, set(), 'No emails to users: docs/decisions.md')

  def test_it_would_notice_one(self):
    for line in (
      'from google.appengine.api import mail',
      'from google.appengine.api import memcache, mail',
      'mail.send_mail_to_admins(sender, subject, body)',
      'import smtplib',
      '<a href="mailto:somebody@example.com">',
    ):
      self.assertRegex(line, SENDS)
    for line in ('user_db.email', 'from google.appengine.api import memcache', 'air-mail'):
      self.assertNotRegex(line, SENDS)


if __name__ == '__main__':
  unittest.main()

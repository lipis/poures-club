"""The mentor of the Poures: one member, for life (Lipis, 2026-12-22).

It is set here in code and nowhere else: no field in the datastore and no
switch in the admin turns it on or off. The member with this username wears
a Mentor tag on their profile and their player page, the Agents page names
them as its mentor, and their group in its list says `mentor`.
"""

USERNAME = 'ksymeon'
# Where the name leads while no account has the username.
LINK = 'https://github.com/ksymeon'


def is_mentor(user_db):
  return (getattr(user_db, 'username', '') or '').lower() == USERNAME


def find():
  """The mentor's account, or None while nobody has the username."""
  import model

  user_db = model.User.get_by('username', USERNAME)
  return user_db if user_db and user_db.active else None

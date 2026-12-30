"""One person out of the Google Contacts of whoever is adding them, into the form they
would type in. Typing stays as it is, and a pick fills in all that Google knows. Step by
step:

1. The button (macro/google_contacts.html, `pick`) is next to the name, in the form. A
   tap opens a sheet over the page (site/contact-pick.ts).
2. Without the permission it goes to Google for it (control/google_contacts.py), and
   comes back to the same page with what was typed and the sheet open.
3. A tap on somebody writes in the form what Google knows of them, and nothing is saved
   until the form is sent. In the form of somebody who is here already only what is empty
   is written.

A form that takes contacts has a Picker, next to the pages it is for. It says who may
pick, and what each contact writes in which field. Whoever comes in many at once has
their own pages: control/google_contacts.py is that of the admins.
"""

from collections import namedtuple
from datetime import date

import flask

import auth
import config
import i18n
from i18n import gettext as _
import util

from main import app
from .google_contacts import allowed
from .google_contacts import ask_google
from .google_contacts import ContactsForm
from .google_contacts import contacts_now
from .google_contacts import google_said

ASKED = 'contact_pick_state'
SAID_YES = '#from-contacts'  # opens the sheet, on the page they left for Google
PICKERS = {}  # by name

# What a contact is for a form. fields: {the name of a field: what goes in it}, where a
# birthday with no year is None. With nothing in it they can't be picked: they are here
# already. known: who they are here, if they are. who: the id that makes them the one the
# form is about. url: the page of theirs where these go in, instead of a form for
# somebody new.
Row = namedtuple('Row', 'fields known who url', defaults=('', 0, ''))


class Picker:
  """A form that takes contacts: class GuestPicker(Picker, name='guest'). One is made for each
  time the sheet opens, so what it needs for all the rows can go in __init__."""

  in_english = False  # as the pages of the admins are

  def __init_subclass__(cls, name):
    super().__init_subclass__()
    PICKERS[name] = cls

  @staticmethod
  def may_pick():
    """Whether whoever is signed in may. For the rest there is no button. The contacts
    are their own, so this is only about who adds people here."""
    me = auth.current_user_db()
    return bool(me and me.active and not me.in_lobby)

  def row(self, contact):
    """The Row of a google_contacts.Contact."""
    raise NotImplementedError


def picker_or_404(name):
  picker = PICKERS.get(name)
  if not picker or not config.CONFIG_DB.has_google or not picker.may_pick():
    flask.abort(404)
  return picker


@app.template_global('picks_contacts')
def picks_contacts(name):
  return bool(config.CONFIG_DB.has_google and PICKERS[name].may_pick())


def speaking(picker):
  return i18n.speaking('en' if picker.in_english else i18n.get_lang())


def for_script(contact, row):
  """The fields as the page writes them. A birthday that has no year is asked for it."""
  fields = {}
  for name, value in row.fields.items():
    if isinstance(value, date):
      fields[name] = value.isoformat()
    elif value:
      fields[name] = value
    elif value is None and contact.day:
      fields[name] = contact.day.strftime('--%m-%d')
  return fields


@app.route('/contacts/<name>/')
@auth.login_required
def contacts_sheet(name):
  """What is in the sheet. Without the permission, the form that asks for it."""
  picker = picker_or_404(name)
  contacts, off = contacts_now()
  rows = []
  if contacts:
    here = picker()
    rows = [(contact, here.row(contact)) for contact in contacts]
  with speaking(picker):
    response = flask.make_response(
      flask.render_template(
        'bit/contact_pick.html',
        name=name,
        rows=[(contact, row, for_script(contact, row)) for contact, row in rows],
        contacts=contacts,
        off=off,
      )
    )
  response.headers['Cache-Control'] = 'private, no-store'
  return response


@app.route('/contacts/<name>/ask/', methods=['POST'])
@auth.login_required
def contacts_sheet_ask(name):
  picker = picker_or_404(name)
  if not ContactsForm().validate_on_submit():
    flask.abort(400)
  back = util.get_next_url()  # the page with the form
  if allowed() and not flask.request.form.get('other'):
    return flask.redirect(back + SAID_YES)
  with speaking(picker):
    return ask_google(ASKED, [name, back]) or sorry(picker, back)


def sorry(picker, back):
  with speaking(picker):
    flask.flash(_('Οι επαφές σου δεν άνοιξαν. Δοκίμασε ξανά.'), category='danger')
  return flask.redirect(back)


@app.route('/contacts/back/')
@auth.login_required
def contacts_sheet_back():
  (name, back), said_yes = google_said(ASKED)
  return flask.redirect(back + SAID_YES) if said_yes else sorry(PICKERS[name], back)

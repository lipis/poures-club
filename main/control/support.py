"""The pages of the support (support.py).

/support/ is the phone: the language first for whoever has never picked one, then what it is
about and the words. What was said opens on /support/<ref>/ for whoever said it, by their
account or by the token in its address, which their browser remembers in a cookie. Whoever
answers has all of them on /support/desk/ and each on /support/desk/<number>/.

A conversation is one page for both sides (support/talk.html), with the same taps: desk says
which side it is. An open page asks for the lines again every few seconds (?step=), and what
is tapped there comes back as the lines alone (live), so that on a phone the keyboard stays
where it is. Without a script every tap is a page like any other (site/support.ts)."""

import collections
from datetime import datetime
import hashlib
import logging
import re
from urllib.parse import urlparse
import uuid

import flask
from google.appengine.ext import ndb
import markupsafe
import wtforms

import auth
import former
import i18n
import model
import push
import slam_store
import support
import util

from i18n import gettext as _

from main import app
from .chess_profile import time_text
from .history import viewer
from .og import scene_url
from .page_qr import club_at
from .team import TeamTapForm
from .team import tapped_or_400

COOKIE = 'support'
REMEMBERED = 5  # conversations, by a browser
DAYS = 90
REF = re.compile(r'\d{1,9}-[0-9a-f]{16}')

SHOWN = 60  # solved ones, on the desk
SHORT = 140  # letters of what was said, in a list

# In its own words, before we know which ones to use.
HELLOS = {'el': 'Γεια σου!', 'en': 'Hello!', 'es': '¡Hola!', 'da': 'Hej!', 'ru': 'Привет!'}
FLAGS = {code: (flag, name) for code, name, flag, _locale in i18n.SWITCH}

# line: of model.SupportTalk. day: when it is the first one of its day. mine: whether it is of
# the side of whoever is looking. who: the account behind it, None where they don't see it.
# said: [(name, words)] of the others, where the club had a vote on it.
Row = collections.namedtuple('Row', 'line at day mine who said')

# A conversation in a list. user_db: whoever wrote it, None without an account. text: the last
# thing that was said. waits: for how long, '' when nothing does. at: when it was, with its
# hour today. here: they have it open now.
Card = collections.namedtuple('Card', 'talk user_db topic text waits at here')

# url, label, count: of the sign in the header.
Sign = collections.namedtuple('Sign', 'url label count')


class SayForm(TeamTapForm):
  text = wtforms.TextAreaField(
    filters=[util.strip_filter, lambda text: (text or '').replace('\r\n', '\n')],
    validators=[
      wtforms.validators.DataRequired(),
      wtforms.validators.Length(max=support.LONGEST),
    ],
  )


def for_everybody(view):
  """Whoever comes from outside for a team changes nothing on the site, but can ask."""
  view.takes_outsiders = True  # see auth.outsiders_only_watch()
  return view


def quiet(response):
  """Nothing on the way keeps a copy of what somebody said."""
  response = flask.make_response(response)
  response.headers['Cache-Control'] = 'no-store'
  return response


###############################################################################
# What the browser of somebody without an account remembers
###############################################################################
def remembered():
  return REF.findall(flask.request.cookies.get(COOKIE) or '')[:REMEMBERED]


def remember(response, talk_db):
  """Theirs open in this browser. Once they have an account it has nothing to remember."""
  if talk_db.user_key:
    if flask.request.cookies.get(COOKIE):
      response.delete_cookie(COOKIE)
    return response
  refs = [talk_db.ref, *(ref for ref in remembered() if ref != talk_db.ref)]
  response.set_cookie(
    COOKIE,
    '.'.join(refs[:REMEMBERED]),
    max_age=DAYS * 24 * 3600,
    httponly=True,
    samesite='Lax',
    secure=flask.request.is_secure,
  )
  return response


def is_busy(user_db, is_new):
  """Whether the lines are busy for somebody who isn't one of us and has written too much. App
  Engine lets nobody else say where they write from."""
  if user_db and user_db.in_crew:
    return False
  address = flask.request.headers.get('X-Appengine-User-Ip') or flask.request.remote_addr
  return support.too_many('u%d' % user_db.key.id() if user_db else address, is_new)


###############################################################################
# The phone
###############################################################################
def picked_about(keys):
  """What it is about before they press anything: what the link says, or the club of the page
  that they come from. None when nothing says so."""
  about = flask.request.args.get('about')
  if about is None:
    came = flask.request.headers.get('HX-Current-URL') or flask.request.referrer or ''
    about = club_at(urlparse(came).path or '/') or None
  if about == support.JOB and support.is_wanted():
    return about
  return about if about in [key.about for key in keys] else None


def error_code():
  """Of the page that didn't work, when they come from it."""
  code = flask.request.values.get('code', type=int)
  return code if code and 400 <= code < 600 else None


@app.route('/support/')
def support_home():
  user_db, refs = auth.account_db(), remembered()
  keys = support.keypad(user_db)
  cards = cards_of(support.of(user_db, refs))
  return quiet(
    flask.render_template(
      'support/phone.html',
      title='Support',
      html_class='support-page',
      description=_('Μίλα με το support. Σου απαντάει άνθρωπος.'),
      og_image=scene_url('og_support'),
      # The crew has been reading the site for years.
      asks_lang=not (i18n.cookie_lang() or (user_db and (user_db.picked_lang or user_db.in_crew))),
      hellos=HELLOS,
      user_db=user_db,
      who=support.caller(user_db, user_db) if user_db else None,
      keys=keys,
      about=picked_about(keys),
      code=error_code(),
      open_cards=[card for card in cards if not card.talk.solved],
      old_cards=[card for card in cards if card.talk.solved],
      is_wanted=support.is_wanted(),
      waiting=len(support.waiting(viewer())),
      **on_the_page(user_db),
    )
  )


def on_the_page(user_db):
  """What both kinds of page need."""
  return {
    'says': support.SAYS,
    'topic': support.topic,
    'mark': uuid.uuid4().hex[:12],
    'longest': support.LONGEST,
    'longest_name': support.LONGEST_NAME,
    'is_agent': support.in_agents(user_db),
    'is_in': support.is_in(),
    'answers': support.answers(viewer()),
  }


@app.route('/support/', methods=['POST'])
@for_everybody
def support_begin():
  tapped_or_400()
  user_db, form = auth.account_db(), SayForm()
  again = flask.redirect(flask.url_for('support_home', about=flask.request.form.get('about')))
  # Nobody sees the fax: only a robot has one.
  if flask.request.form.get('fax') or not form.validate():
    return again
  if is_busy(user_db, is_new=True):
    flask.flash(_('Όλες οι γραμμές είναι πιασμένες. Ξαναπάρε σε λίγο.'), category='warning')
    return again
  if user_db:
    support.adopt(user_db, remembered())
  known = [key.about for key in support.keypad(user_db)] + [support.JOB]
  about = flask.request.form.get('about') or ''
  talk_db = support.begin(
    user_db,
    form.text.data,
    mark=marked(),
    prompt=support.in_agents(user_db),
    name='' if user_db else (util.param('name') or '').strip()[: support.LONGEST_NAME],
    lang=i18n.get_lang(),
    about=about if about in known else support.GENERAL,
    code=error_code(),
  )
  return remember(flask.redirect(flask.url_for('support_talk', ref=talk_db.ref)), talk_db)


def marked():
  """What tells one tap from the same one again."""
  return (flask.request.form.get('mark') or '')[:12]


###############################################################################
# A conversation, from either side
###############################################################################
def theirs_or_stop(ref):
  """(a conversation, whoever wrote it) for whoever wrote it. Without an account nobody hears
  whether there is one of a member with that number."""
  user_db = auth.account_db()
  talk_db, has_token = support.by_ref(ref)
  if talk_db and not talk_db.user_key and has_token:
    return talk_db, user_db
  if not user_db:
    flask.abort(flask.redirect(flask.url_for('signin', next=flask.request.url)))
  if talk_db and talk_db.user_key == user_db.key:
    return talk_db, user_db
  if talk_db and support.answers(user_db, talk_db.about):
    flask.abort(flask.redirect(flask.url_for('support_answer', number=talk_db.number)))
  flask.abort(404)


def ours_or_404(number):
  """(a conversation, whoever is looking) for whoever answers. For everybody else there is no
  such page."""
  me, talk_db = viewer(), support.get(number)
  if not talk_db or not support.answers(me, talk_db.about):
    flask.abort(404)
  return talk_db, me


def side(ref, number):
  """(the conversation, whoever is looking, whether from the desk)."""
  if number is None:
    return *theirs_or_stop(ref), False
  return *ours_or_404(number), True


def address(talk_db, desk, endpoint=''):
  if desk:
    return flask.url_for('support_answer' + endpoint, number=talk_db.number)
  return flask.url_for('support_talk' + endpoint, ref=talk_db.ref)


def rows_of(talk_db, me, desk, asker_db):
  shows = desk or support.shows(me)
  ids = {line['by'] for line in talk_db.lines if line['desk'] and line['by']} if shows else set()
  who = {user_id: model.User.get_by_id(user_id) for user_id in ids}
  rows, day = [], None
  for line in talk_db.lines:
    at = slam_store.to_local(support.at(line))
    is_new, day = at.date() != day, at.date()
    by_db = who.get(line['by']) if line['desk'] else asker_db
    said = [
      (former.member(ndb.Key(model.User, one['by'])).nickname, one['text'])
      for one in line.get('said', ())
    ]
    rows.append(Row(line, at, day if is_new else None, line['desk'] == desk, by_db, said))
  return rows


def lines_of(talk_db, me, desk):
  """What was said so far, as a piece of the page that says which one it is (data-step)."""
  on_line = support.on_line(talk_db, desk)
  if desk:
    support.sit(me)
  asker_db = talk_db.user_key.get() if talk_db.user_key else None
  text = flask.render_template(
    'support/lines.html',
    talk=talk_db,
    desk=desk,
    me=me,
    rows=rows_of(talk_db, me, desk, asker_db),
    other=asker_db if desk else None,
    is_here=desk and 'them' in on_line,
    is_writing=support.is_writing(talk_db, not desk),
    said_last=support.words(talk_db)[-1]['desk'] == desk,
    is_read=not support.unheard(talk_db, desk),
    is_answered=support.was_answered(talk_db),
    is_agent=not desk and support.in_agents(me),
    is_ours=not desk and support.shows(me),
    ahead=support.ahead(talk_db) if talk_db.waits and not desk else 0,
    can_take_back=support.may_take_back(talk_db, me, desk),
    act=lambda what: address(talk_db, desk, '_' + what),
    today=slam_store.today(),
  )
  step = step_of(text)
  is_new = ' data-new' if support.unheard(talk_db, not desk) else ''
  return markupsafe.Markup(
    '<div class="support-lines" id="support-lines" role="log" data-step="%s"%s>%s</div>'
  ) % (step, markupsafe.Markup(is_new), markupsafe.Markup(text)), step


def step_of(text):
  return hashlib.md5(text.encode()).hexdigest()[:12]


def page_of(talk_db, me, desk):
  asker_db = talk_db.user_key.get() if talk_db.user_key else None
  others = support.of(asker_db) if desk else support.of(me, remembered())
  others = [db for db in others if db.key != talk_db.key]
  if desk:
    others = [db for db in others if support.answers(me, db.about)]
  return quiet(
    flask.render_template(
      'support/talk.html',
      title='Support %s' % number_text(talk_db),
      html_class='support-page support-talk-page',
      talk=talk_db,
      desk=desk,
      me=me,
      asker_db=asker_db,
      name=support.name_of(talk_db, asker_db),
      who=support.caller(asker_db, me) if asker_db and desk else None,
      flag=FLAGS.get(talk_db.lang) if desk else None,
      phone_url=asker_db.whatsapp_url() if desk and asker_db and me.sees_phone_of(asker_db) else '',
      rings=(push.has_devices(asker_db) or bool(model.SupportDevice.of(talk_db.number)))
      if desk
      else None,
      push_key='' if me else push.public_key(),
      lines=lines_of(talk_db, me, desk)[0],
      is_full=len(talk_db.lines) >= support.MOST,
      others=cards_of(others),
      address=lambda what='': address(talk_db, desk, what),
      address_of=lambda other_db: address(other_db, desk),
      # Of whoever writes from this side: the desk has no prompt.
      **on_the_page(None if desk else me),
    )
  )


def number_text(talk_db):
  return '#%04d' % talk_db.number


app.jinja_env.filters['support_number'] = number_text


def after(talk_db, me, desk):
  """The answer to a tap: the lines alone for the page that asked for them like that. With
  nothing left of it, the phone again."""
  if not talk_db:
    return flask.redirect(flask.url_for('support_desk' if desk else 'support_home'))
  if flask.request.form.get('live'):
    return quiet(lines_of(talk_db, me, desk)[0])
  return flask.redirect(address(talk_db, desk))


# Each of these is there twice: for whoever asked, and for whoever answers.
def both(what='', **options):
  """The addresses of something that both sides do."""

  def decorate(view):
    path, name = '%s/' % what if what else '', '_' + what if what else ''
    desk = auth.login_required(view)
    for start, rule, opens in (
      ('answer', 'desk/<int:number>', desk),
      ('talk', '<ref>', for_everybody(view)),
    ):
      app.add_url_rule(
        '/support/%s/%s' % (rule, path), 'support_%s%s' % (start, name), opens, **options
      )
    return view

  return decorate


@both(methods=['GET', 'POST'])
def support_talk_view(ref=None, number=None):
  """What was said. A POST says something more."""
  talk_db, me, desk = side(ref, number)
  if flask.request.method == 'GET':
    return page_of(talk_db, me, desk)
  tapped_or_400()
  form = SayForm()
  if not form.validate():
    return after(talk_db, me, desk)
  if not desk and is_busy(me, is_new=False):
    flask.abort(429)
  if me and not desk:
    support.adopt(me, [talk_db.ref])
  found = support.say(
    talk_db,
    me,
    form.text.data,
    desk,
    mark=marked(),
    prompt=not desk and support.in_agents(me),
    lang='' if desk else i18n.get_lang(),
  )
  talk_db = found or talk_db
  response = flask.make_response(after(talk_db, me, desk))
  return response if desk else remember(response, talk_db)


@both('live')
def support_live_view(ref=None, number=None):
  """The lines as they are now, 204 while they are the ones of ?step=. ?writes=1: they are in
  the middle of one more."""
  talk_db, me, desk = side(ref, number)
  if flask.request.args.get('writes'):
    support.writes(talk_db, desk)
  lines, step = lines_of(talk_db, me, desk)
  return quiet(('', 204) if flask.request.args.get('step') == step else lines)


@both('read', methods=['POST'])
def support_read_view(ref=None, number=None):
  """They have it in front of them (site/support.ts)."""
  talk_db, _me, desk = side(ref, number)
  tapped_or_400()
  support.read(talk_db, desk)
  return '', 204


@both('back', methods=['POST'])
def support_back_view(ref=None, number=None):
  """The Undo of the last thing that they said or did."""
  talk_db, me, desk = side(ref, number)
  tapped_or_400()
  return after(support.take_back(talk_db, me, desk), me, desk)


@both('solved', methods=['POST'])
def support_solved_view(ref=None, number=None):
  talk_db, me, desk = side(ref, number)
  tapped_or_400()
  return after(support.solve(talk_db, me, desk) or talk_db, me, desk)


@app.route('/support/<ref>/bell/', endpoint='support_talk_bell', methods=['POST'])
@for_everybody
def support_bell(ref):
  """{"subscription": {...}}: the phone of somebody without an account. It rings for all that
  this browser remembers."""
  talk_db, _me = theirs_or_stop(ref)
  data = flask.request.get_json(silent=True) or {}
  talk_dbs = {db.number: db for db in [talk_db, *support.of(None, remembered())]}
  if not support.turn_on(talk_dbs.values(), data.get('subscription'), i18n.get_lang()):
    flask.abort(400)
  return flask.jsonify(on=True)


###############################################################################
# The desk
###############################################################################
def cards_of(talk_dbs):
  now, cards = datetime.utcnow(), []
  for talk_db, user_db in zip(talk_dbs, support.people(talk_dbs)):
    since, at = support.since(talk_db), slam_store.to_local(talk_db.last)
    is_today = at.date() == slam_store.today()
    cards.append(
      Card(
        talk_db,
        user_db,
        support.topic(talk_db.about),
        support.words(talk_db)[-1]['text'][:SHORT],
        time_text((now - since).total_seconds()) if since else '',
        at.strftime('%H:%M') if is_today else i18n.format_date(at, 'tiny'),
        not talk_db.solved and 'them' in support.on_line(talk_db),
      )
    )
  return cards


def desk_or_404():
  me = viewer()
  if not support.answers(me):
    flask.abort(404)
  # Whoever writes sees that somebody is there.
  support.sit(me)
  return me


def desk_rows(me):
  """What waits, what has its answer and what is solved, as a piece of the page like the lines
  of a conversation."""
  last = model.SupportTalk.query().order(-model.SupportTalk.last).fetch(3 * SHOWN)
  waits = model.SupportTalk.query(model.SupportTalk.waits == True)  # noqa: E712
  talk_dbs = {db.number: db for db in [*last, *waits] if support.answers(me, db.about)}.values()
  solved = [db for db in talk_dbs if db.solved][:SHOWN]
  text = flask.render_template(
    'support/desk_rows.html',
    groups=[
      ('waits', _('Περιμένουν'), cards_of(support.in_line([db for db in talk_dbs if db.waits]))),
      (
        'open',
        _('Απαντήσαμε'),
        cards_of([db for db in talk_dbs if not db.waits and not db.solved]),
      ),
      ('solved', _('Λύθηκαν'), cards_of(solved)),
    ],
    names=support.name_of,
    flags=FLAGS,
    me=me,
  )
  step = step_of(text)
  return markupsafe.Markup(
    '<div class="support-rows" id="support-desk" data-step="%s">%s</div>'
  ) % (
    step,
    markupsafe.Markup(text),
  ), step


@app.route('/support/desk/')
@auth.login_required
def support_desk():
  me = desk_or_404()
  return quiet(
    flask.render_template(
      'support/desk.html',
      title='Support',
      html_class='support-page support-desk-page',
      rows=desk_rows(me)[0],
    )
  )


@app.route('/support/desk/live/')
@auth.login_required
def support_desk_live():
  rows, step = desk_rows(desk_or_404())
  return quiet(('', 204) if flask.request.args.get('step') == step else rows)


###############################################################################
# On the other pages
###############################################################################
@app.template_global()
def support_sign():
  """The headset in the header: for the desk how many wait, for whoever asked that there is an
  answer. None for everybody else, and on the pages of the support. Never breaks a page."""
  try:
    if (flask.request.endpoint or '').startswith('support_'):
      return None
    waits = support.waiting(viewer())
    if waits:
      only = waits[0].number if len(waits) == 1 else None
      url = flask.url_for('support_answer', number=only) if only else flask.url_for('support_desk')
      label = i18n.plural(
        len(waits), 'Κάποιος περιμένει στο support', '{n} περιμένουν στο support'
      ).format(n=len(waits))
      return Sign(url, label, len(waits))
    ref = support.answered(auth.account_db(), remembered())
    if ref:
      return Sign(flask.url_for('support_talk', ref=ref), _('Σου απάντησε το support'), 1)
  except Exception:
    app.logger.exception('support.sign failed')
  return None


@app.template_global()
def support_waiting():
  """How many wait for whoever is looking."""
  return len(support.waiting(viewer()))


###############################################################################
# Every day
###############################################################################
@app.route('/admin/cron/support/')
@auth.cron_required
def admin_cron_support():
  """Solves what has been quiet since our answer, forgets what visitors said long ago, and
  reminds the admins of whoever still waits."""
  now = datetime.utcnow()
  line = 'cron.support solved=%d gone=%d late=%d' % (*support.tidy(now), support.remind(now))
  logging.info(line)
  return line

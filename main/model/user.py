from datetime import date
import hashlib
import re

import flask
from google.appengine.ext import ndb

from api import fields
import academy
import model
import clubs
import countries
import greek
import i18n
import mentors
from once import once
import races
import util
import config


# What `seen` used to be set to for a player with no matches.
NO_MATCH = date(2020, 1, 1)


class Career(ndb.Model):
  """What somebody from outside says about their work, or before that whoever put them in
  the list (teams.py)."""

  sport = ndb.StringProperty()  # teams.SPORTS
  role = ndb.StringProperty()  # teams.ROLES
  since = ndb.IntegerProperty()  # the year they started
  moments = ndb.TextProperty()  # their athletes and their best days, a line each
  # They have asked to be in the list, and aren't in it for everybody yet (User.is_walk_on).
  walk_on = ndb.BooleanProperty(default=False)


class User(model.Base):
  name = ndb.StringProperty(required=True, verbose_name='Όνομα')
  # A member has one username, and it is here twice. The nickname is how they wrote it,
  # Νίκος Π., and what everybody sees. The username is made from it for the address of their
  # page, /nikos.p/, and nobody types that one. They change together, in rename().
  nickname = ndb.StringProperty(required=True)
  username = ndb.StringProperty(required=True)
  # Only of the few that the code calls by name (own_pages.NAMES), once they have picked
  # another username: the name that it knows them by. Nobody's old address is kept.
  code_name = ndb.StringProperty(default='')
  email = ndb.StringProperty(default='')
  phone = ndb.StringProperty(default='', verbose_name='Τηλέφωνο')
  # One per account they sign in with ('google_123'; 'federated_456' is Google
  # through App Engine). Google is the only sign-in (Lipis, 2026-12-22); older
  # members may still have a 'facebook_' or 'github_' one that does nothing.
  auth_ids = ndb.StringProperty(repeated=True)
  # When they first signed in to an account the admin had already made for them
  # (auth.create_user_db). None for those who signed up themselves, and for
  # everyone who connected before this was kept (2026-12-22).
  connected = ndb.DateTimeProperty()
  active = ndb.BooleanProperty(default=True)
  admin = ndb.BooleanProperty(default=False)
  # From outside, for somebody's team (teams.py), and not a member. They sign in on their
  # own (auth.outsider_sign_in), and whatever goes through everybody asks members(). A
  # member who is in a team has nothing about it here.
  outsider = ndb.BooleanProperty(default=False)
  career = ndb.LocalStructuredProperty(Career)  # theirs, None of a member
  # gae-init's permission strings. There's no 'player' one any more: the
  # Tennis club is the ranking (User.is_player, migrate.py).
  permissions = ndb.StringProperty(repeated=True)
  # The email came from their Google account or the admin, so it's safe to join
  # a Google sign-in with. Never shown or asked for: it's only
  # False for an address a member once typed themselves, until their next
  # Google sign-in puts Google's in its place (take_google_email).
  verified = ndb.BooleanProperty(default=False)
  elo = ndb.FloatProperty(default=0)
  rank = ndb.IntegerProperty(default=1000)
  # The day of their last tennis match, None without one. Read it as
  # last_match: old records may hold NO_MATCH instead of None.
  seen = ndb.DateProperty()
  sets_won = ndb.IntegerProperty(default=0)
  sets_lost = ndb.IntegerProperty(default=0)
  streak = ndb.IntegerProperty(default=0)
  # Surface picked on the last match this user logged: the default for the next.
  last_surface = ndb.StringProperty(default='hard')
  # Install-as-app prompts: when the player closed them, and when the app was
  # first seen installed (control/pwa.py).
  app_hidden = ndb.DateProperty()
  app_installed = ndb.DateProperty()
  # When they started the tour of the clubs, and when they said no to it on
  # the homepage (control/tour.py). Up to PR 309 a no was a tour_seen too.
  tour_seen = ndb.DateProperty()
  tour_hidden = ndb.DateProperty()
  # The easter eggs they have found (eggs.py): {egg: the day}. Admin only.
  eggs = ndb.JsonProperty(default={}, indexed=False)
  # When they found the last one: their badge and the hidden page.
  eggs_all = ndb.DateTimeProperty()
  # Their own year in review (my_year.py), as years: the last one they looked
  # at, whose homepage card they closed, and that their phone was told about.
  year_seen = ndb.IntegerProperty(default=0, indexed=False)
  year_hidden = ndb.IntegerProperty(default=0, indexed=False)
  year_told = ndb.IntegerProperty(default=0, indexed=False)
  # Uploaded photo (model.UserPhoto): 0 if none, otherwise a timestamp that
  # changes with every upload, so its URL can be cached for good.
  photo = ndb.IntegerProperty(default=0)
  # Profile picture Google sent on the last Google sign-in ('' if none). Used
  # before Gravatar when there's no uploaded photo (auth/google.py).
  google_photo = ndb.StringProperty(default='', indexed=False)
  # When the member closed the homepage "finish your profile" card (photo and
  # WhatsApp phone, control/photo.py). Kept under its old name.
  photo_hidden = ndb.DateProperty()
  # Tags: Founder is set by the admin only; clubs are keys from clubs.CLUBS, the
  # ones that opened their door to them (invites.py). Tennis is the ranking.
  founder = ndb.BooleanProperty(default=False, verbose_name='Founder')
  clubs = ndb.StringProperty(repeated=True, verbose_name='Clubs')
  # The badge on the page of a founder, turned off by nobody but themselves (founders.py).
  founder_badge_off = ndb.BooleanProperty(default=False, indexed=False)
  # Their number in the fan club, None without one. What they are a fan of is in model.Fan, and
  # for some it is nothing any more (fans.py).
  fan = ndb.IntegerProperty(indexed=False)
  # One of a kind: the member who came up with the name "Poures". Admin only,
  # and only one member at a time holds it (control/user.py).
  named_poures = ndb.BooleanProperty(default=False, verbose_name='Godfather')
  # The owner of Stoixismash (slips.py). Admin only, and one member at a time, like the last one.
  owns_smash = ndb.BooleanProperty(default=False, verbose_name='Owner of Stoixismash')
  # The roster of Stoixismash (chips.py): '' for whoever has nothing to do with it and for a
  # member who is on it as such, 'asked' once they signed, and 'in' or 'out' by its owner.
  smash = ndb.StringProperty(default='')
  smash_signed = ndb.DateTimeProperty(indexed=False)
  smash_agreed = ndb.DateTimeProperty(indexed=False)
  # The Poures Academy (academy.py): the place of the branch that they own, as an admin typed
  # it, or with the next one the branch that they co-own and run the tennis of. Admin only.
  academy = ndb.StringProperty(default='', verbose_name='Poures Academy')
  academy_tennis = ndb.BooleanProperty(default=False, verbose_name='Co-owner, runs the tennis')
  # The other branches that are theirs to run (branches.py), by key. The admins give them, and
  # the ones above and `owns` (control/branch.py).
  branches = ndb.StringProperty(repeated=True)
  # When they last signed for what they run: {key: [which rules, 'YYYY-MM-DD', [each of them]]}.
  # And when they gave their word (summit_crew.WORD).
  rules_read = ndb.JsonProperty(default={}, indexed=False)
  # How far they are with the training for it (training.py), by key: {given: when, for whoever
  # got it since there is one, opened: when they first saw their contract, did: [steps], no: when
  # they said no to it, done: the day that they signed, wants: what they wrote on it, by: [the
  # admin who signed for the club, the day], where the CEO has it}. And the day that they put its
  # line off.
  training = ndb.JsonProperty(default={}, indexed=False)
  training_hidden = ndb.DateProperty(indexed=False)
  # The summits (summit_crew.py): 'in' or 'out' by whoever runs them, and '' for the rest, who
  # are in if they have been to one.
  summits = ndb.StringProperty(default='', indexed=False)
  # Warcraft III club members: their race (races.RACES key, '' for none),
  # picked on their profile or by the admin.
  race = ndb.StringProperty(default='', verbose_name='Η φυλή σου στο Warcraft III')
  # Club owners: keys from clubs.CLUBS. The admin picks them, and each club has one
  # owner at most; giving a club to a member takes it off the last one
  # (control/branch.py). An owner can hand theirs over (control/club.py). Owners are always in the clubs they own.
  owns = ndb.StringProperty(repeated=True, verbose_name='Owner of')
  # The members see the day and the month (birthdays.py). The year is
  # for the member and the admin, and for the others only when world_open.
  # Never on a public page or in the API.
  birthday = ndb.DateProperty(verbose_name='Γενέθλια')
  # The hour of it, in Greek time, if they gave it on their Panta Rhei page,
  # the only one that counts from there. For the same eyes as the year.
  birth_time = ndb.TimeProperty(indexed=False)
  # Panta Rhei (panta_rhei.py): they let the other members into their worlds,
  # where their age shows. Only they turn it on or off (control/world.py).
  world_open = ndb.BooleanProperty(default=False)
  # Country of residence (countries.COUNTRIES key, Greece by default), which nobody else
  # sees. Of an outsider it is any flag (flags.WORLD), next to their name everywhere.
  country = ndb.StringProperty(default=countries.DEFAULT, verbose_name='Χώρα διαμονής')
  # What a player says about their tennis, one tap each and only for fun: keys of
  # tennis_profile.PICKS, '' until they pick. The flag is any (flags.WORLD), or the
  # club's own, and has nothing to do with the country above.
  tennis_flag = ndb.StringProperty(default='', indexed=False)
  tennis_hand = ndb.StringProperty(default='', indexed=False)
  tennis_backhand = ndb.StringProperty(default='', indexed=False)
  tennis_shot = ndb.StringProperty(default='', indexed=False)
  tennis_camp = ndb.StringProperty(default='', indexed=False)
  # chess.com username of a chess club member, as they typed it; matched in
  # lower case with the games on /clubs/chess/ (chess_club.py).
  chess = ndb.StringProperty(default='', verbose_name='Όνομα στο chess.com')
  # Their flag on the chess pages: any (flags.WORLD) or the club's own. It starts as the one
  # of their chess.com account, and from there it's up to them (control/chess_profile.py).
  chess_flag = ndb.StringProperty(default='', indexed=False)
  # The clubs of the watches (clubs.GARMIN): where their records come from, 'garmin', 'apple' or
  # 'strava' (watches.py). One place, never two. Garmin is for whoever never picked, and
  # the other two only come with a file of theirs (model.Watch).
  watch = ndb.StringProperty(default='garmin')
  # Their Garmin Connect id (the end of their profile link), for the personal records
  # on the pages of those clubs (garmin_club.py, trails.py). It counts while the one
  # above is Garmin. Cleared when they leave all of them.
  garmin = ndb.StringProperty(default='', verbose_name='Garmin Connect')
  # Poker club: the one site they play on online (a poker_online.SITES key, 'none'
  # for nowhere, '' until they say) and their name there. Only for whoever sees
  # the club's money, never on a public page or in the API (poker_online.py).
  poker_site = ndb.StringProperty(default='', verbose_name='Παίζεις online;')
  poker_username = ndb.StringProperty(default='', verbose_name='Το όνομά σου στο τραπέζι')
  # Their name on Instagram, without the @. It comes only with a yes to the one question
  # about it (instagram.py): everybody sees it, and may tag them. A no is kept too, so that
  # nobody asks again, and the two are never there together.
  instagram = ndb.StringProperty(default='', indexed=False, verbose_name='Instagram')
  instagram_no = ndb.BooleanProperty(default=False, indexed=False)
  # An Agent's answer about the pattern in their number (tracer.py): 'asked' or 'luck', and the
  # mark of the one that it is about. '' until they say, and the other Agents don't see it.
  trace = ndb.StringProperty(default='', indexed=False)
  # The language they last picked with the flags, for the site on all their
  # devices (i18n.get_lang) and their notifications (push.in_lang). There's no
  # field for it on the profile.
  lang = ndb.StringProperty(default=i18n.DEFAULT)
  # Whether they did pick it: every older member has a Greek they never chose.
  lang_picked = ndb.BooleanProperty(default=False, indexed=False)

  @property
  def picked_lang(self):
    """The language they picked themselves, None if they never have."""
    if self.lang in i18n.LANGUAGES and (self.lang_picked or self.lang != i18n.DEFAULT):
      return self.lang
    return None

  def pick_lang(self, code):
    """The caller saves."""
    self.lang = code
    self.lang_picked = True

  def has_permission(self, perm):
    return self.admin or perm in self.permissions

  def is_club_member(self):
    """Who sees other members' phones (WhatsApp): ranked players, founders
    and admins. Anyone can sign in, so a fresh account doesn't count."""
    return bool(self.active and (self.admin or self.founder or self.is_player))

  def sees_phone_of(self, user_db):
    """Whether they get a WhatsApp button for this member: club members do for everybody, a
    captain for whoever is in a club of theirs, and whoever manages the athletes of the
    Academy for whoever runs or rides."""
    if self.is_club_member():
      return True
    theirs = set(self.open_clubs) | set(academy.CLUBS if academy.manages(self) else ())
    return bool(self.active and theirs & set(user_db.club_tags_keys()))

  def whatsapp_url(self):
    """wa.me chat link for the phone, '' if there's no usable number.
    Members only: never put it on a public page, share card or the API."""
    return util.whatsapp_url(self.phone)

  @property
  def is_player(self):
    """In the Tennis club, which is the same as being on the ranking."""
    return clubs.TENNIS in self.club_tags_keys()

  @classmethod
  def members(cls):
    """Everybody in the crew: the active ones, and never somebody from the teams."""
    return [user_db for user_db in cls.query(cls.active == True) if not user_db.outsider]

  @classmethod
  @once
  def players(cls):
    """Everyone in the Tennis club. Sort in Python: few members, and no
    composite index to wait for after a deploy."""
    return cls.query(cls.clubs == clubs.TENNIS).fetch()

  @classmethod
  def ranked(cls, limit=None):
    """Players with a place on the ranking, by rank."""
    dbs = sorted((u for u in cls.players() if u.rank < config.MAX_PLAYERS), key=lambda u: u.rank)
    return dbs[:limit] if limit else dbs

  @classmethod
  def by_rank(cls, limit=None):
    """All players by rank (unranked ones last)."""
    dbs = sorted(cls.players(), key=lambda u: u.rank)
    return dbs[:limit] if limit else dbs

  @property
  def place(self):
    """Their number on the ranking, or None when they have none. Off it, rank
    only sorts them (task.calculate_rank), so it's never one to show."""
    return self.rank if self.elo > 0 and 0 < (self.rank or 0) < config.MAX_PLAYERS else None

  @property
  def needs_win(self):
    """In Tennis and has played, but has to win a match to get on the ranking
    (rating.winless)."""
    return bool(
      self.is_player and self.elo > 0 and self.seen and self.rank == config.MAX_PLAYERS**2
    )

  def put_in(self, club):
    """Into a club. Tennis is the ranking: the caller counts it again."""
    if club == clubs.TENNIS:
      self.put_on_ranking()
    else:
      self.clubs = clubs.clean(list(self.clubs) + [club], owns=self.owns)

  def put_on_ranking(self):
    """Into Tennis, so on the ranking."""
    self.clubs = clubs.clean(list(self.clubs) + [clubs.TENNIS], owns=self.owns)

  def take_off_ranking(self):
    """Out of Tennis, so off the ranking; their matches and Elo stay."""
    self.clubs = clubs.clean([c for c in self.clubs if c != clubs.TENNIS], owns=self.owns)
    self.rank = config.MAX_PLAYERS**2

  @property
  def mentor(self):
    """The mentor of the Poures, for life: set in code (mentors.py), never
    stored."""
    return mentors.is_mentor(self)

  def club_tags_keys(self):
    return clubs.clean(self.clubs, owns=self.owns)

  @property
  def public_club_keys(self):
    """Those of them that everybody may know (clubs.CLOSED)."""
    return clubs.in_public(self.club_tags_keys())

  @property
  def club_tags(self):
    """[(key, icon, name)] of the clubs this member is in."""
    keys = self.club_tags_keys()
    return [club for club in clubs.CLUBS if club[0] in keys]

  @property
  def wc3_race(self):
    """(key, icon, name, colour) of their Warcraft III race, or None."""
    allowed = races.can_have(self.club_tags_keys())
    return races.get(races.clean(self.race, allowed))

  def in_training(self, key):
    """Whether something that is theirs (branches.py) is still locked for them: first come the
    steps of its training, and their signature (training.py). An admin can do it anyway."""
    entry = self.training.get(key) or {}
    return bool(entry.get('given') and not entry.get('done')) and not self.admin

  @property
  def open_clubs(self):
    """The keys of the clubs that they run as their captain: a new one once they have signed for
    it, and until then no page says that it is theirs."""
    return [key for key in clubs.clean(self.owns) if not self.in_training(key)]

  @property
  def runs_smash(self):
    """The owner of Stoixismash, a new one after their training, and the admins."""
    return self.admin or (self.owns_smash and not self.in_training('stoixismash'))

  @property
  def owned_clubs(self):
    """[(key, icon, name)] of the clubs that everybody knows as theirs."""
    keys = self.open_clubs
    return [club for club in clubs.CLUBS if club[0] in keys]

  @property
  def managed_clubs(self):
    """[(key, icon, name, owner)] of the clubs this member can manage.

    Owners manage the clubs they own. The admins and the founders
    manage every club, so their menus list the clubs they are in
    too and walk the same flow; the Clubs page links to the rest.
    """
    owned = set(self.open_clubs)
    keys = owned | set(k for k in self.club_tags_keys() if self.admin or clubs.runs(self, k))
    return [club + (club[0] in owned,) for club in clubs.CLUBS if club[0] in keys]

  @property
  def plays_tennis(self):
    """In the Tennis club (on the ranking) or has played a set."""
    return self.is_player or bool(self.sets_won or self.sets_lost)

  @property
  def tennis_first(self):
    """Whether the site opens on tennis for them (Lipis, 2026-12-23): once a
    tennis player, always one, whatever they do later on. Everybody else lands
    on their own clubs (control/club_home.py) and finds all of tennis in the
    menu."""
    # Sign-ups get the starting Elo without playing, so that one says nothing.
    return self.plays_tennis or bool(self.elo and round(self.elo) != config.START_ELO)

  @property
  def is_walk_on(self):
    """From outside, and still on the way into the list, where only the members see them:
    until the Academy has signed for them too, or without one until somebody hires them
    (teams.py)."""
    return bool(self.outsider and self.career and self.career.walk_on)

  @property
  def in_lobby(self):
    """A new user: they have an account, and that is all. In no club, never on the
    ranking, neither a founder nor an admin. They open on the lobby
    (control/lobby.py) and see what a visitor does, until a club that they ask for lets
    them in (invites.py; Lipis, 2026-12-27 and 30)."""
    return not (
      self.outsider or self.admin or self.founder or self.club_tags_keys() or self.tennis_first
    )

  @property
  def in_crew(self):
    """One of us: not whoever is still in the lobby, nor somebody who only works for one of
    the members (outsider)."""
    return bool(self.active and not self.outsider and not self.in_lobby)

  def next_birthday(self, today):
    """Date of the next birthday on or after today (29 Feb -> 1 Mar), or None."""
    if not self.birthday:
      return None
    for year in (today.year, today.year + 1):
      try:
        day = self.birthday.replace(year=year)
      except ValueError:
        day = date(year, 3, 1)
      if day >= today:
        return day

  @property
  def email_locked(self):
    """They have signed in with Google: nobody changes the email any more, not
    even the admin (Lipis, 2026-12-22)."""
    return any(auth_id.startswith(('google_', 'federated_')) for auth_id in self.auth_ids)

  @property
  def signed_up(self):
    """When they came in with their Google account: the day they signed up, or
    for a member the admin had added, their first sign-in. None until then."""
    return (self.connected or self.created) if self.email_locked else None

  @property
  def last_match(self):
    """The day of their last tennis match, None if they have none."""
    return None if self.seen == NO_MATCH else self.seen

  @staticmethod
  def google_accounts(auth_ids):
    """How many Google accounts these sign-ins are. One that came in both ways
    ('google_123' and 'federated_123') counts once."""
    return len({a.split('_', 1)[1] for a in auth_ids if a.startswith(('google_', 'federated_'))})

  @property
  def lost_sign_in(self):
    """Only ever signed in with Facebook or GitHub, which are gone: they need
    a Google account on their email to get back in."""
    return bool(self.auth_ids) and not self.email_locked

  def take_google_email(self, email):
    """The address Google vouched for on a sign-in. It only replaces a missing
    one or one the member typed themselves; the rest are locked. The caller
    saves."""
    email = (email or '').lower()
    if email and not (self.email and self.verified) and self.is_email_available(email, self.key):
      self.email = email
      self.verified = True

  def avatar_url_size(self, size=None):
    if self.photo and self.key:
      return '/photo/%d/%d.jpg' % (self.key.id(), self.photo)
    return self.fallback_avatar_url(size)

  def fallback_avatar_url(self, size=None):
    if self.google_photo:
      return google_photo_url(self.google_photo, size)

    # gae-init's default: Gravatar, with a robot for anyone who has none.
    return 'https://gravatar.com/avatar/%(hash)s?d=robohash&r=x%(size)s' % {
      'hash': hashlib.md5((self.email or self.username).encode('utf-8')).hexdigest(),
      'size': '&s=%d' % size if size and size > 0 else '',
    }

  avatar_url = property(avatar_url_size)

  def has_photo(self):
    """An uploaded photo or one from Google: anything but Gravatar."""
    return bool(self.photo or self.google_photo)

  def _pre_put_hook(self):
    # Whoever takes their birthday off takes the hour with it.
    if not self.birthday:
      self.birth_time = None
    # One way to write a phone, wherever it comes from.
    self.phone = util.phone_filter(self.phone)

  @classmethod
  def _post_delete_hook(cls, key, future):
    ndb.delete_multi([ndb.Key('UserPhoto', key.id()), ndb.Key('SummitShirts', key.id())])
    # Whoever was in a Slam leaves it: out of the sign-ups, or a drop-out.
    import slam_store

    slam_store.safely(slam_store.queue_member_gone, key.id())

  @ndb.ComputedProperty
  def sets_total(self):
    return self.sets_won + self.sets_lost

  @classmethod
  def get_dbs(cls, admin=None, active=None, verified=None, permissions=None, clubs=None, **kwargs):
    return super().get_dbs(
      clubs=clubs or util.param('clubs', list),
      admin=admin or util.param('admin', bool),
      active=active or util.param('active', bool),
      verified=verified or util.param('verified', bool),
      permissions=permissions or util.param('permissions', list),
      order=util.param('order') or 'name',
      **kwargs,
    )

  # Player pages live at /<username>/, so it can't be the first part of any other page's
  # address. Most come from the app's own routes; these are served before Flask sees
  # them (app.yaml, the old site), or they are pages of the Chess club, next to the
  # ones of its players.
  RESERVED_USERNAMES = {'old', 'p', 'favicon.ico', 'championship', 'arbiter'}
  _route_usernames = None

  @staticmethod
  def link_of(name):
    """What the address of somebody's page is made of: Νίκος Π. has /nikos.p/. '' when
    there is no letter in it, because /<number>/ is a match page."""
    link = util.to_username(greek.latin(name or ''))
    return link if re.search('[a-z]', link) else ''

  @classmethod
  def is_username_reserved(cls, username):
    username = (username or '').lower()
    # /<number>/ is a match page and /<year>/ a year in review.
    if not username or username.isdigit():
      return True
    if cls._route_usernames is None:
      cls._route_usernames = set(
        rule.rule.strip('/').split('/')[0].lower()
        for rule in flask.current_app.url_map.iter_rules()
        if '<' not in rule.rule.strip('/').split('/')[0]
      )
    return username in cls.RESERVED_USERNAMES or username in cls._route_usernames

  @classmethod
  def is_username_available(cls, username, self_key=None):
    if cls.is_username_reserved(username):
      return False
    user_db = cls.known(username)
    return user_db is None or user_db.key == self_key

  @classmethod
  def name_problem(cls, name, self_key=None):
    """What is wrong with a username that somebody wants, in Greek, or None. Two that
    make the same address are the same one: Νίκος Π. and nikos.p."""
    link = cls.link_of(name)
    if not link:
      return 'Θέλει τουλάχιστον ένα γράμμα.'
    if not cls.is_username_available(link, self_key):
      return 'Αυτό το username είναι πιασμένο. Διάλεξε άλλο.'
    return None

  @classmethod
  def free_name(cls, name, taken=None, self_key=None):
    """A username for whoever hasn't picked one yet: their name, and Nikos 2 when there is
    a Nikos already. taken: the known_names of all the others, for whoever asks for many
    at once."""

    def is_free(name):
      link = cls.link_of(name)
      if taken is None:
        return cls.is_username_available(link, self_key)
      return link not in taken and not cls.is_username_reserved(link)

    if not cls.link_of(name):
      name = ('Player %s' % name).strip()
    free, n = name, 1
    while not is_free(free):
      n += 1
      free = '%s %d' % (name, n)
    return free

  @classmethod
  def name_for_new(cls, name, first):
    """The username that somebody signs up with: their first name, or Νίκος Π. when there is
    a Νίκος already, or all of their name."""
    last = [word for word in name.split() if word != first][-1:]
    for one in [first] + ['%s %s.' % (first, word[0]) for word in last] + [name]:
      if cls.link_of(one) and cls.is_username_available(cls.link_of(one)):
        return one
    return cls.free_name(name)

  def rename(self, name):
    """Their username, with the address of their page. Whoever calls it has asked
    name_problem() or free_name(), and saves."""
    import own_pages  # it needs the models

    link = self.link_of(name)
    if self.username in own_pages.NAMES and link != self.username and not self.code_name:
      self.code_name = self.username
    self.nickname, self.username = name, link

  @property
  def known_as(self):
    """What the code calls them, whatever username they have today."""
    return self.code_name or self.username

  @property
  def known_names(self):
    """What nobody else can have for an address."""
    return {self.username, self.known_as}

  @classmethod
  @once
  def known(cls, name):
    """The member that the code calls by this name (own_pages.NAMES), or None."""
    if not name:  # for the rest code_name says nothing
      return None
    return cls.get_by('username', name) or cls.get_by('code_name', name)

  @classmethod
  def is_garmin_available(cls, garmin_id, self_key=None):
    """No other member has put this Garmin Connect id (any case)."""
    garmin_id = garmin_id.lower()
    return not any(
      db.key != self_key and (db.garmin or '').lower() == garmin_id
      for db in cls.query(cls.garmin > '')
    )

  @classmethod
  def is_chess_available(cls, username, self_key=None):
    """No other chess club member has put this chess.com username (any case)."""
    username = username.lower()
    return not any(
      db.key != self_key and (db.chess or '').lower() == username
      for db in cls.query(cls.clubs == clubs.CHESS)
    )

  @classmethod
  def is_poker_username_available(cls, site, username, self_key=None):
    """No other member plays on this poker site with this name (any case)."""
    username = username.lower()
    return not any(
      db.key != self_key and (db.poker_username or '').lower() == username
      for db in cls.query(cls.poker_site == site)
    )

  @classmethod
  def with_email(cls, email):
    """The members a Google account with this email belongs to: one at most,
    unless old data has doubles. An address someone typed themselves doesn't
    count once they have a sign-in; one waiting for its first sign-in does."""
    user_dbs = cls.query(cls.email == email.lower()).fetch()
    return [u for u in user_dbs if u.verified] or [
      u for u in user_dbs if u.active and not u.auth_ids
    ]

  @classmethod
  def is_email_available(cls, email, self_key=None):
    return all(u.key == self_key for u in cls.with_email(email))

  FIELDS = {
    'active': fields.Boolean,
    'admin': fields.Boolean,
    'auth_ids': fields.List(fields.String),
    'avatar_url': fields.String,
    'email': fields.String,
    'phone': fields.String,
    'name': fields.String,
    'permissions': fields.List(fields.String),
    'username': fields.String,
  }

  FIELDS.update(model.Base.FIELDS)


def google_photo_url(url, size=None):
  """A Google profile picture at the asked size, cropped square. Google URLs
  end in a size option like '=s96-c', which can be swapped for another; any
  other URL is used as it is."""
  if not size or size <= 0 or '=' not in url.rsplit('/', 1)[-1]:
    return url
  return re.sub(r'=[\w-]*$', '=s%d-c' % size, url)

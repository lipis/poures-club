"""Who comes to the dinner of a bet, and who hears what and when (main/bet_guests.py)."""

import json
import os
import sys
import unittest
from datetime import datetime
from datetime import timedelta

MAIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'main')
sys.path.insert(0, MAIN)

import bet_guests
from bet_guests import ASKED
from bet_guests import CANT
from bet_guests import INVITED
from bet_guests import NO
from bet_guests import YES


class BetGuestsTest(unittest.TestCase):
  def setUp(self):
    self.guests, self.now, self.start = {}, datetime(2026, 12, 28, 18), None

  def later(self, minutes=11):
    self.now += timedelta(minutes=minutes)

  def do(self, step, guest_id='7', *rest):
    """Whether it changed anything. What it left goes to the datastore and back."""
    after = step(self.guests, guest_id, *rest, self.now, self.start)
    if after is not None:
      self.guests = bet_guests.load(json.loads(json.dumps(bet_guests.save(after))))
    return after is not None

  def sees(self, guest_id='7'):
    """(where the two see a guest, where the guest does)."""
    guest = self.guests.get(guest_id)
    if not guest:
      return None, None
    return (
      bet_guests.by_two(guest, self.now, self.start),
      bet_guests.by_guest(guest, self.now, self.start),
    )

  def hears(self, guest_id='7'):
    """Whether the news of a guest leaves now: a task asks, once for everything that happens."""
    guest = self.guests[guest_id]
    after = bet_guests.heard(self.guests, guest_id, guest.said, guest.at, self.now, self.start)
    if after:
      self.guests = after
    return bool(after)

  def test_an_invitation(self):
    self.assertTrue(self.do(bet_guests.invite))
    self.assertFalse(self.do(bet_guests.invite))
    self.assertEqual(self.sees(), (INVITED, None))
    self.assertFalse(self.hears())
    # For ten minutes a second tap takes it back, and nobody ever knew.
    self.assertTrue(self.do(bet_guests.refuse))
    self.assertEqual(self.guests, {})
    self.do(bet_guests.invite)
    self.later()
    self.assertEqual(self.sees(), (INVITED, INVITED))
    self.assertTrue(self.hears())
    self.assertFalse(self.hears())
    # What they drink is the yes, and that is news at once.
    self.assertTrue(self.do(bet_guests.come))
    self.assertFalse(self.do(bet_guests.come))
    self.assertEqual(self.sees(), (YES, YES))
    self.assertEqual(self.guests['7'].was, INVITED)
    self.assertTrue(self.hears())

  def test_an_invitation_that_is_taken_back_late(self):
    self.do(bet_guests.invite)
    self.later()
    self.assertTrue(self.do(bet_guests.refuse))
    self.assertEqual(self.sees(), (NO, INVITED))
    # The two change their mind again, and the guest has seen nothing.
    self.assertTrue(self.do(bet_guests.invite))
    self.assertEqual(self.sees(), (INVITED, INVITED))
    self.assertFalse(self.hears())
    # A yes that comes in the meantime gets the truth.
    self.do(bet_guests.refuse)
    self.assertTrue(self.do(bet_guests.come))
    self.assertEqual(self.sees(), (NO, NO))
    self.assertFalse(self.do(bet_guests.come))
    self.assertFalse(self.hears())

  def test_a_member_who_asks(self):
    self.assertTrue(self.do(bet_guests.come))
    self.assertFalse(self.do(bet_guests.come))
    self.assertEqual(self.sees(), (ASKED, ASKED))
    self.assertTrue(self.hears())
    # Before anybody answers they only take it back.
    self.assertTrue(self.do(bet_guests.cant))
    self.assertEqual(self.guests, {})
    self.do(bet_guests.come)
    self.assertTrue(self.do(bet_guests.invite))
    self.assertEqual((self.sees(), self.guests['7'].was), ((YES, YES), ASKED))
    self.assertTrue(self.hears())

  def test_a_no_waits_too_and_then_it_is_for_good(self):
    self.do(bet_guests.come)
    self.assertTrue(self.do(bet_guests.refuse))
    self.assertFalse(self.do(bet_guests.refuse))
    self.assertEqual(self.sees(), (NO, ASKED))
    self.assertFalse(self.hears())
    self.assertTrue(self.do(bet_guests.invite))  # that was a slip
    self.assertEqual(self.sees(), (ASKED, ASKED))
    self.do(bet_guests.refuse)
    self.later()
    self.assertEqual(self.sees(), (NO, NO))
    self.assertTrue(self.hears())
    self.assertFalse(self.do(bet_guests.come))
    self.assertFalse(self.do(bet_guests.cant))
    # Only the two can change it, and then the guest is there.
    self.assertTrue(self.do(bet_guests.invite))
    self.assertEqual(self.sees(), (YES, YES))
    self.assertTrue(self.hears())

  def test_somebody_who_cannot_come_after_all(self):
    self.do(bet_guests.invite)
    self.later()
    self.do(bet_guests.come)
    self.assertTrue(self.do(bet_guests.cant))
    self.assertFalse(self.do(bet_guests.cant))
    self.assertEqual(self.sees(), (YES, CANT))
    self.assertFalse(self.hears())
    self.assertTrue(self.do(bet_guests.come))  # that was a slip
    self.assertEqual(self.sees(), (YES, YES))
    self.assertFalse(self.hears())
    self.do(bet_guests.cant)
    self.later()
    self.assertEqual(self.sees(), (CANT, CANT))
    self.assertTrue(self.hears())
    # They may still come, and the two may ask once more.
    self.assertTrue(self.do(bet_guests.come))
    self.assertEqual((self.sees(), self.guests['7'].was), ((YES, YES), CANT))
    self.assertTrue(self.hears())
    self.do(bet_guests.cant)
    self.later()
    self.assertTrue(self.do(bet_guests.invite))
    self.assertEqual(self.sees(), (INVITED, CANT))
    self.assertTrue(self.do(bet_guests.refuse))
    self.assertEqual(self.sees(), (CANT, CANT))

  def test_a_no_to_an_invitation(self):
    self.do(bet_guests.invite)
    self.assertFalse(self.do(bet_guests.cant))  # they don't know of it yet
    self.later()
    self.assertTrue(self.do(bet_guests.cant))
    self.assertEqual(self.sees(), (INVITED, CANT))
    self.assertTrue(self.do(bet_guests.come))
    self.assertEqual(self.sees(), (YES, YES))

  def test_both_sides_at_once(self):
    self.do(bet_guests.come)
    self.do(bet_guests.invite)
    self.do(bet_guests.refuse)
    self.assertEqual(self.sees(), (NO, YES))
    self.assertTrue(self.do(bet_guests.cant))
    self.assertEqual(self.sees(), (CANT, CANT))
    self.assertFalse(self.hears())  # nobody has to
    self.do(bet_guests.come)
    self.do(bet_guests.cant)
    self.assertEqual(self.sees(), (YES, CANT))
    self.assertTrue(self.do(bet_guests.refuse))
    self.assertEqual(self.sees(), (CANT, CANT))
    self.assertFalse(self.hears())

  def test_once_the_dinner_starts_nothing_waits(self):
    self.do(bet_guests.come)
    self.do(bet_guests.invite)
    self.start = self.now + timedelta(minutes=5)
    self.do(bet_guests.cant)
    self.assertEqual(self.sees(), (YES, CANT))
    self.later(5)
    self.assertEqual(self.sees(), (CANT, CANT))
    self.assertTrue(self.hears())

  def add(self, name):
    guest_id = bet_guests.next_id(self.guests)
    after = bet_guests.add(self.guests, guest_id, name, 'k-%s' % name, '+306900000000', self.now)
    self.guests = after or self.guests
    return guest_id

  def test_somebody_who_is_not_on_the_site(self):
    guest_id = self.add('Nikos')
    self.assertEqual(guest_id, 'x1')
    self.assertEqual(self.sees(guest_id), (INVITED, INVITED))  # the link is on its way
    self.assertFalse(self.hears(guest_id))
    # The same tap again doesn't add another one.
    self.assertIsNone(bet_guests.add(self.guests, 'x1', 'Nikos', 'k', '', self.now))
    self.assertTrue(self.guests[guest_id].phone)
    self.assertTrue(self.do(bet_guests.come, guest_id))
    guest = self.guests[guest_id]
    self.assertEqual((guest.name, guest.key, guest.said), ('Nikos', 'k-Nikos', YES))
    self.assertTrue(guest.phone)  # they may have to hear when it is
    self.assertIsNone(bet_guests.forget_phones(self.guests)[guest_id].phone)
    self.assertTrue(self.hears(guest_id))
    self.assertEqual(self.add('Eleni'), 'x2')
    self.assertTrue(self.do(bet_guests.refuse, 'x2'))
    self.assertTrue(self.do(bet_guests.refuse, 'x1'))
    self.assertEqual(self.guests, {})

  def test_the_table_has_so_many_places(self):
    for n in range(bet_guests.MOST - 1):
      self.do(bet_guests.invite, str(n))
    self.do(bet_guests.come, '77')
    self.do(bet_guests.come, '78')
    self.assertTrue(self.do(bet_guests.invite, '77'))
    self.assertEqual(bet_guests.taken(self.guests), bet_guests.MOST)
    self.assertFalse(self.do(bet_guests.invite, '78'))
    self.assertFalse(self.do(bet_guests.invite, '79'))
    self.assertFalse(self.do(bet_guests.come, '80'))
    self.assertIsNone(bet_guests.next_id(self.guests))
    # Whoever is invited has a place already. One that is given back is somebody else's.
    self.later()
    self.assertTrue(self.do(bet_guests.come, '0'))
    self.do(bet_guests.cant, '0')
    self.assertTrue(self.do(bet_guests.invite, '78'))
    self.assertFalse(self.do(bet_guests.come, '0'))

  def test_the_guests_that_were_saved_before_there_were_invitations(self):
    old = {'7': 'asked', '8': 'yes', 'x1': 'yes', '9': 'no'}
    self.guests = bet_guests.load(old)
    self.assertEqual(self.sees('7'), (ASKED, ASKED))
    self.assertEqual(self.sees('x1'), (YES, YES))
    self.assertEqual(self.sees('9'), (NO, NO))
    self.assertFalse(any(self.hears(guest_id) for guest_id in old))
    self.assertTrue(self.do(bet_guests.invite))
    self.assertTrue(self.do(bet_guests.cant, '8'))
    self.assertTrue(self.do(bet_guests.refuse, 'x1'))
    self.assertEqual(self.guests['7'].said, YES)


if __name__ == '__main__':
  unittest.main()

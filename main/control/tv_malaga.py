"""The summer camp in Malaga as an ad on Poures TV (2027-01-01: "Advertise on TV, like in Spanish
... book your summer resorts for tennis in Malaga. Book early").

1. It is in Spanish for everybody, whatever the rest of the TV speaks. So its words are in here and
   in its template as they are, and not in the dictionaries.
2. A day there goes by, drawn as on the page of the camp (macro/malaga.html): the sea, the siesta,
   the sardines, and then the clay, where it stays.
3. It says to book early, and that there are no days yet, because there aren't. No price and no
   address either. A tap opens the page of the camp, which says where the days will be.

It is there while the page is: for as long as the Academy has a branch."""

import flask

import academy_store
import clubs

from .tv_spots import REST
from .tv_spots import spot


@spot('malaga', clubs.TENNIS, 'RESERVA PRONTO', 'Verano en Málaga', seconds=18)
def malaga_spot(viewer):
  if not academy_store.branch():
    return None
  return dict(
    near=REST,
    url=flask.url_for('academy_malaga'),
    why='Lo ves porque el verano empieza cuando haces la maleta.',
    news='Reserva pronto tu verano de tenis en Málaga',
  )

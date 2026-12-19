#!/usr/bin/env python3
"""Refresh main/chess/games.pgn: every finished chess.com game between Poures.

Downloads the monthly archives of every player in main/chess_club.py, plus
every member who put a chess.com username on their profile (the list at
https://poures.club/history/chess/usernames.json), from the chess.com public
API and keeps the games where both players are Poures, oldest first. Run it
from time to time and commit the PGN (and main/chess/updated.txt, the
"as of" date on the page):

  python3 bin/chess_update.py

If the site can't be reached, pass the members' usernames yourself:

  python3 bin/chess_update.py newname othername
"""

import json
import os
import sys
import time
from datetime import date
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'main'))
import chess_club  # noqa: E402

API = 'https://api.chess.com/pub/player/%s/games/archives'
HEADERS = {'User-Agent': 'poures.club chess update'}
MEMBERS = 'https://poures.club/history/chess/usernames.json'


def get(url):
  for attempt in range(4):
    try:
      request = urllib.request.Request(url, headers=HEADERS)
      return json.load(urllib.request.urlopen(request, timeout=30))
    except Exception as error:  # chess.com rate limits now and then
      if attempt == 3:
        raise
      print('retry', url, error)
      time.sleep(2 * (attempt + 1))


def members():
  """Usernames members put on their profile, or none if the site is out of reach."""
  try:
    return get(MEMBERS)
  except Exception as error:
    print('no member list from', MEMBERS, error)
    return []


def main(extra=()):
  players = {username.lower() for username, _ in chess_club.PLAYERS}
  players.update(name.lower() for name in members())
  players.update(name.lower().lstrip('@') for name in extra)
  games = {}
  for username in sorted(players):
    archives = get(API % username)['archives']
    print(username, len(archives), 'months')
    for url in archives:
      for game in get(url).get('games', []):
        white = game['white']['username'].lower()
        black = game['black']['username'].lower()
        if white in players and black in players and white != black and game.get('pgn'):
          games[game['url']] = game
  ordered = sorted(games.values(), key=lambda g: (g.get('end_time', 0), g['url']))
  with open(chess_club.PGN_PATH, 'w', encoding='utf-8') as pgn:
    for game in ordered:
      pgn.write(game['pgn'].strip() + '\n\n')
  with open(chess_club.UPDATED_PATH, 'w', encoding='utf-8') as updated:
    updated.write(date.today().isoformat() + '\n')
  print(len(ordered), 'games written to', os.path.relpath(chess_club.PGN_PATH, ROOT))


if __name__ == '__main__':
  main(sys.argv[1:])

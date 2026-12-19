#!/usr/bin/env python3
"""Refresh main/chess/games.pgn: every finished chess.com game between Poures.

Downloads the monthly archives of every player in main/chess_club.py, plus
every member who put a chess.com username on their profile (the list at
https://poures.club/history/chess/usernames.json), from the chess.com public
API and keeps the games where both players are Poures, oldest first. It also
writes main/chess/updated.txt, the "as of" date on the page.

  python3 bin/chess_update.py              # every month of every player
  python3 bin/chess_update.py --months 2   # only the last 2 months of players
                                           # already in the PGN (new ones get
                                           # everything): the weekly run

If the site can't be reached, pass the members' usernames yourself:

  python3 bin/chess_update.py newname othername

.github/workflows/chess.yml runs it every Monday and merges the result.
"""

import argparse
import json
import os
import re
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
GAME_START = re.compile(r'\n\s*\n(?=\[Event )')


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


def split(text):
  """The games of a PGN text, each as its own PGN string."""
  return [block.strip() for block in GAME_START.split(text.strip()) if block.strip()]


def order(pgn):
  """Oldest first by end time; ties keep their order."""
  games = chess_club.parse(pgn)
  headers = games[0] if games else {}
  return (headers.get('EndDate', ''), headers.get('EndTime', ''))


def main():
  parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
  parser.add_argument('usernames', nargs='*', help='extra chess.com usernames')
  parser.add_argument('--months', type=int, default=0,
                      help='only the last N months of players already in the PGN')
  args = parser.parse_args()

  players = {username.lower() for username, _ in chess_club.PLAYERS}
  players.update(name.lower() for name in members())
  players.update(name.lower().lstrip('@') for name in args.usernames)

  games, known = {}, set()
  if args.months and os.path.exists(chess_club.PGN_PATH):
    with open(chess_club.PGN_PATH, encoding='utf-8') as pgn:
      for game in split(pgn.read()):
        headers = chess_club.parse(game)[0]
        games[headers.get('Link') or game] = game
        known.update((headers.get('White', '').lower(), headers.get('Black', '').lower()))

  for username in sorted(players):
    archives = get(API % username)['archives']
    if args.months and username in known:
      archives = archives[-args.months:]
    print(username, len(archives), 'months')
    for url in archives:
      for game in get(url).get('games', []):
        white = game['white']['username'].lower()
        black = game['black']['username'].lower()
        if white in players and black in players and white != black and game.get('pgn'):
          pgn = game['pgn'].strip()
          games[chess_club.parse(pgn)[0].get('Link') or game['url']] = pgn

  ordered = sorted(games.values(), key=order)
  with open(chess_club.PGN_PATH, 'w', encoding='utf-8') as pgn:
    for game in ordered:
      pgn.write(game + '\n\n')
  with open(chess_club.UPDATED_PATH, 'w', encoding='utf-8') as updated:
    updated.write(date.today().isoformat() + '\n')
  print(len(ordered), 'games written to', os.path.relpath(chess_club.PGN_PATH, ROOT))


if __name__ == '__main__':
  main()

#!/usr/bin/env python3
"""Refresh main/chess/games.pgn: every finished chess.com game between Poures.

Downloads the monthly archives of every player in main/chess_club.py from the
chess.com public API and keeps the games where both players are Poures, oldest
first. Run it from time to time and commit the PGN:

  python3 bin/chess_update.py
"""

import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'main'))
import chess_club  # noqa: E402

API = 'https://api.chess.com/pub/player/%s/games/archives'
HEADERS = {'User-Agent': 'poures.club chess update'}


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


def main():
  players = {username.lower() for username, _ in chess_club.PLAYERS}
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
  print(len(ordered), 'games written to', os.path.relpath(chess_club.PGN_PATH, ROOT))


if __name__ == '__main__':
  main()

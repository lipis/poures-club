"""The shapes on the back of a deck of cards (card_backs.py), as pieces of SVG.

The middle of the card is 0,0 and the pattern has a cell every 46 across and every 56.8
down, with one more between every four. A sign sits in the middle of each cell, and the
plate with the letter takes the place of nine of them.

The suits, the star and most races are Bootstrap Icons, the rest is ours.
"""

from collections import namedtuple

import clubs

ACROSS, DOWN = 23, 28.4  # half a cell

# `line`, `thin` and `fill` are the d of a cell from its left corner to its right one, for
# a row of them; `plate` is the d of the plate, from its left end and over the top; `top`
# is how high it gets.
Cut = namedtuple('Cut', 'plate top line thin fill', defaults=('', '', ''))
_DIAMOND = 'M-69 0L0-85.2 69 0 0 85.2z'
_POINT = 'l23-28.4 23 28.4'
CUTS = {
  'diamond': Cut(_DIAMOND, 85, line=_POINT),
  'ogee': Cut(
    'M-69 0C-69-42.6 0-42.6 0-85.2 0-42.6 69-42.6 69 0 69 42.6 0 42.6 0 85.2 0 42.6-69 42.6-69 0z',
    85,
    line='c0-15.6 23-12.8 23-28.4c0 15.6 23 12.8 23 28.4',
  ),
  'hexagon': Cut('M-58 0V-20L0-83 58-20V20L0 83-58 20z', 83, line='m0 10v-20l23-18.4 23 18.4m0 10'),
  'argyle': Cut(_DIAMOND, 85, fill='l23-28.4 23 28.4-23 28.4zm46 0'),
  'brick': Cut(
    'M-69 0v-14.2h23v-28.4h23v-28.4h46v28.4h23v28.4h23v28.4h-23v28.4h-23v28.4h-46v-28.4h-23v-28.4'
    'h-23z',
    71,
    line='m0 14.2v-28.4h46m0 14.2',
  ),
  'scale': Cut(
    'M-59.4 0a15 17 0 0 1 19.8-24.4a15 17 0 0 1 19.8-24.4a15 17 0 0 1 19.8-24.4'
    'a15 17 0 0 1 19.8 24.4a15 17 0 0 1 19.8 24.4a15 17 0 0 1 19.8 24.4'
    'a15 17 0 0 1-19.8 24.4a15 17 0 0 1-19.8 24.4a15 17 0 0 1-19.8 24.4'
    'a15 17 0 0 1-19.8-24.4a15 17 0 0 1-19.8-24.4a15 17 0 0 1-19.8-24.4z',
    80,
    line='m0 14.2a23 28.4 0 0 1 46 0m0-14.2',
  ),
  'spark': Cut(
    'M-69 0L-37-39.5V-45H-32.6L0-85.2 32.6-45H37V-39.5L69 0 37 39.5V45H32.6L0 85.2-32.6 45H-37V39.5z',
    85,
    line=_POINT,
    fill='m0-7l2 5 5 2-5 2-2 5-2-5-5-2 5-2zm46 7',
  ),
  'zigzag': Cut(
    'M-69 0L-66-11-54-16-52-28-40-33-38-45-26-50-24-62-13-67-10-80 0-85.2 10-80 13-67 24-62 26-50'
    ' 38-45 40-33 52-28 54-16 66-11 69 0 66 11 54 16 52 28 40 33 38 45 26 50 24 62 13 67 10 80 0'
    ' 85.2-10 80-13 67-24 62-26 50-38 45-40 33-52 28-54 16-66 11z',
    85,
    line='m0-8l23-12.4 23 12.4m0 8',
  ),
  'double': Cut(_DIAMOND, 85, line=_POINT, thin='m5.5 0l17.5-21.6 17.5 21.6-17.5 21.6zm40.5 0'),
}

# Every sign is drawn around 0,0 in about 24 by 24, in the colour of whoever uses it.
_ICON = '<path transform="translate(-10 -10)scale(1.25)" d="%s"/>'
_LINE = '<path fill="none" stroke="currentColor" stroke-width="%s" stroke-linecap="round" d="%s"/>'
SIGNS = {
  clubs.TENNIS: (
    '<g transform="rotate(42)"><ellipse cy="-5" rx="5.6" ry="7" fill="none" stroke="currentColor"'
    ' stroke-width="1.8"/><path stroke="currentColor" stroke-width=".9"'
    ' d="M-2-11V1M2-11V1M-5-7H5M-5-3H5"/><path d="M-1.3 2h2.6v10h-2.6z"/></g>'
    '<circle cx="-7" cy="-7" r="2.6"/>'
  ),
  clubs.POKER: _ICON
  % (
    'M7.184 11.246A3.5 3.5 0 0 1 1 9c0-1.602 1.14-2.633 2.66-4.008C4.986 3.792 6.602 2.33 8 0c1.398'
    ' 2.33 3.014 3.792 4.34 4.992C13.86 6.367 15 7.398 15 9a3.5 3.5 0 0 1-6.184 2.246 20 20 0 0 0'
    ' 1.582 2.907c.231.35-.02.847-.438.847H6.04c-.419 0-.67-.497-.438-.847a20 20 0 0 0 1.582-2.907'
  ),
  clubs.CHESS: (
    '<path d="M0-11.5a4.2 4.2 0 0 1 2.8 7.3H4.6l-1 2.2H2C2 1.5 3.6 4 5.6 6h-11.2C-3.6 4-2 1.5-2-2'
    'h-1.6l-1-2.2h1.8A4.2 4.2 0 0 1 0-11.5zM-7.6 7.4H7.6V11H-7.6z"/>'
  ),
  clubs.AGENTS: (
    '<path d="M-10-7h4v4h-4zM-10-1.4h4v4h-4zM-10 4.2h4v4h-4zM-2-11h4v4h-4zM-2-5.4h4v4h-4z'
    'M-2 .2h4v4h-4zM-2 5.8h4v4h-4zM6-7h4v4H6zM6-1.4h4v4H6z"/>'
  ),
  clubs.MARATHON: (
    '<path d="M-11-5.4L-6.8-7c.8 2.9 3.2 3.9 5.4 2L.8-7C2.9-2.7 5.4-.6 9.2.3 11.4.8 12 2.2 11.8 4.4'
    'H-12C-12 1-11.8-2.3-11-5.4zM-12 6h23.8v1.4c0 1.5-1 2.6-2.6 2.6H-9.4C-11 10-12 8.9-12 7.4z"/>'
  ),
  clubs.CYCLING: _LINE
  % (1.8, 'M-6.6 3.6L-2.6-4H4.6L-.4 3.6zM-3.8-6.6L-.4 3.6M6.6 3.6L3.6-7H6.4M-5.6-6.6h3.4')
  + '<g fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="-6.6" cy="3.6" r="4.8"/>'
  '<circle cx="6.6" cy="3.6" r="4.8"/></g>',
  # Two mountains, with the snow a little apart.
  clubs.TRAILS: (
    '<path d="M-2.600-11.5L1.600-3.9-.5-5-2.600-2.4-4.700-5-6.800-3.900zM-7.700-2.200L-5.100-3.100-2.600-.2-.1-3.100'
    ' 2.500-2.200 8.300 9.500H-13.500zM6.600-4.500L13.500 9.500H10.400L4.900-1.200z"/>'
  ),
  # A flake, with its six arms.
  clubs.SNOW: ''.join(
    _LINE.replace('<path', '<path transform="rotate(%d)"' % turn)
    % (1.9, 'M0 0V-11M-3.4-9.6L0-6.2 3.4-9.6')
    for turn in range(0, 360, 60)
  ),
  clubs.BULLDOGS: (
    '<path d="M-9.600-6.600a3.400 3.400 0 0 1 3.800-3.500 4.200 4.200 0 0 1 7.200-.3A3.300 3.300 0 0 1 5-6.900c0 1.500-.7 2.500-1.800 3h-11'
    'c-1.200-.5-1.800-1.500-1.800-2.700z"/><path fill-rule="evenodd" d="M-7.900-2.500H3.300V11.500H-7.900zM-5.200.2h1.900v8.600'
    'h-1.900zM-1.300.2H.6v8.600h-1.900z"/><path fill="none" stroke="currentColor" stroke-width="2.200"'
    ' d="M3.300-.8H7a2.200 2.200 0 0 1 2.200 2.200v5A2.200 2.200 0 0 1 7 8.600H3.300"/>'
  ),
  # What everybody sings into.
  clubs.STUDIO: (
    '<path d="M0-12.500a4.400 4.400 0 0 1 4.400 4.400V-1.500a4.400 4.400 0 0 1-8.800 0V-8.100A4.400 4.400 0 0 1 0-12.500z"/>'
  )
  + _LINE
  % (
    2.1,
    'M-7.800-3.500v1.800a7.800 7.800 0 0 0 15.600 0V-3.500M0 6.100V10.800M-4.800 10.900H4.800',
  ),
  clubs.WARCRAFT: ''.join(
    '<path transform="rotate(%d)" d="M-1.3-10.5L0-12.5 1.3-10.5V3h-2.6zM-4 3.6h8v1.9h-8z'
    'M-1 5.5h2V11h-2z"/>' % turn
    for turn in (45, -45)
  ),
  'padel': (
    '<path transform="rotate(42)" fill-rule="evenodd" d="M0-12.5c4.2 0 6.8 3 6.8 7 0 3.8-2.6 6-4.6 8'
    'h-4.4c-2-2-4.6-4.2-4.6-8 0-4 2.6-7 6.8-7zM-3.2-8.8v2h2v-2zM1.2-8.8v2h2v-2zM-1-5.6v2h2v-2z'
    'M-3.2-2.6v2h2v-2zM1.2-2.6v2h2v-2zM-1.5 3.6h3V12h-3z"/>'
  ),
  'beach-volley': '<circle r="9.5" fill="none" stroke="currentColor" stroke-width="1.7"/>'
  + _LINE % (1.7, 'M0-9.5C-4-5-4 1-1 5M9.2-1.5C3.5-2.5-1 0-3.5 8.5M-8-5C-3-3.5 1 1 1.5 9.3'),
  '3on3': _LINE
  % (
    1.7,
    'M-10-10.5H10V.5H-10zM-4 .5V-6h8V.5M-7 3H7M-5.5 3l1.8 8h7.4l1.8-8M-2.5 3l1.5 8M2.5 3L1 11',
  ),
  # The races of Warcraft III (races.py), in the place of its swords.
  'human': _ICON
  % (
    'M5.072.56C6.157.265 7.31 0 8 0s1.843.265 2.928.56c1.11.3 2.229.655 2.887.87a1.54 1.54 0 0 1'
    ' 1.044 1.262c.596 4.477-.787 7.795-2.465 9.99a11.8 11.8 0 0 1-2.517 2.453 7 7 0 0 1-1.048.625'
    'c-.28.132-.581.24-.829.24s-.548-.108-.829-.24a7 7 0 0 1-1.048-.625 11.8 11.8 0 0 1-2.517-2.453'
    'C1.928 10.487.545 7.169 1.141 2.692A1.54 1.54 0 0 1 2.185 1.43 63 63 0 0 1 5.072.56'
  ),
  'orc': _ICON
  % (
    'M9.972 2.508a.5.5 0 0 0-.16-.556l-.178-.129a5 5 0 0 0-2.076-.783C6.215.862 4.504 1.229 2.84'
    ' 3.133H1.786a.5.5 0 0 0-.354.147L.146 4.567a.5.5 0 0 0 0 .706l2.571 2.579a.5.5 0 0 0 .708 0'
    'l1.286-1.29a.5.5 0 0 0 .146-.353V5.57l8.387 8.873A.5.5 0 0 0 14 14.5l1.5-1.5a.5.5 0 0 0'
    ' .017-.689l-9.129-8.63c.747-.456 1.772-.839 3.112-.839a.5.5 0 0 0 .472-.334'
  ),
  'undead': _LINE
  % (
    1.8,
    'M0-11.5V11.5M-10-5.8L10 5.8M-10 5.8L10-5.8M-3.2-10.2L0-7l3.2-3.2M-3.2 10.2L0 7l3.2 3.2'
    'M-10.4-1.9L-6-3.5l-.8-4.6M10.4-1.9L6-3.5l.8-4.6M-10.4 1.9L-6 3.5l-.8 4.6M10.4 1.9L6 3.5l.8 4.6',
  ),
  'nightelf': _ICON
  % (
    'M6 .278a.77.77 0 0 1 .08.858 7.2 7.2 0 0 0-.878 3.46c0 4.021 3.278 7.277 7.318 7.277q.792-.001'
    ' 1.533-.16a.79.79 0 0 1 .81.316.73.73 0 0 1-.031.893A8.35 8.35 0 0 1 8.344 16C3.734 16 0 12.286'
    ' 0 7.71 0 4.266 2.114 1.312 5.124.06A.75.75 0 0 1 6 .278'
  ),
  'random': _LINE
  % (2, 'M-10-5h2.5C-2-5 1 5 6 5h3.5M-10 5h2.5C-2 5 1-5 6-5h3.5M6.5-8L9.5-5l-3 3M6.5 2l3 3-3 3'),
  # The other three suits, for a deck with no club on it yet.
  'heart': _ICON % 'M8 1.314C12.438-3.248 23.534 4.735 8 15-7.534 4.736 3.562-3.248 8 1.314',
  'club': _ICON
  % (
    'M11.5 12.5a3.5 3.5 0 0 1-2.684-1.254 20 20 0 0 0 1.582 2.907c.231.35-.02.847-.438.847H6.04'
    'c-.419 0-.67-.497-.438-.847a20 20 0 0 0 1.582-2.907 3.5 3.5 0 1 1-2.538-5.743 3.5 3.5 0 1 1'
    ' 6.708 0A3.5 3.5 0 1 1 11.5 12.5'
  ),
  'diamond': _ICON
  % (
    'M2.45 7.4 7.2 1.067a1 1 0 0 1 1.6 0L13.55 7.4a1 1 0 0 1 0 1.2L8.8 14.933a1 1 0 0 1-1.6 0'
    'L2.45 8.6a1 1 0 0 1 0-1.2'
  ),
}
SUITS = (clubs.POKER, 'heart', 'club', 'diamond')

STAR = (
  '<path transform="translate(-10.4 -10.4)scale(1.3)" d="M3.612 15.443c-.386.198-.824-.149-.746'
  '-.592l.83-4.73L.173 6.765c-.329-.314-.158-.888.283-.95l4.898-.696L7.538.792c.197-.39.73-.39.927 0'
  'l2.184 4.327 4.898.696c.441.062.612.636.282.95l-3.522 3.356.83 4.73c.078.443-.36.79-.746.592'
  'L8 13.187l-4.389 2.256z"/>'
)
# It stands on 0,0.
CROWN = '<path d="M-10-2L-11.5-14l6.5 5L0-17l5 8 6.5-5L10-2zM-10-.5h20V3h-20z"/>'
POTATO = (
  '<path transform="scale(.56)translate(-32 -31.5)rotate(-12 32 33)" fill-rule="evenodd" d="'
  'M10.5 34c-1.2-9.5 5-18 15-19.5 6-.9 9.5 2.6 14.5 2.3 8.5-.5 14.5 5 14.5 13.2 0 9.5-8 16.5'
  '-18 17.5-6.5.7-10-1.3-15.5-1.5-6.3-.3-9.8-5.5-10.5-12z'
  'M19 26q3.5 3 7 0-.5 4.5-3.5 4.5t-3.5-4.5zM35 23q3.5 3 7 0-.5 4.5-3.5 4.5t-3.5-4.5z'
  'M28 35q3.5 3 7 0-.5 4.5-3.5 4.5t-3.5-4.5zM42 34q3.5 3 7 0-.5 4.5-3.5 4.5t-3.5-4.5z"/>'
)
# For whoever is not a founder.
MIDDLE = (
  '<path stroke="currentColor" stroke-width="1.6" d="M-26 0H-7M7 0H26M0-4.5L4.5 0 0 4.5-4.5 0z"/>'
)

# The letters, on a grid of 4 by 6 and for a thick line, like the numbers on a shirt.
LETTERS = {
  'a': 'M0 6.75V1L1 0H3L4 1V6.75M0 3.6H4',
  'b': 'M0 0H3L4 1V2L3 3H0M3 3L4 4V5L3 6H0V0',
  'c': 'M4 1.7V1L3 0H1L0 1V5L1 6H3L4 5V4.3',
  'd': 'M0 0H3L4 1V5L3 6H0Z',
  'e': 'M4.4 0H0V6H4.4M0 3H3.4',
  'f': 'M4.4 0H0V6.75M0 3H3.4',
  'g': 'M4 1.7V1L3 0H1L0 1V5L1 6H3L4 5V3.2H2',
  'h': 'M0-.75V6.75M4-.75V6.75M0 3H4',
  'i': 'M.4 0H3.6M2 0V6M.4 6H3.6',
  'j': 'M4-.75V5L3 6H1L0 5V4',
  'k': 'M0-.75V6.75M4-.75V.8L1.8 3 4 5.2V6.75M0 3H1.8',
  'l': 'M0-.75V6H4.4',
  'm': 'M0 6.75V0L2 2.6 4 0V6.75',
  'n': 'M0 6.75V0L4 6V-.75',
  'o': 'M1 0H3L4 1V5L3 6H1L0 5V1Z',
  'p': 'M0 6.75V0H3L4 1V2.6L3 3.6H0',
  'q': 'M1 0H3L4 1V5L3 6H1L0 5V1ZM2.2 3.9L4.6 6.6',
  'r': 'M0 6.75V0H3L4 1V2.5L3 3.5H0M1.9 3.5L4 5.7V6.75',
  's': 'M4 1.6V1L3 0H1L0 1V2L1 3H3L4 4V5L3 6H1L0 5V4.4',
  't': 'M-.4 0H4.4M2 0V6.75',
  'u': 'M0-.75V5L1 6H3L4 5V-.75',
  'v': 'M0-.75V3.6L2 6 4 3.6V-.75',
  'w': 'M0-.75V6L2 3.4 4 6V-.75',
  'x': 'M0-.75V1L4 5V6.75M4-.75V1L0 5V6.75',
  'y': 'M0-.75V1.6L2 3.6 4 1.6V-.75M2 3.6V6.75',
  'z': 'M-.4 0H4V1L0 5V6H4.4',
  '0': 'M1 0H3L4 1V5L3 6H1L0 5V1ZM1.6 3.8L2.4 2.2',
  '1': 'M.5 1.4L2 0V6M.4 6H3.6',
  '2': 'M0 1.7V1L1 0H3L4 1V2.2L0 5V6H4.4',
  '3': 'M-.4 0H4V.8L2.2 2.6H3L4 3.6V5L3 6H1L0 5V4.4',
  '4': 'M3 6.75V0L0 3.6V4.4H4.6',
  '5': 'M4.4 0H0V2.6H3L4 3.6V5L3 6H-.4',
  '6': 'M4 1.5V1L3 0H1L0 1V5L1 6H3L4 5V3.6L3 2.6H0',
  '7': 'M-.4 0H4V1L1.6 4V6.75',
  '8': 'M1 0H3L4 1V2L3 3 4 4V5L3 6H1L0 5V4L1 3 0 2V1ZM1 3H3',
  '9': 'M0 4.5V5L1 6H3L4 5V1L3 0H1L0 1V2.4L1 3.4H4',
}

# What a username may have in it.
MORSE = dict(
  zip(
    'abcdefghijklmnopqrstuvwxyz0123456789.',
    '.- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .--'
    ' -..- -.-- --.. ----- .---- ..--- ...-- ....- ..... -.... --... ---.. ----. .-.-.-'.split(),
  )
)

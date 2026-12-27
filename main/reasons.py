"""The crew's own reasons for not playing, one tap each and no free text (Lipis):
whoever drops out of a Slam or gives a match of it away picks one."""

# (key, emoji, Greek text)
REASONS = [
  ('chicken', '🐔', 'Κότα'),
  ('coupons', '🎟️', 'Δεν έχω κουπόνια'),
  ('injured', '🤕', 'Τραυματίας'),
  ('work', '💼', 'Δουλειά'),
  ('away', '✈️', 'Εκτός πόλης'),
]
REASON_KEYS = [r[0] for r in REASONS]


def reason(key):
  """(emoji, Greek text) of a reason."""
  for k, emoji, text in REASONS:
    if k == key:
      return emoji, text
  return '', ''

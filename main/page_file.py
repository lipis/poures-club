"""A file for one of the pages that are made of one, and whose it is: the signature that
bin/page_file.py puts on it and that control/page_files.py asks for.

The site has only the public half of the key. The other half is not in the repository. A
signature is for one file and one page, and good for some minutes."""

import base64
import hashlib
import json
import urllib.parse

PUBLIC_KEY = '4mbfn9IbyUMbrSTs6/9bF1HhtYLYFk/Kk0MIrZALSKQ='  # Ed25519, in base64
GOOD_FOR = 10 * 60  # seconds
LONGEST = 200  # letters of a word about it

KEY_BYTES = 32


def signed_text(page, at, about, digest):
  return json.dumps(['poures.club', page, at, about, digest]).encode()


def headers(private_key, page, raw, about, now):
  """What goes with the file. private_key: in base64. about: what is new in it, in a line.
  now: the time in seconds."""
  from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

  key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(private_key))
  at, about = int(now), ' '.join(about.split())[:LONGEST]
  digest = hashlib.sha256(raw).hexdigest()
  return {
    'X-File-At': str(at),
    'X-File-About': urllib.parse.quote(about),
    'X-File-Digest': digest,
    'X-File-Signature': base64.b64encode(key.sign(signed_text(page, at, about, digest))).decode(),
  }


def read(page, headers, now):
  """(when it was signed, what is new in it, the digest that the file must have), or None when
  they aren't ours or are too old."""
  from cryptography.exceptions import InvalidSignature
  from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

  at, digest = headers.get('X-File-At', ''), headers.get('X-File-Digest', '')
  about = urllib.parse.unquote(headers.get('X-File-About', ''))
  if not (at.isdecimal() and len(at) < 12) or abs(now - int(at)) > GOOD_FOR:
    return None
  key = Ed25519PublicKey.from_public_bytes(base64.b64decode(PUBLIC_KEY))
  try:
    signature = base64.b64decode(headers.get('X-File-Signature', ''), validate=True)
    key.verify(signature, signed_text(page, int(at), about, digest))
  except InvalidSignature, ValueError:
    return None
  return int(at), about, digest

"""The drawing of the data model (docs/data-model.excalidraw): the fields on it are
the ones in main/model/."""

import json
import os
import re
import sys
import unittest

# config reads this once, when it is first imported: see tests/app_test.py.
os.environ['POURES_TESTING'] = '1'
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import model  # noqa: E402


class DataModelTest(unittest.TestCase):
  def test_every_field_on_the_drawing_is_in_the_code(self):
    """Each card has its fields in one text of the file, `Match-names`, a line for each
    (User has a few of them). docs/code.md says how to change the drawing."""
    with open(os.path.join(ROOT, 'docs', 'data-model.excalidraw'), encoding='utf-8') as drawing:
      elements = json.load(drawing)['elements']
    cards = set()
    for element in elements:
      card = re.fullmatch(r'(\w+)-names\d*', element['id'])
      if card:
        cards.add(card[1])
        fields = set(element['text'].split('\n')) - {'id'}
        # Their name in the code, where the datastore still has an older one.
        in_code = {one._code_name for one in getattr(model, card[1])._properties.values()}
        self.assertEqual(fields - in_code, set(), card[1])
    self.assertIn('User', cards)

import os
import sys
import unittest

sys.path.insert(
  0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'main')
)

import letter


class LetterTest(unittest.TestCase):
  def test_the_blocks(self):
    text = '# One\n\nA line\nthat goes on.\n\n## Two\n- a\n  b\n- c\n\nLast'
    self.assertEqual(
      letter.to_html(text),
      '<h2>One</h2><p>A line that goes on.</p><h3>Two</h3><ul><li>a b</li><li>c</li></ul><p>Last</p>',
    )
    self.assertEqual(letter.to_html(''), '')

  def test_the_words(self):
    self.assertEqual(
      letter.to_html('**a** `b` <i> **'),
      '<p><b>a</b> <code>b</code> &lt;i&gt; **</p>',
    )
    self.assertEqual(letter.to_html('**<script>**'), '<p><b>&lt;script&gt;</b></p>')


if __name__ == '__main__':
  unittest.main()

"""One question is enough, while something long is being written.

The programme of Poures TV is made of some sixty shows and ads, and each looks up by itself all
that it needs. So they are easy to write and to take out, but the same bets were fetched ten
times and the same members seventeen, and whoever turned the TV on first waited for all of it.

A function that looks something up says @once, and within asking_once() whoever calls it again
gets the answer that it gave before. Anywhere else it asks every time, as if this wasn't here:
whoever changes something has to see their own change."""

import contextlib
import contextvars
import functools

_answers = contextvars.ContextVar('answers', default=None)


@contextlib.contextmanager
def asking_once():
  """For whatever only reads. One of these inside another goes on with what is known there."""
  if _answers.get() is not None:
    yield
    return
  token = _answers.set({})
  try:
    yield
  finally:
    _answers.reset(token)


def once(ask):
  """Of a list everybody gets one of their own, but what is in it belongs to all of them."""

  @functools.wraps(ask)
  def answer(*args, **kwargs):
    answers = _answers.get()
    if answers is None:
      return ask(*args, **kwargs)
    question = (ask, args, *sorted(kwargs.items()))
    if question not in answers:
      answers[question] = ask(*args, **kwargs)
    found = answers[question]
    return [*found] if isinstance(found, list) else found

  return answer

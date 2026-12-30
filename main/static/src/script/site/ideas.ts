// "Give me an idea" under a blackboard: each tap writes another one on it, and nothing is saved
// until they say so (macro/blackboard.html, backstage.html).
const help = (form: HTMLFormElement): void => {
  const text = form.elements.namedItem('text') as HTMLTextAreaElement;
  const ideas: string[] = JSON.parse(form.dataset.ideas || '[]');
  let at = 0;
  form.querySelector('[data-idea]')?.addEventListener('click', () => {
    // What they had written themselves comes round again.
    const theirs = text.value.trim();
    if (theirs && !ideas.includes(theirs)) ideas.push(theirs);
    text.value = ideas[at++ % ideas.length];
    text.focus();
  });
};

export const initIdeas = (): void => {
  for (const form of document.querySelectorAll<HTMLFormElement>(
    'form[data-ideas]',
  ))
    help(form);
};

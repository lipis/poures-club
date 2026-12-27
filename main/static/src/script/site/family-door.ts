// The door of the family (family_door.html): what each of those who wait is to its
// keeper. Whose child or whose husband somebody is comes up as soon as it matters. The
// answers are those in the house, and of those at the door whoever can be one by now.
import {all} from '../common/dom';

// A couple is there once, as the one who was in the family first.
const AFTER: Record<string, string> = {
  'sister-husband': 'sister',
  'brother-wife': 'brother',
};

export const initFamilyDoor = (): void => {
  const door = document.querySelector<HTMLFormElement>('[data-door]');
  if (!door) return;
  const ones = all('.door-one', door).map((card) => ({
    card,
    name: card.querySelector<HTMLInputElement>('input.door-name'),
    relation: card.querySelector('.door-relation') as HTMLSelectElement,
  }));
  const waits = new Map(ones.map((one) => [one.card.dataset.person, one]));
  /** What one of the answers is to the keeper. */
  const is = (option: HTMLOptionElement): string =>
    waits.get(option.value)?.relation.value ?? option.dataset.is ?? '';

  const questions = ones.flatMap(({card, relation}) =>
    all('.door-whose', card).map((label) => {
      const select = label.querySelector('select') as HTMLSelectElement;
      const [nobody, ...options] = Array.from(select.options);
      // Whether the keeper has said so. Until then it is only the one it can be.
      return {label, relation, select, nobody, options, said: !!select.value};
    }),
  );

  const update = (): void => {
    for (const {card, relation} of ones) card.dataset.is = relation.value;
    for (const question of questions) {
      const {label, relation, select, nobody, options} = question;
      const {of = '', through = '', from = ''} = label.dataset;
      const asked = of.split(' ').includes(relation.value);
      const can = options.filter(
        (option) => asked && through.split(' ').includes(is(option)),
      );
      const answers = can.filter(
        (option) => !can.some((other) => is(other) === AFTER[is(option)]),
      );
      for (const option of answers) {
        const name = waits.get(option.value)?.name?.value.trim();
        if (name) option.textContent = name;
      }
      const {value} = select;
      question.said &&= !value || answers.some((one) => one.value === value);
      // Taken out and not hidden: a phone lists the hidden ones too.
      select.replaceChildren(nobody, ...answers);
      select.value = question.said
        ? value
        : answers.length === 1
          ? answers[0].value
          : '';
      label.hidden = answers.length < Number(from);
    }
  };
  // Also of the lists, before they change.
  door.addEventListener('input', (event) => {
    const mine = questions.find(({select}) => select === event.target);
    if (mine) mine.said = true;
    update();
  });
  update();

  // Something is wrong: there first, once the page has gone to its top.
  const wrong = door.querySelector<HTMLInputElement>('.has-error input');
  if (!wrong) return;
  requestAnimationFrame(() => {
    wrong.focus({preventScroll: true});
    wrong.scrollIntoView({block: 'center'});
  });
};

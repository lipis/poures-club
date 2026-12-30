// The good word for a new record, on the bench of the Academy (macro/academy_now.html). It leaves
// on WhatsApp, and the tap that opens it also tells the site that it was said.
import {all} from '../common/dom';
import {refresh} from '../common/nav';
import {later} from '../common/page';

const TAKES = 600; // ms for the chat to open before the card changes under it

export const initAcademyNow = (): void => {
  for (const form of all<HTMLFormElement>('form[data-bravo]')) {
    form.querySelector('.academy-send')?.addEventListener('click', async () => {
      const answer = await fetch(form.action, {
        method: 'POST',
        body: new FormData(form),
        credentials: 'same-origin',
        keepalive: true, // the chat takes the screen
        redirect: 'manual', // to this page, which comes back below
      }).catch(() => null);
      if (answer?.type === 'opaqueredirect') {
        later(() => void refresh(), TAKES);
      }
    });
  }
};

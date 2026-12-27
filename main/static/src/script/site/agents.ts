// The invitation to the Agents (agents/invitation.html): whoever took the red
// pill waits there at a shut door. Once the captain has answered, the page shows
// it by itself.
import {visit} from '../common/nav';
import {every} from '../common/page';

// Longer than a page is kept for a link (nav.ts), so that a new one is fetched.
const LOOK_MS = 12 * 1000;

export const initAgents = (): void => {
  const door = document.querySelector<HTMLElement>(
    '.agents-invite[data-waits]',
  );
  if (!door) return;
  every(async () => {
    if (document.hidden) return;
    try {
      const response = await fetch(door.dataset.waits || '');
      const {state} = (await response.json()) as {state: string};
      if (state !== 'yes' && door.isConnected) visit(location.pathname);
    } catch {
      // No signal: it asks again in a while.
    }
  }, LOOK_MS);
};

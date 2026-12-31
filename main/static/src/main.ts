// The one entry Vite builds: the styles, then the scripts. It loads once, in
// <head>; htmx swaps the pages in (script/common/nav.ts).
import './style/style.css';

import {ready} from './script/common/dom';
import {every, pageSignal} from './script/common/page';
import {initApp} from './script/site/app';
import {EloChart, initSeg} from './script/site/elo-chart';
import {keepUncounted} from './script/site/place-letter';

// The inline <script>s in the pages use these. window.page stops their
// timers and listeners when htmx swaps in the next page.
window.EloChart = EloChart;
window.initSeg = initSeg;
window.page = {every, signal: pageSignal};

keepUncounted();
ready(initApp);

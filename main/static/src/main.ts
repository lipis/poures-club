// The one entry Vite builds: the styles, then the scripts.
import './style/style.css';

import {ready} from './script/common/dom';
import {initApp} from './script/site/app';
import {EloChart, initSeg} from './script/site/elo-chart';

// The inline <script>s in the pages use these two.
window.EloChart = EloChart;
window.initSeg = initSeg;

ready(initApp);

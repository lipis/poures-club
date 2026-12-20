// The one entry Vite builds: styles first, then scripts in the order the old
// gulp build concatenated them.
import './style/style.less';

import './vendor.js';
import 'bootstrap/js/alert.js';
import 'bootstrap/js/button.js';
import 'bootstrap/js/transition.js';
import 'bootstrap/js/collapse.js';
import 'bootstrap/js/dropdown.js';
import 'bootstrap/js/tooltip.js';

import './script/common/api.js';
import './script/common/util.js';
import './script/site/app.js';
import './script/site/auth.js';
import './script/site/elo-chart.js';
import './script/site/install.js';
import './script/site/photo.js';
import './script/site/poker.js';
import './script/site/push.js';
import './script/site/slam.js';
import './script/site/user.js';

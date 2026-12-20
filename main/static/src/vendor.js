// jQuery, moment and Bootstrap's plugins as page globals, like the old ext.js.
// Bootstrap's plugins read the global jQuery, so it is set before they load.
import $ from 'jquery';
import moment from 'moment';

window.$ = window.jQuery = $;
window.moment = moment;

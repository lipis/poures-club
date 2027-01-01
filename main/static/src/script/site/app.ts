// Start-up. initApp() runs once per visit; initPage() runs for the first
// page and again for every page htmx swaps in.
import {initBootstrap} from '../common/bootstrap';
import {initLeds} from '../common/led';
import {initNav} from '../common/nav';
import {pageSignal} from '../common/page';
import {initCommon, initCommonPage} from '../common/util';
import {initAcademyNow} from './academy-now';
import {initAcademyWelcome} from './academy-welcome';
import {initAgents} from './agents';
import {initAnnex} from './annex';
import {initClear} from './annex-clear';
import {initMarks} from './annex-mark';
import {initAuth, initAuthOnce} from './auth';
import {initBackstage} from './backstage';
import {initBand} from './band';
import {initBets, initPolaroid} from './bets';
import {initBig3} from './big3';
import {initBoxPass} from './box-pass';
import {initBulldogs} from './bulldogs';
import {initChamp} from './champ';
import {initCinema} from './cinema';
import {initChessClocks} from './chess-clock';
import {initChessNow} from './chess-now';
import {initChessTitle} from './chess-title';
import {initClock24} from './clock24';
import {initContactPick} from './contact-pick';
import {initContacts} from './contacts';
import {initCtu} from './ctu';
import {initDayLewis} from './day-lewis';
import {initDeed} from './deed';
import {initDinner} from './dinner';
import {initDj} from './dj';
import {initDuo} from './duo';
import {initFar} from './far';
import {initFlight} from './flight';
import {initFlow} from './flow';
import {initFoodie} from './foodie';
import {initGooglePhotos} from './google-photos';
import {initGuide} from './guide';
import {initGusStory} from './gus';
import {initHand} from './hand';
import {initHouse} from './house';
import {initIdeas} from './ideas';
import {initHundred} from './hundred';
import {initReplay} from './replay';
import {initRafters} from './rafters';
import {initRally} from './rally';
import {initRadio} from './radio';
import {initRain} from './rain';
import {initRoad} from './road';
import {initRockets} from './rockets';
import {initScoreReplay} from './score-replay';
import {initDinosaurs} from './dinosaurs';
import {initSanta} from './santa';
import {initEggs, initEggsPage} from './eggs';
import {
  initFamilyCalls,
  initFamilyClocks,
  initFamilyLift,
  initFamilyRelations,
} from './family';
import {initFamilyBell} from './family-bell';
import {initFamilyBox} from './family-box';
import {initFamilyCohorts} from './family-cohorts';
import {initFamilyCrooked} from './family-crooked';
import {initFamilyDoor} from './family-door';
import {initFamilyEasel} from './family-easel';
import {initFamilyLetter} from './family-letter';
import {initFamilyMidnight} from './family-midnight';
import {initFamilyMission} from './family-mission';
import {initFamilyMorning} from './family-morning';
import {initFamilyRoom} from './family-room';
import {initFamilyShow} from './family-show';
import {initFamilyStage} from './family-stage';
import {initFamilyToys} from './family-toys';
import {initInstagram} from './instagram';
import {initInstall, installPage} from './install';
import {initAppGuide, initAppGuideOnce} from './app-guide';
import {initKidsCountdown} from './kids-countdown';
import {initImageUpload, initPhotoNudge} from './photo';
import {initListSearch} from './list-search';
import {initLive} from './live';
import {initLounge} from './lounge';
import {initMatches} from './matches';
import {initMetrisis} from './metrisis';
import {initMountain} from './mountain';
import {initMtvStudio} from './mtv-studio';
import {initMyRuns} from './my-runs';
import {initNandi} from './nandi';
import {initNightLeft} from './night-left';
import {initOpened} from './opened';
import {initOneOf} from './one-of';
import {initPact, initPactOnce} from './pact';
import {initPantaRhei} from './panta-rhei';
import {initPicasso} from './picasso';
import {initPicks} from './picks';
import {initPlaceLetter} from './place-letter';
import {initPoker, initPokerForm, initPokerNames} from './poker';
import {initPokerDoor} from './poker-door';
import {initPokerFull} from './poker-full';
import {initPokerTv} from './poker-tv';
import {initPouresChips} from './poures-chips';
import {initProfile} from './profile';
import {initPush, initPushOnce} from './push';
import {initSecretPages} from './secret';
import {initSharePage} from './share-page';
import {initSlam, initSlamForm} from './slam';
import {initSmash} from './smash';
import {initStation} from './station';
import {initStudio} from './studio';
import {initStills} from './stills';
import {initStreams} from './streams';
import {initSummits} from './summits';
import {initSupport} from './support';
import {initTeams} from './teams';
import {initThoughts} from './thoughts';
import {initTour} from './tour';
import {initTrace} from './trace';
import {initTraining} from './training';
import {initTuneIn} from './tune-in';
import {initTvBells, initTvBellsOnce} from './tv-bells';
import {initTvControl} from './tv-control';
import {initTv} from './tv-programme';
import {initWatching} from './tv-watching';
import {initTvWindow, initTvWindowOnce} from './tv-window';
import {initUserList, initUserMerge} from './user';
import {initUsername} from './username';
import {initWatch} from './watch';

// Homepage "+" button on phones: it steps aside while the big "Log a match"
// button is on screen and while scrolling down, so it doesn't sit on top of
// the ranking and the match cards. It comes back on the way up.
const initHomeFab = (): void => {
  const fab = document.querySelector('.home-fab');
  if (!fab) return;
  const main = document.querySelector('.home-log');
  let mainVisible = false;
  let scrollingDown = false;
  let lastY = window.scrollY;
  const update = () =>
    fab.classList.toggle('home-fab-away', mainVisible || scrollingDown);
  if (main && 'IntersectionObserver' in window) {
    const observer = new IntersectionObserver((entries) => {
      mainVisible = entries[0].isIntersecting;
      update();
    });
    observer.observe(main);
    pageSignal().addEventListener('abort', () => observer.disconnect());
  }
  window.addEventListener(
    'scroll',
    () => {
      const y = window.scrollY;
      if (Math.abs(y - lastY) < 8) return;
      scrollingDown = y > lastY;
      lastY = y;
      update();
    },
    {passive: true, signal: pageSignal()},
  );
};

// Head-to-head picker: changing either player opens that matchup.
const initH2hPick = (): void => {
  for (const form of document.querySelectorAll<HTMLFormElement>(
    'form[data-h2h-pick]',
  )) {
    form.addEventListener('change', (event) => {
      if (!(event.target instanceof HTMLSelectElement)) return;
      const value = (name: string): string =>
        form.querySelector<HTMLSelectElement>(`[name=${name}]`)?.value || '';
      const p1 = value('p1');
      const p2 = value('p2');
      // The form goes to /h2h/, which redirects to the matchup.
      if (p1 && p2 && p1 !== p2) form.requestSubmit();
    });
  }
};

export const initPage = (): void => {
  const html = document.documentElement.classList;
  initCommonPage();
  installPage();
  initAuth();
  if (html.contains('user-list')) initUserList();
  if (html.contains('user-merge')) initUserMerge();
  initAcademyWelcome();
  initAcademyNow();
  initMetrisis();
  initAgents();
  initAnnex();
  initClear();
  initMarks();
  initAppGuide();
  initBig3();
  initBulldogs();
  initPokerDoor();
  initLounge();
  initChessClocks();
  void initChessNow();
  initChessTitle();
  initClock24();
  initCtu();
  initTeams();
  initBoxPass();
  initUsername(); // before what the contacts write in the same form
  initContactPick();
  initContacts();
  initReplay();
  initHand();
  initEggsPage();
  initFamilyBell();
  initFamilyBox();
  initFamilyCohorts();
  initFamilyCalls();
  initFamilyClocks();
  initFamilyCrooked();
  initFamilyDoor();
  initFamilyEasel();
  initFamilyMidnight();
  initFamilyMission();
  initFamilyMorning();
  initFamilyLetter();
  initFamilyLift();
  initFamilyRelations();
  initFamilyRoom();
  initFamilyShow();
  initFamilyStage();
  initFamilyToys();
  initFar();
  initFlight();
  initFlow();
  initRockets();
  initDinosaurs();
  initSanta();
  initGooglePhotos();
  initGuide();
  initGusStory();
  initH2hPick();
  initHomeFab();
  initHouse();
  initIdeas();
  initKidsCountdown();
  initListSearch();
  initTvWindow();
  initCinema();
  initLive();
  initMatches();
  initMountain();
  initMyRuns();
  initNandi();
  initHundred();
  initNightLeft();
  initOneOf();
  initImageUpload();
  initInstagram();
  initLeds();
  initPantaRhei();
  initOpened();
  initPhotoNudge();
  initPicasso();
  initDayLewis();
  initPicks();
  initPlaceLetter();
  initProfile();
  initPush();
  initPoker();
  initPokerForm();
  initPokerFull();
  initPokerNames();
  initPolaroid();
  initPouresChips();
  initDeed();
  initDinner();
  initDuo();
  initRafters();
  initRally();
  initRain();
  initBand();
  initChamp();
  initFoodie();
  // Before the next one, which puts what plays in its place on the page.
  initRadio();
  initDj();
  initRoad();
  initSlam();
  initSlamForm();
  initSmash();
  initStreams();
  initSummits();
  initSupport();
  initThoughts();
  initPact();
  initTour();
  initTrace();
  initTraining();
  initTuneIn();
  initTvBells();
  initTv();
  initTvControl();
  initMtvStudio();
  initWatching();
  initBackstage();
  initStation();
  initStudio();
  initStills();
  initPokerTv();
  initWatch();
};

export const initApp = (): void => {
  // First: it notes the page's own <html> classes before scripts add theirs.
  initNav(initPage);
  initBootstrap();
  initCommon();
  initInstall();
  initAppGuideOnce();
  initEggs();
  initPactOnce();
  initSecretPages();
  initSharePage();
  initScoreReplay();
  initBets();
  initPushOnce();
  initTvWindowOnce();
  initTvBellsOnce();
  initAuthOnce();
  initPage();
};

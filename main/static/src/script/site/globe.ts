// The Earth from far away (far.ts, flight.ts): a ball with its land and its clouds, the way
// it looks to somebody over that place on it. And the land around Greece from closer.
//
// The outlines are those of Natural Earth, which belong to everybody, with as few points as
// still look like it. Written as the routes of the runs are (my-runs.ts).
import {decode} from './my-runs';
import {type Colors, clamp, css, mixed, seeded} from './paint';
import {puffOf} from './space-art';

// In thirds of a degree.
const LAND =
  'rMlGJIDh@ATO_@ hLxKF@@LCVCE?KMI zNv`@C{@FgAAyAG~@OR@e@EYGt@KP@i@E_@EEEy@?}ACa@DIBeAOPDk@Ae@CCBWBWEEDWEk@EKMHOGMYG_@B?BXH?HTNWPEPz@?f@FU@XHGRmBIs@@i@IsAED?b@E?O}AYy@@QCABg@Io@DQEO@qAC]EKD[W_BLg@COB]VD@KMWCUK]AWCGBI@c@?WIQFUEk@Fc@EU?cAEAHM?o@FU@_@Jk@Dy@Zl@LS@^JJNy@Bu@ bItKBOBBAFBDGXGLDUGI rFgZ@QJBBHOF tFm_@@GNF@HHBBLAHGAKUOK vEw_@JKAKTN?DG?AFMEOJBI bBv`@?kbA@BCCAhbA pAkHJA?Bv@NBHCFUBGEU?ISOI pA}YFIVEFOJC?ETMJCTBb@TFPEFBFCPKDAHGADHMEJHMHGPD^HL?TDJ?FCHKCUDOFBAE@BEKDOCDAKMEYSKBEA@MKCGFOMECKCDACFQAE@CNHN]GEa@G f@kSAKJ]A\\E^EC ^o[DHCJCI@CGG DcXHABEEECKLe@FGBIF@RSCNKJAFHJGT@FEEKBIX@BGDAI?FGHCI GoVDH?RHCCMFHRG?BEA@FK@@BN?ADK?CBSGCE@K b@yR?DIJy@j@?KRS?EJMBBLO IcUBE@FZH?DEH?PSFIC@CGOWUHOJJ q@uVDAD@EBB@D?ADKBBD?BGG@CCGC? e@gN@DC@Q?@EHC oBwU@EFADDH?BMD?ABENCAADG?@AOA wBrL@ODI@NB@CPAKED gC|ML_@@RACGLELBRGO }EmYJB@PFHGBBVDEJFMFKSAQIEBCIKMCCGJC iG_Z?GDAFLCHDB?DWK oHnIDB@SNA?FE?BDCD?PQKEK oH}YHEAFFBJECDBBU?U@EE yHf@BRMAEK@K _JPDD?KHDR[F@Fh@GMCJAEE@?IC?CJE?@BG@KE iK|NJ]?NA@DNCH mKvAFEH\\CVAECL?ICJCCBQ }Kv`@Na@C@?ODKBND@E^C@?FD??obA@NLKB`@HRCFB^HHBGNFBHRTa@BYm@ICJXEB@NHLBC@TE??HBj@Xj@DQCKJGb@PPRBFCFTZPIH@BNM@AEELICADDRGGCBHTB@FG?S@A@HHJRQDBDCF@TPJNF^D@?@E?AFJNB@TSJAH?PXG?CHIBAJCA?DVBTUXGGPUFKFB@UAa@HFHADM?YP?DB?BRFBRVBJ`@@LLo@V_@D@LEFEAMP@\\CVGDBHIPKH?J^OGA@CH??MMMJCBIFEJJF?HLDPB?HTF^WB[TMBYTIAJDMHb@SD?DGRANKTWBBFKIe@F?d@Rh@j@JDFBDCF?LEVAFBT^XCHNN@NLPX?PBPCFM?[P]DWNUCMGS@UFWRWEID@H?DKH?HHZCNDRQXUNGHMDGGKAWDYOU[OAGMIE@UGUCq@@GRBRs@CEG?CIJk@CKBOUMK?BRC\\OFKQ@IEOD[?KEGS\\KMDVFGBLEHCECNVPHEDLEF@FBAAFNGADH??BWPGAWf@@BFATa@?FF?DDKBYd@FL?TD?DLLBJJ?LBDEF?Lc@@CG@c@CCK?OR?QE@@ECMQSCSSCCKFADFFGAIBGGUBKEIKAAEBGMBCa@CDB\\CHOAIUEFRb@FDFIFJNBBPWNDJANSBm@uAIs@DSB@AEJq@H@Af@LI@KEA@MIM@KOB@QH?Mk@B@C_@BGICJo@QJKSBOb@@GOUJGIHIGGBUKBAc@EAGqAGUFQAUBQHZDYAKBm@C??UPYGEBm@IABw@FS?c@HKAi@DIGCBq@ _L~OD?EGJKOI@QJGFJALJHN`@PH@GHEJ{@HAJKGGKDKQKJGGMB?WFYJABIKQVQHYNIHX?d@TZOc@BCBBHC@OEEDEL`@CBEI@NFPFBBCBT?I@JHDABDCDDI@D?ABNGX`@XGH@CFQFED@DCF?PD?@BCVFNDB\\BPIFKCMCGIACS`@J?WBIX@LMEIDOMKAIEI@CBDLAECE@AGC?FIBSCQ@B@ABIB?BIJK@QFONGH@@ID?CEDODA@[HO@ILEH@VT\\BVHDD@NHPTF`@ZBNEJPIHN?PL@?LD?BIBJH@BHB@DKRRHEBPD@ITUBIIAHOG@EKCABF@?BWEM@[MkAGG@EDOZk@TGHG?KIAFG?IECEOKYFCFDB@A@DA?CNIF@?ABE?MHCVMRBJOf@IJG?GBe@d@MBAHH?f@_@BBKLG?INEEEHSHIRa@T_@AOB@IDAK@IXIBa@b@QlADDDTME^l@Hd@Si@GC@\\E??HILIGCWE?@XGPEUBOM\\Q{@LwBGi@BCCEDMCGB?AQBc@BG@F?_@BEGC?MD[?QECFIIIEJKE uLjT@B@UCEFIG?@QPY?HDAAZ@d@CNCFA]A`@CKAREG uLfO@EESHICQFUAIHYBEBHHg@JJGVPSB@ETHMEZIV?TCC?WMEOb@BLCj@KHG[ kLpU@NEPME?SDc@ iMhS@MD@Bj@CK?ZGEDe@GB gLyI?VGLQYGa@Am@L~@JP mMvPF_@?q@DCAfAGHAP }MmBBSLZGTIP }MhOFTG^IU qNxKBe@PxABIL^?r@IE@SCPKE?]A`@GVEiA uN`DDc@B|@?q@D@Em@BSDl@@MPB@RLMDXDG?LHQ@JEJDB@WZfBNPNBEPAP[XWO@TEA?QEZQFGV?j@ENA[Ed@Ek@CLKm@A{@Ba@IG';
// In fiftieths of a degree, with fewer points the further away it is.
const GREECE =
  'cxC{xBr`A?CtLwCa@zCr@?~@iExBh@V~CoB?lkAo[?BkEpIdAbCeNlBsAReCnA}CM_A}@u@{ARk@e@u@kC\\iCn@UReDl@_@BeD~@mEcAeCAeB?w@l@OYsEaIoDmFCxAdIwAnEdAZChBOV]DEHNJ[d@HBELJCNXCFCKCJCOG?Bf@HB?ZEBG[@e@M??MKQDlACPDJO??]GB@GIA@NODDTWAEPGWW@Eb@QJ@JHBORANIEDGKMALUANWHDJIMAFIIc@@TOHEJE?AQG?EOE@AVMGONAJSa@I?HtAq@GGSMCSa@@YG[LQ?]EKKRCGD[JHCm@B_AIGI^OoBCv@U`@YMNaE}A}EGiDtB_J_Im@kBpFIsBmAsAy@rA{@}BtBnKk@QtALz@kCbAxFm@d@w@jBiAqBMtD]\\EqB@|@_AZ|@OpA`F~A@P|@YJrC^X`Ap@?Vj@BYd@[T@XS^{AZZATIFHAELCVHT?j@ZTVz@f@j@?FQKGDWw@I?DbAWBCr@Eb@EBL`@?PIJVd@EZBJD@LUBHFCBMEAXc@DFOLGV?RH?L[N?CPULEVDHFARe@Ad@[DMh@KDEOGFP^HG\\FvAkAFZGOKFERLJNQDBCKNZCPDHJs@HEASNC?ULKNe@HFh@I?LYVCLEANx@FQP@FQG@AGJ?FKBXHHEFGEKh@lAg@LFROGT[R?H@HPHRAKLQAUVIA@TRAFFIPa@LWKOJGVMBGPGCGQSEDWMMCSf@{ACIEJC_@GCEh@QNHFONJ@@RITJj@SRL@DJCHSA@F[L?LEEI@Fg@K@EFD@GNBDG@HFDI@Ha@XANIFIACJGCERQCCJMBQd@SPFQSHAGINWGAMIFYGMJEKIFAQS@Mh@a@\\K\\GIFPg@z@SvANgAw@tAIzAuDlCt@~@cBZn@rCzGoEr@yA@eBl@PhBiFXU^JI^a@NYvAhAv@d@cAd@CV|@tAx@]b@cAy@iBp@sCrHeHjJmM? gvBykAP@?PIP_@N?d@QD[l@ANDLUm@X]Ju@j@KDG _yBerA@FIFLG@JEXEFIUADHNGVGAKo@ a~BmuABG@RE? _nBatAJFQFKEKIPD mpB}fADGHBCJS? yqBokAAEF?@TICDEE? irBgtABGHb@FBGB mrBgpABGL^CA wrB_nA@PIGCK gsBwnADGPBBHEFIB mtBmmAIJ@MFMBB wtBekANFMA wtBkqAHJBXII {tBosAFPCZGAEQB[ cuBi`AHICHFFGJGFIE _uBcmAFBYXEGHQ uwBi_ADB[MNADA gxBclABJGDCDIE gzBy}@F?IT]VC]LHBGLA c|BqnAXJMHJ@CPO?BW o|BipABb@KY k}BioABLGHCK i~BmlAJ?@PEFICCG wqB_nACEHC mrBcsAO@FIFC {pBgwAd@N?FPTCDOCGFQU }uBy_AETOFH@?FQI@GMEPAPS mwBwpA^BDLGJEEGGSL kmBgqATBHLDjCO@I^CpAED[EFKIAGCLC@SGOFA@H@QLGG_AFIBe@C]NBDGKYBI onB}jBnB~Cu@`A uvBoo@bDf@aBzFw@M';

type Ring = {spots: [lat: number, lon: number][]; ice: boolean};

const ringsOf = (path: string, times: number): Ring[] =>
  path.split(' ').map((piece) => {
    const spots = decode(piece).map(([lat, lon]): [number, number] => [
      Math.round(lat * 1e5) / times,
      Math.round(lon * 1e5) / times,
    ]);
    const lats = spots.map(([lat]) => lat);
    // Greenland and the South Pole.
    const ice =
      Math.max(...lats) < -60 ||
      (Math.min(...lats) > 58 && Math.max(...lats) > 82);
    const turns = spots.reduce((sum, [lat, lon], i) => {
      const [lat2, lon2] = spots[(i + 1) % spots.length];
      return sum + (lon * lat2 - lon2 * lat);
    }, 0);
    return {spots: turns < 0 ? spots.reverse() : spots, ice};
  });

let land: Ring[] | null = null;
let clouds: [lat: number, lon: number, wide: number, high: number][] = [];

const RAD = Math.PI / 180;

/** As it looks from over that place: how far to the right and up from the middle, in radii,
 * and whether it is on this side. */
const seenFrom =
  (lat0: number, lon0: number) =>
  (lat: number, lon: number): [x: number, y: number, near: number] => {
    const [sin0, cos0] = [Math.sin(lat0 * RAD), Math.cos(lat0 * RAD)];
    const [sin, cos] = [Math.sin(lat * RAD), Math.cos(lat * RAD)];
    const turn = (lon - lon0) * RAD;
    return [
      cos * Math.sin(turn),
      cos0 * sin - sin0 * cos * Math.cos(turn),
      sin0 * sin + cos0 * cos * Math.cos(turn),
    ];
  };

/** The part of a shore that is on this side, closed along the edge of the ball. The shores
 * go round their land with it on their left, so from where one goes out of sight the edge
 * is of that land as far as the next one that comes in. */
const outline = (
  paint: CanvasRenderingContext2D,
  x: number,
  y: number,
  radius: number,
  spots: [x: number, y: number, near: number][],
): boolean => {
  type Shore = {line: [number, number][]; comes: number; goes: number};
  const edge = (
    [x1, y1, z1]: [number, number, number],
    [x2, y2, z2]: [number, number, number],
  ): number => {
    const part = z1 / (z1 - z2);
    return Math.atan2(y1 + (y2 - y1) * part, x1 + (x2 - x1) * part);
  };
  const first = spots.findIndex(
    ([, , near], i) =>
      near > 0 &&
      spots.at(i - 1)?.[2] !== undefined &&
      (spots.at(i - 1) as [number, number, number])[2] <= 0,
  );
  const draw = (line: [number, number][], starts: boolean): void => {
    line.forEach(([across, up], i) => {
      paint[starts && !i ? 'moveTo' : 'lineTo'](
        x + across * radius,
        y - up * radius,
      );
    });
  };
  if (first < 0) {
    // All of it on one side.
    if (spots[0][2] <= 0) return false;
    draw(
      spots.map(([across, up]) => [across, up]),
      true,
    );
    paint.closePath();
    return true;
  }
  const shores: Shore[] = [];
  spots.forEach((_, i) => {
    const before = spots[(first + i - 1 + spots.length) % spots.length];
    const spot = spots[(first + i) % spots.length];
    if (spot[2] > 0) {
      if (before[2] <= 0)
        shores.push({line: [], comes: edge(before, spot), goes: 0});
      shores[shores.length - 1].line.push([spot[0], spot[1]]);
    } else if (before[2] > 0) {
      shores[shores.length - 1].goes = edge(before, spot);
    }
  });
  const last = shores[shores.length - 1];
  const end = spots[(first + spots.length - 1) % spots.length];
  if (end[2] > 0) last.goes = edge(end, spots[first]);
  const left = new Set(shores);
  while (left.size) {
    const [start] = left;
    let shore = start;
    let starts = true;
    do {
      left.delete(shore);
      const from = [Math.cos(shore.comes), Math.sin(shore.comes)] as [
        number,
        number,
      ];
      draw([from, ...shore.line], starts);
      starts = false;
      const {goes} = shore;
      const on = (one: Shore): number =>
        (((one.comes - goes) % 6.283185) + 6.283185) % 6.283185;
      const next = [...shores].sort((one, other) => on(one) - on(other))[0];
      paint.arc(x, y, radius, -goes, -goes - on(next), true);
      shore = next;
    } while (shore !== start && left.has(shore));
    paint.closePath();
  }
  return true;
};

export interface Globe {
  lat: number;
  lon: number;
  air?: number; // how high its air is, in radii: less of it when it is close
  alpha?: number;
  sky?: number; // how far the clouds have gone by, in degrees
  sun?: [x: number, y: number]; // where it is, from the middle of the Earth
}

/** The Earth with its middle at (x, y). */
export const drawGlobe = (
  paint: CanvasRenderingContext2D,
  colors: Colors,
  x: number,
  y: number,
  radius: number,
  {lat, lon, air = 0.12, alpha = 1, sky = 0, sun = [-0.7, -0.6]}: Globe,
): void => {
  if (radius < 0.4 || alpha < 0.01) return;
  const to = seenFrom(lat, lon);
  paint.save();
  paint.globalAlpha = alpha;
  // The air around it.
  const top = radius * (1 + air);
  const glow = paint.createRadialGradient(x, y, radius * 0.99, x, y, top);
  glow.addColorStop(0, css(colors('cyan-3'), 0.85));
  glow.addColorStop(0.35, css(colors('blue-4'), 0.35));
  glow.addColorStop(1, css(colors('blue-5'), 0));
  paint.fillStyle = glow;
  paint.beginPath();
  paint.arc(x, y, top, 0, 7);
  paint.fill();

  paint.save();
  paint.beginPath();
  paint.arc(x, y, radius, 0, 7);
  paint.clip();
  const [lightX, lightY] = [
    x + sun[0] * radius * 0.6,
    y + sun[1] * radius * 0.6,
  ];
  const sea = paint.createRadialGradient(
    lightX,
    lightY,
    0,
    lightX,
    lightY,
    radius * 1.7,
  );
  sea.addColorStop(0, css(colors('blue-5')));
  sea.addColorStop(0.55, css(colors('blue-7')));
  sea.addColorStop(1, css(colors('blue-9')));
  paint.fillStyle = sea;
  paint.fillRect(x - radius, y - radius, radius * 2, radius * 2);

  // Too small for more than its colour.
  if (radius > 5) {
    land ??= ringsOf(LAND, 3);
    const green = css(mixed(colors('green-7'), colors('lime-7'), 0.45));
    for (const {spots, ice} of land) {
      paint.beginPath();
      if (
        !outline(
          paint,
          x,
          y,
          radius,
          spots.map(([one, other]) => to(one, other)),
        )
      )
        continue;
      paint.fillStyle = ice ? css(colors('gray-1')) : green;
      paint.fill();
    }
    if (!clouds.length) {
      const random = seeded(11);
      // In streaks, as the winds leave them.
      clouds = Array.from({length: 34}, () => [
        (random() - 0.5) * 136,
        random() * 360,
      ]).flatMap(([one, other]) =>
        Array.from({length: 4}, (_, i): (typeof clouds)[number] => [
          one + (random() - 0.5) * 4 + i * 1.3 * Math.sign(one),
          other + i * 5.5 + random() * 3,
          4 + random() * 6,
          1.6 + random() * 2.2,
        ]),
      );
    }
    const puff = puffOf(colors, 'white');
    for (const [one, other, wide, high] of clouds) {
      const [across, up, side] = to(one, other + sky);
      if (side < 0.05) continue;
      // Near the edge they are seen from their side.
      const w = wide * RAD * radius * (0.3 + 0.7 * side);
      const h = high * RAD * radius * (0.35 + 0.65 * side);
      paint.save();
      paint.globalAlpha = 0.8 * alpha * clamp(side * 3);
      paint.translate(x + across * radius, y - up * radius);
      paint.rotate(across * up * -0.9);
      paint.drawImage(puff, -w, -h, w * 2, h * 2);
      paint.restore();
    }
  }

  // The side without the sun.
  const away = 1.5 / Math.hypot(...sun);
  const [darkX, darkY] = [
    x - sun[0] * away * radius,
    y - sun[1] * away * radius,
  ];
  const night = paint.createRadialGradient(
    darkX,
    darkY,
    0,
    darkX,
    darkY,
    radius * 1.75,
  );
  const dark = mixed(colors('gray-9'), colors('indigo-9'), 0.3);
  night.addColorStop(0, css(dark, 0.88));
  night.addColorStop(0.5, css(dark, 0.6));
  night.addColorStop(1, css(dark, 0));
  paint.fillStyle = night;
  paint.fillRect(x - radius, y - radius, radius * 2, radius * 2);
  paint.restore();
  paint.restore();
};

let greece: Ring[] | null = null;
export const GREECE_MIDDLE: [lat: number, lon: number] = [38.4, 24];

/** The land around Greece, seen from straight over it. metre: a metre there in pixels. */
export const drawGreece = (
  paint: CanvasRenderingContext2D,
  x: number,
  y: number,
  metre: number,
  fill: string,
  edge: string,
): void => {
  greece ??= ringsOf(GREECE, 50);
  const degree = 111_320 * metre;
  const squeeze = Math.cos(GREECE_MIDDLE[0] * RAD);
  paint.beginPath();
  for (const {spots} of greece) {
    spots.forEach(([lat, lon], i) => {
      paint[i ? 'lineTo' : 'moveTo'](
        x + (lon - GREECE_MIDDLE[1]) * squeeze * degree,
        y - (lat - GREECE_MIDDLE[0]) * degree,
      );
    });
    paint.closePath();
  }
  paint.fillStyle = fill;
  paint.fill();
  paint.strokeStyle = edge;
  paint.lineWidth = 1.5;
  paint.stroke();
};

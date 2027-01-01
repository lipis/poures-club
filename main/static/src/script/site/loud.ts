// How loud a song is from one moment to the next, a letter for each eighth of a second (tracks.py
// keeps it). Whoever brings an MP3 in finds it out in their browser, and whatever moves with a song
// reads it: the lights of the stage (tv-sound.ts) and the fries of a clip (mtv-clip.ts).
const EVERY = 8; // values in a second
const TOP = 35; // the loudest of them, a z
const RATE = 8000; // enough to know how loud it is

/** From 0 to 1, between one value and the next, so that nothing jumps. */
export const loudAt = (loud: string, seconds: number): number => {
  const at = Math.max(0, seconds) * EVERY;
  const value = (n: number): number =>
    Number.parseInt(loud[Math.min(n, loud.length - 1)] ?? '0', TOP + 1) / TOP;
  const from = Math.floor(at);
  return value(from) + (value(from + 1) - value(from)) * (at - from);
};

/** All of a song. Only a browser can open the sound of an MP3; when it can't, everything goes on
 * without. */
export const loudnessOf = async (file: File): Promise<string> => {
  try {
    const context = new OfflineAudioContext(1, 1, RATE);
    const sound = await context.decodeAudioData(await file.arrayBuffer());
    const step = sound.sampleRate / EVERY;
    const sums = new Float64Array(Math.max(1, Math.floor(sound.length / step)));
    for (let channel = 0; channel < sound.numberOfChannels; channel++) {
      const samples = sound.getChannelData(channel);
      for (let at = 0; at < samples.length; at++) {
        const part = Math.floor(at / step);
        if (part < sums.length) sums[part] += samples[at] ** 2;
      }
    }
    const most = Math.sqrt(sums.reduce((a, b) => Math.max(a, b), 0)) || 1;
    return Array.from(sums, (sum) =>
      Math.round((TOP * Math.sqrt(sum)) / most).toString(TOP + 1),
    ).join('');
  } catch {
    return '';
  }
};

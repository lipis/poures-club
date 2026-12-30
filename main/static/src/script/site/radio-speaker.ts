// The speaker of the radio (radio.ts): some thousand holes, and each is as big as the picture
// is dark there, so that from a little further away they are somebody. Without a station there
// is only snow in it, and the picture comes in together with the sound.
import {clamp, sharpen} from './paint';

const PITCH = 6.2; // pixels from one hole to the next
const LEAST = 0.1; // of what there is for a hole: how big one is where the picture is white
const MOST = 0.47;
const NOBODY = 0.5; // how dark it is all over, without a picture
const SNOW_MS = 55;

export class Speaker {
  /** 1: the picture, 0: snow. */
  clear = 1;
  /** Where the beat is, from 1 down to 0, and -1 for none. */
  beat = -1;
  private picture: Float32Array | null = null;
  private wide = 0;
  private dots = new Float32Array(0);
  private snow = new Float32Array(0);
  private snowed = 0;
  private count = 0;
  private time = 0;

  constructor(
    private readonly canvas: HTMLCanvasElement,
    private readonly color: string,
  ) {}

  /** What it is a picture of. */
  async see(url: string): Promise<void> {
    const image = new Image();
    image.src = url;
    await image.decode();
    const canvas = document.createElement('canvas');
    const side = Math.min(image.naturalWidth, image.naturalHeight);
    canvas.width = side;
    canvas.height = side;
    const paint = canvas.getContext('2d', {willReadFrequently: true});
    if (!paint) return;
    paint.drawImage(
      image,
      (side - image.naturalWidth) / 2,
      (side - image.naturalHeight) / 2,
    );
    const {data} = paint.getImageData(0, 0, side, side);
    this.picture = new Float32Array(side * side);
    for (let i = 0; i < this.picture.length; i++) {
      this.picture[i] = 1 - data[i * 4] / 255;
    }
    this.wide = side;
    this.size();
  }

  /** As many holes as there is room for. */
  size(): void {
    const {clientWidth} = this.canvas;
    this.count = Math.max(Math.round(clientWidth / PITCH), 1);
    const {count, picture, wide} = this;
    this.dots = new Float32Array(count * count).fill(NOBODY);
    this.snow = new Float32Array(count * count);
    this.snowed = 0;
    if (!picture) return;
    // What the picture has where each hole is.
    const step = wide / count;
    for (let y = 0; y < count; y++) {
      for (let x = 0; x < count; x++) {
        let [sum, seen] = [0, 0];
        const bottom = Math.max(Math.floor((y + 1) * step), y * step + 1);
        const right = Math.max(Math.floor((x + 1) * step), x * step + 1);
        for (let py = Math.floor(y * step); py < bottom && py < wide; py++) {
          for (let px = Math.floor(x * step); px < right && px < wide; px++) {
            sum += picture[py * wide + px];
            seen += 1;
          }
        }
        this.dots[y * count + x] = sum / Math.max(seen, 1);
      }
    }
  }

  draw(ms: number): void {
    const [paint, width, height] = sharpen(this.canvas);
    if (!paint || !width) return;
    this.time += ms;
    this.snowed -= ms;
    if (this.clear < 1 && this.snowed <= 0) {
      this.snowed = SNOW_MS;
      for (let i = 0; i < this.snow.length; i++) {
        this.snow[i] = Math.random() ** 2.2;
      }
    }
    const {count, clear} = this;
    const step = width / count;
    const middle = (count - 1) / 2;
    paint.clearRect(0, 0, width, height);
    paint.fillStyle = this.color;
    paint.beginPath();
    for (let y = 0; y < count; y++) {
      for (let x = 0; x < count; x++) {
        const at = y * count + x;
        let big = this.dots[at] * clear + this.snow[at] * 0.8 * (1 - clear);
        if (this.beat >= 0) {
          // It goes out from the middle.
          const far = Math.hypot(x - middle, y - middle) / middle;
          const push = Math.sin(far * 7 - this.time * 0.011);
          big = clamp(big + (0.05 + 0.16 * this.beat) * push * clear);
        }
        const r = step * (LEAST + (MOST - LEAST) * big);
        const cx = (x + 0.5) * step;
        const cy = (y + 0.5) * step;
        paint.moveTo(cx + r, cy);
        paint.arc(cx, cy, r, 0, 7);
      }
    }
    paint.fill();
  }
}

import { faded, paintFrost, seededRandom, type FrostPalette } from '@/utils/santa/frost';
import { HAND_DETAILS, HAND_GRID, HAND_OUTLINE, placeHands, type Hand } from '@/utils/santa/hands';
import {
  groupIntoWishes,
  resample,
  type Point,
  type Stroke,
  type Wish,
} from '@/utils/santa/wishes';

/** One wish on its way to becoming a hand. Times are in seconds. */
interface Spell {
  wish: Wish;
  hand: Hand;
  delay: number;
  flakes: { from: Point; to: Point; lag: number; size: number }[];
}

const TAU = Math.PI * 2;

// One spell: the lines freeze over, their snow swirls once, and the hand melts through.
const FREEZE_TIME = 0.6;
const SWIRL_TIME = 1.6;
const HAND_START = 1.5;
const HAND_TIME = 0.8;
const SPELL_TIME = 2.6;
// The first hand lands alone, so the joke is clear before the others follow.
const SECOND_SPELL_DELAY = 1.5;
const SPELL_GAP = 0.45;
const MAX_QUEUE_TIME = 2.7;

const FLAKE_STEP = 4;
/** Shared by all the hands, so a window full of drawings still moves smoothly. */
const MAX_FLAKES = 3000;
const GUST_FLAKES = 160;

const share = (value: number) => Math.min(Math.max(value, 0), 1);
const easeInOut = (t: number) => (t < 0.5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2);

const samplePath = (d: string): Point[] => {
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', d);
  const length = path.getTotalLength();
  const points: Point[] = [];
  for (let at = 0; at < length; at += FLAKE_STEP) points.push(path.getPointAtLength(at));
  return points;
};

const onPane = ({ center, size, angle }: Hand, point: Point): Point => {
  const scale = size / HAND_GRID.height;
  const x = (point.x - HAND_GRID.width / 2) * scale;
  const y = (point.y - HAND_GRID.height / 2) * scale;
  return {
    x: center.x + x * Math.cos(angle) - y * Math.sin(angle),
    y: center.y + x * Math.sin(angle) + y * Math.cos(angle),
  };
};

/**
 * The frozen pane on a canvas: visitors wipe lines into the frost, and `grantWishes` turns each
 * painted thing into a hand. It knows nothing about React or the page around it.
 */
export class FrostWindow {
  private readonly ctx: CanvasRenderingContext2D;
  private readonly frost = document.createElement('canvas');
  private readonly flake = document.createElement('canvas');
  private readonly handOutline = new Path2D(HAND_OUTLINE);
  private readonly handLines = new Path2D([HAND_OUTLINE, ...HAND_DETAILS].join(''));
  /** Measured from the middle of the pane, so a resize keeps the drawing centred. */
  private strokes: Stroke[] = [];
  private spells: Spell[] = [];
  private seed = 0;
  private startedAt = 0;
  private frame = 0;
  private width = 0;
  private height = 0;

  constructor(
    private readonly canvas: HTMLCanvasElement,
    private readonly palette: FrostPalette
  ) {
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('This browser has no 2D canvas');
    this.ctx = ctx;
    this.drawFlakeSprite();
    this.resize();
  }

  get strokeCount(): number {
    return this.strokes.length;
  }

  resize() {
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    this.width = this.canvas.clientWidth;
    this.height = this.canvas.clientHeight;
    for (const layer of [this.canvas, this.frost]) {
      layer.width = Math.round(this.width * ratio);
      layer.height = Math.round(this.height * ratio);
    }
    const frostCtx = this.frost.getContext('2d')!;
    frostCtx.scale(ratio, ratio);
    paintFrost(frostCtx, this.width, this.height, this.palette);
    this.ctx.scale(ratio, ratio);
    if (this.spells.length) this.prepareSpells();
    if (!this.startedAt) this.draw();
  }

  startStroke(point: Point) {
    this.strokes.push([this.fromMiddle(point)]);
    this.requestDraw();
  }

  extendStroke(point: Point) {
    this.strokes.at(-1)?.push(this.fromMiddle(point));
    this.requestDraw();
  }

  undo() {
    this.strokes.pop();
    this.requestDraw();
  }

  clear() {
    this.stop();
    this.strokes = [];
    this.spells = [];
    this.draw();
  }

  /** Turns every painted thing into a hand and returns how many there are. */
  grantWishes({ animate, onDone }: { animate: boolean; onDone: () => void }): number {
    this.stop();
    this.seed = Math.floor(Math.random() * 1e9);
    this.prepareSpells();
    if (!animate) {
      this.draw();
      onDone();
      return this.spells.length;
    }

    const length = Math.max(...this.spells.map(({ delay }) => delay)) + SPELL_TIME;
    this.startedAt = performance.now();
    const step = (now: number) => {
      const time = Math.max(0, (now - this.startedAt) / 1000);
      if (time >= length) {
        this.stop();
        this.draw();
        onDone();
        return;
      }
      this.drawMagic(time, length);
      this.frame = requestAnimationFrame(step);
    };
    this.frame = requestAnimationFrame(step);
    return this.spells.length;
  }

  destroy() {
    this.stop();
  }

  private stop() {
    cancelAnimationFrame(this.frame);
    this.frame = 0;
    this.startedAt = 0;
  }

  private get shortSide(): number {
    return Math.min(this.width, this.height);
  }

  private get brush(): number {
    return Math.min(Math.max(this.shortSide * 0.022, 8), 13);
  }

  private fromMiddle({ x, y }: Point): Point {
    return { x: x - this.width / 2, y: y - this.height / 2 };
  }

  private paneStrokes(): Stroke[] {
    return this.strokes.map((stroke) =>
      stroke.map(({ x, y }) => ({ x: x + this.width / 2, y: y + this.height / 2 }))
    );
  }

  private prepareSpells() {
    const random = seededRandom(this.seed);
    const reach = Math.min(Math.max(this.shortSide * 0.06, 22), 40);
    const wishes = groupIntoWishes(this.paneStrokes(), reach);
    const hands = placeHands(wishes, { width: this.width, height: this.height }, random);
    const shape = [HAND_OUTLINE, ...HAND_DETAILS].flatMap(samplePath);
    const keep = Math.min(1, MAX_FLAKES / (shape.length * wishes.length));
    const gap = Math.min(SPELL_GAP, MAX_QUEUE_TIME / wishes.length);

    this.spells = wishes.map((wish, i) => {
      const painted = wish.flatMap((stroke) => resample(stroke, FLAKE_STEP));
      return {
        wish,
        hand: hands[i],
        delay: i === 0 ? 0 : SECOND_SPELL_DELAY + (i - 1) * gap,
        flakes: shape
          .filter(() => random() < keep)
          .map((point) => ({
            from: painted[Math.floor(random() * painted.length)],
            to: onPane(hands[i], point),
            lag: random() * 0.3,
            size: 4 + random() * 9,
          })),
      };
    });
  }

  private requestDraw() {
    if (this.frame) return;
    this.frame = requestAnimationFrame(() => {
      this.frame = 0;
      this.draw();
    });
  }

  private draw() {
    this.drawFrost();
    if (this.spells.length) this.spells.forEach(({ hand }) => this.meltHand(hand, 1));
    else this.meltStrokes(this.paneStrokes(), 1);
  }

  private drawMagic(time: number, length: number) {
    this.drawFrost();
    this.spells.forEach((spell) => {
      const age = time - spell.delay;
      this.meltStrokes(spell.wish, 1 - share(age / FREEZE_TIME));
      this.meltHand(spell.hand, share((age - HAND_START) / HAND_TIME));
    });
    this.spells.forEach((spell) => this.drawSwirl(spell, time - spell.delay));
    this.drawGust(time, length);
  }

  private drawFrost() {
    this.ctx.clearRect(0, 0, this.width, this.height);
    this.ctx.drawImage(this.frost, 0, 0, this.width, this.height);
  }

  /** Pushed-up snow beside the line first, then the clear glass. */
  private melt(alpha: number, width: number, rim: number, trace: () => void) {
    const { ctx } = this;
    ctx.save();
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.strokeStyle = this.palette.rime;
    ctx.globalAlpha = alpha * 0.6;
    ctx.lineWidth = width + rim;
    trace();
    ctx.globalCompositeOperation = 'destination-out';
    ctx.globalAlpha = alpha * 0.96;
    ctx.lineWidth = width;
    trace();
    ctx.restore();
  }

  private meltStrokes(strokes: Stroke[], alpha: number) {
    if (alpha <= 0) return;
    const { ctx } = this;
    this.melt(alpha, this.brush, 5, () => {
      ctx.beginPath();
      strokes.forEach((stroke) => {
        ctx.moveTo(stroke[0].x, stroke[0].y);
        // A single tap still leaves a dot: a line to itself with a round cap.
        stroke.forEach(({ x, y }) => ctx.lineTo(x, y));
      });
      ctx.stroke();
    });
  }

  private meltHand(hand: Hand, alpha: number) {
    if (alpha <= 0) return;
    const { ctx } = this;
    const scale = hand.size / HAND_GRID.height;

    ctx.save();
    ctx.translate(hand.center.x, hand.center.y);
    ctx.rotate(hand.angle);
    ctx.scale(scale, scale);
    ctx.translate(-HAND_GRID.width / 2, -HAND_GRID.height / 2);
    ctx.globalAlpha = alpha * 0.45;
    ctx.fillStyle = this.palette.rime;
    ctx.fill(this.handOutline);
    const width = Math.min(this.brush / scale, 7);
    this.melt(alpha, width, 5 / scale, () => ctx.stroke(this.handLines));
    ctx.restore();
  }

  private drawSwirl({ flakes, hand }: Spell, age: number) {
    if (age <= 0 || age >= SPELL_TIME) return;
    const { ctx } = this;
    const { center } = hand;
    flakes.forEach(({ from, to, lag, size }) => {
      const travel = easeInOut(share((age - lag) / SWIRL_TIME));
      const x = from.x + (to.x - from.x) * travel - center.x;
      const y = from.y + (to.y - from.y) * travel - center.y;
      const turn = travel * TAU;
      const reach = 1 + 0.45 * Math.sin(Math.PI * travel);
      ctx.globalAlpha =
        share((age - lag / 2) / 0.2) * (1 - share((age - HAND_START - 0.4) / (HAND_TIME - 0.1)));
      ctx.drawImage(
        this.flake,
        center.x + (x * Math.cos(turn) - y * Math.sin(turn)) * reach - size / 2,
        center.y + (x * Math.sin(turn) + y * Math.cos(turn)) * reach - size / 2,
        size,
        size
      );
    });
    ctx.globalAlpha = 1;
  }

  /** Wind blowing snow across the whole pane while the magic lasts. */
  private drawGust(time: number, length: number) {
    const { ctx } = this;
    const random = seededRandom(this.seed);
    ctx.globalAlpha = 0.85 * share(time / 0.5) * share((length - time) / 0.8);
    for (let i = 0; i < GUST_FLAKES; i++) {
      const size = 4 + random() * 12;
      const speed = 0.25 + random() * 0.35;
      const x = (random() + time * speed) % 1.1;
      const y = (random() + time * speed * 0.5) % 1.1;
      const sway = Math.sin(time * 3 + i) * 10;
      ctx.drawImage(
        this.flake,
        (x - 0.05) * this.width,
        (y - 0.05) * this.height + sway,
        size,
        size
      );
    }
    ctx.globalAlpha = 1;
  }

  private drawFlakeSprite() {
    const size = 32;
    this.flake.width = size;
    this.flake.height = size;
    const ctx = this.flake.getContext('2d')!;
    const glow = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
    glow.addColorStop(0, this.palette.rime);
    glow.addColorStop(0.35, this.palette.rime);
    glow.addColorStop(1, faded(this.palette.rime));
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, size, size);
  }
}

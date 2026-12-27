/** Six-digit hex colours, so `faded` can add the alpha. */
export interface FrostPalette {
  frost: string;
  rime: string;
}

/** The same colour at zero alpha. Fading to `transparent` goes through grey on a canvas. */
export const faded = (hex: string) => `${hex}00`;

/** A small repeatable random source, so the same frost comes back after a resize. */
export const seededRandom = (seed: number) => () => {
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

const FERN_GAP = 38;

const drawFern = (
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  angle: number,
  length: number,
  random: () => number
) => {
  const endX = x + Math.cos(angle) * length;
  const endY = y + Math.sin(angle) * length;
  ctx.lineWidth = Math.max(0.6, length / 40);
  ctx.beginPath();
  ctx.moveTo(x, y);
  ctx.lineTo(endX, endY);
  ctx.stroke();
  if (length < 12) return;
  for (let share = 0.2; share < 0.95; share += 0.16) {
    const branch = length * (1 - share) * (0.45 + random() * 0.2);
    const fromX = x + (endX - x) * share;
    const fromY = y + (endY - y) * share;
    // Ice crystals branch at 60 degrees.
    drawFern(ctx, fromX, fromY, angle + Math.PI / 3, branch, random);
    drawFern(ctx, fromX, fromY, angle - Math.PI / 3, branch, random);
  }
};

/** Paints a frozen pane: even frost, thick white edges, and ice ferns growing in from them. */
export const paintFrost = (
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  { frost, rime }: FrostPalette
) => {
  const random = seededRandom(24);
  ctx.globalAlpha = 0.86;
  ctx.fillStyle = frost;
  ctx.fillRect(0, 0, width, height);

  const depth = Math.min(width, height) * 0.24;
  const edges: [number, number, number, number][] = [
    [0, 0, depth, 0],
    [width, 0, width - depth, 0],
    [0, 0, 0, depth],
    [0, height, 0, height - depth],
  ];
  ctx.globalAlpha = 0.6;
  edges.forEach((edge) => {
    const gradient = ctx.createLinearGradient(...edge);
    gradient.addColorStop(0, rime);
    gradient.addColorStop(1, faded(rime));
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, width, height);
  });

  ctx.fillStyle = rime;
  for (let i = 0; i < (width * height) / 160; i++) {
    ctx.globalAlpha = 0.08 + random() * 0.3;
    const size = 0.5 + random() * 1.3;
    ctx.fillRect(random() * width, random() * height, size, size);
  }

  ctx.strokeStyle = rime;
  ctx.lineCap = 'round';
  ctx.globalAlpha = 0.5;
  const fernLength = () => depth * (0.35 + random() * 0.65);
  const tilt = () => (random() - 0.5) * 0.9;
  for (let x = random() * FERN_GAP; x < width; x += FERN_GAP * (0.6 + random())) {
    drawFern(ctx, x, 0, Math.PI / 2 + tilt(), fernLength() * 0.7, random);
    drawFern(ctx, x, height, -Math.PI / 2 + tilt(), fernLength() * 0.7, random);
  }
  for (let y = random() * FERN_GAP; y < height; y += FERN_GAP * (0.6 + random())) {
    drawFern(ctx, 0, y, tilt(), fernLength(), random);
    drawFern(ctx, width, y, Math.PI + tilt(), fernLength(), random);
  }
  ctx.globalAlpha = 1;
};

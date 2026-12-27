export interface Point {
  x: number;
  y: number;
}

export type Stroke = Point[];

/** One painted thing: every stroke that belongs to it. */
export type Wish = Stroke[];

export interface Box {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

/** A wish smaller than this is a stray tap, not a drawing. */
const STRAY_SIZE = 24;

export const boxOf = (strokes: Stroke[]): Box => {
  const box: Box = { left: Infinity, top: Infinity, right: -Infinity, bottom: -Infinity };
  strokes.flat().forEach(({ x, y }) => {
    box.left = Math.min(box.left, x);
    box.top = Math.min(box.top, y);
    box.right = Math.max(box.right, x);
    box.bottom = Math.max(box.bottom, y);
  });
  return box;
};

export const longSide = (box: Box): number => Math.max(box.right - box.left, box.bottom - box.top);

/** Points at an even step along a stroke, so a fast line is as dense as a slow one. */
export const resample = (stroke: Stroke, step: number): Stroke => {
  const points = [stroke[0]];
  for (let i = 1; i < stroke.length; i++) {
    const from = stroke[i - 1];
    const to = stroke[i];
    const parts = Math.max(1, Math.ceil(Math.hypot(to.x - from.x, to.y - from.y) / step));
    for (let part = 1; part <= parts; part++) {
      const share = part / parts;
      points.push({ x: from.x + (to.x - from.x) * share, y: from.y + (to.y - from.y) * share });
    }
  }
  return points;
};

const distance = (a: Wish, b: Wish): number => {
  let nearest = Infinity;
  for (const p of a.flat()) {
    for (const q of b.flat()) {
      nearest = Math.min(nearest, Math.hypot(p.x - q.x, p.y - q.y));
    }
  }
  return nearest;
};

const isInside = (inner: Box, outer: Box): boolean =>
  inner.left >= outer.left &&
  inner.right <= outer.right &&
  inner.top >= outer.top &&
  inner.bottom <= outer.bottom;

const boxGap = (a: Box, b: Box): number =>
  Math.hypot(
    Math.max(0, a.left - b.right, b.left - a.right),
    Math.max(0, a.top - b.bottom, b.top - a.bottom)
  );

/** Near each other, or one drawn inside the other, like the eyes in a face. */
const belongTogether = (a: Wish, b: Wish, reach: number): boolean => {
  const boxA = boxOf(a);
  const boxB = boxOf(b);
  // Comparing every point is slow, so far apart boxes are ruled out first.
  if (boxGap(boxA, boxB) > reach) return false;
  return isInside(boxA, boxB) || isInside(boxB, boxA) || distance(a, b) <= reach;
};

const mergeWhile = (wishes: Wish[], findPair: (wishes: Wish[]) => [number, number] | null) => {
  let merged = wishes;
  for (let pair = findPair(merged); pair; pair = findPair(merged)) {
    const [into, from] = pair;
    const joined = [...merged[into], ...merged[from]];
    merged = merged.map((wish, i) => (i === into ? joined : wish)).filter((_, i) => i !== from);
  }
  return merged;
};

/** Splits a painting into the separate things in it, in the order they were painted. */
export const groupIntoWishes = (strokes: Stroke[], reach: number): Wish[] => {
  const wishes = mergeWhile(
    strokes.map((stroke) => [resample(stroke, reach / 3)]),
    (current) => {
      for (let a = 0; a < current.length; a++) {
        for (let b = a + 1; b < current.length; b++) {
          if (belongTogether(current[a], current[b], reach)) return [a, b];
        }
      }
      return null;
    }
  );

  return mergeWhile(wishes, (current) => {
    const stray = current.findIndex((wish) => longSide(boxOf(wish)) < STRAY_SIZE);
    if (stray < 0 || current.length === 1) return null;
    const others = current.map((_, i) => i).filter((i) => i !== stray);
    const gaps = new Map(others.map((i) => [i, distance(current[stray], current[i])]));
    const nearest = others.reduce((best, i) => (gaps.get(i)! < gaps.get(best)! ? i : best));
    return [nearest, stray];
  });
};

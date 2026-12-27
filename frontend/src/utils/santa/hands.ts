import { boxOf, longSide, type Point, type Wish } from '@/utils/santa/wishes';

/** Santa's hand, drawn on a grid of this size. */
export const HAND_GRID = { width: 118, height: 176 };

/** The closed outline. It is also the shape that gets filled. */
export const HAND_OUTLINE =
  'M38 150C29 143 21 132 14 118C8 107 5 97 10 92C15 87 23 93 28 102V81C28 66 48 66 48 81V20C48 5 70 5 70 20V81C70 67 90 67 90 82V88C90 76 108 76 108 89V114C108 131 101 142 92 150Z';

/** The folds between the fingers, and the fur cuff. */
export const HAND_DETAILS = [
  'M48 81V103',
  'M70 81V105',
  'M90 88V107',
  'M34 150H98C113 150 113 172 98 172H34C19 172 19 150 34 150Z',
];

export interface Hand {
  center: Point;
  /** Height in pixels. */
  size: number;
  /** Lean in radians. */
  angle: number;
}

interface Pane {
  width: number;
  height: number;
}

const MIN_LEAN = 10;
const MAX_LEAN = 35;
const MARGIN = 12;
const SPREAD_ROUNDS = 60;

const clamp = (value: number, min: number, max: number) =>
  Math.min(Math.max(value, min), Math.max(min, max));

const keepInside = (hand: Hand, pane: Pane) => {
  const cos = Math.abs(Math.cos(hand.angle));
  const sin = Math.abs(Math.sin(hand.angle));
  const width = (hand.size * HAND_GRID.width) / HAND_GRID.height;
  const halfWidth = (width * cos + hand.size * sin) / 2 + MARGIN;
  const halfHeight = (width * sin + hand.size * cos) / 2 + MARGIN;
  hand.center.x = clamp(hand.center.x, halfWidth, pane.width - halfWidth);
  hand.center.y = clamp(hand.center.y, halfHeight, pane.height - halfHeight);
};

const pushApart = (a: Hand, b: Hand) => {
  const dx = b.center.x - a.center.x || 0.01;
  const dy = b.center.y - a.center.y;
  const gap = Math.hypot(dx, dy);
  const overlap = (a.size + b.size) * 0.42 - gap;
  if (overlap <= 0) return;
  const shift = overlap / 2 / gap;
  a.center.x -= dx * shift;
  a.center.y -= dy * shift;
  b.center.x += dx * shift;
  b.center.y += dy * shift;
};

/** One hand per wish, where the wish was. A lone hand stands straight and fills the pane. */
export const placeHands = (wishes: Wish[], pane: Pane, random: () => number): Hand[] => {
  const shortSide = Math.min(pane.width, pane.height);
  if (wishes.length === 1) {
    const size = Math.min(pane.height * 0.88, pane.width * 1.1);
    return [{ center: { x: pane.width / 2, y: pane.height / 2 }, size, angle: 0 }];
  }

  const share = Math.sqrt((pane.width * pane.height) / wishes.length);
  const maxSize = Math.min(share * 0.85, shortSide * 0.7);
  const minSize = Math.min(130, maxSize);
  const firstSide = random() < 0.5 ? -1 : 1;
  const hands = wishes.map((wish, i) => {
    const box = boxOf(wish);
    const lean = MIN_LEAN + random() * (MAX_LEAN - MIN_LEAN);
    const side = i % 2 ? -firstSide : firstSide;
    return {
      center: { x: (box.left + box.right) / 2, y: (box.top + box.bottom) / 2 },
      size: clamp(longSide(box) * 1.15, minSize, maxSize),
      angle: (side * lean * Math.PI) / 180,
    };
  });

  for (let round = 0; round < SPREAD_ROUNDS; round++) {
    hands.forEach((hand, i) => hands.slice(i + 1).forEach((other) => pushApart(hand, other)));
    hands.forEach((hand) => keepInside(hand, pane));
  }
  return hands;
};

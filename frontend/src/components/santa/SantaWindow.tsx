import Link from 'next/link';
import {
  useEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type PointerEvent as ReactPointerEvent,
} from 'react';
import NightVillage from '@/components/santa/NightVillage';
import PaintHint from '@/components/santa/PaintHint';
import Button from '@/components/ui/Button';
import { SITE_NAME, absoluteUrl } from '@/constants/site';
import { SANTA_PAGE } from '@/constants/santa';
import styles from '@/styles/Santa.module.css';
import { FrostWindow } from '@/utils/santa/FrostWindow';
import type { Point } from '@/utils/santa/wishes';

type Phase = 'painting' | 'magic' | 'answered';

const KEY_STEP = 14;
const KEY_MOVES: Record<string, Point> = {
  ArrowUp: { x: 0, y: -KEY_STEP },
  ArrowDown: { x: 0, y: KEY_STEP },
  ArrowLeft: { x: -KEY_STEP, y: 0 },
  ArrowRight: { x: KEY_STEP, y: 0 },
};

const token = (name: string) =>
  getComputedStyle(document.documentElement).getPropertyValue(name).trim();

const matches = (query: string) => window.matchMedia(query).matches;

/** The whole page: a frosted window to paint a wish on, and Santa's answer to it. */
export default function SantaWindow() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const frostRef = useRef<FrostWindow | null>(null);
  const pointerRef = useRef<number | null>(null);
  const keyPointRef = useRef<Point | null>(null);

  const [phase, setPhase] = useState<Phase>('painting');
  const [strokeCount, setStrokeCount] = useState(0);
  const [wishCount, setWishCount] = useState(0);
  const [note, setNote] = useState('');

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const frost = new FrostWindow(canvas, {
      frost: token('--color-frost'),
      rime: token('--color-rime'),
    });
    frostRef.current = frost;
    const observer = new ResizeObserver(() => frost.resize());
    observer.observe(canvas);
    return () => {
      observer.disconnect();
      frost.destroy();
    };
  }, []);

  const syncStrokes = () => {
    setStrokeCount(frostRef.current?.strokeCount ?? 0);
    setNote('');
  };

  const pointOf = (event: PointerEvent | ReactPointerEvent): Point => {
    const { left, top } = canvasRef.current!.getBoundingClientRect();
    return { x: event.clientX - left, y: event.clientY - top };
  };

  const handlePointerDown = (event: ReactPointerEvent<HTMLCanvasElement>) => {
    // One finger paints. A second one, or a right click, is ignored.
    if (phase !== 'painting' || pointerRef.current !== null || event.button !== 0) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    pointerRef.current = event.pointerId;
    keyPointRef.current = null;
    frostRef.current?.startStroke(pointOf(event));
    syncStrokes();
  };

  const handlePointerMove = (event: ReactPointerEvent<HTMLCanvasElement>) => {
    if (event.pointerId !== pointerRef.current) return;
    // The browser groups fast moves; the grouped points keep a quick curve round.
    const moves = event.nativeEvent.getCoalescedEvents?.() ?? [];
    (moves.length ? moves : [event.nativeEvent]).forEach((move) =>
      frostRef.current?.extendStroke(pointOf(move))
    );
  };

  const handlePointerEnd = (event: ReactPointerEvent<HTMLCanvasElement>) => {
    if (event.pointerId === pointerRef.current) pointerRef.current = null;
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLCanvasElement>) => {
    const move = KEY_MOVES[event.key];
    if (!move || phase !== 'painting') return;
    event.preventDefault();
    const { clientWidth, clientHeight } = event.currentTarget;
    const from = keyPointRef.current ?? { x: clientWidth / 2, y: clientHeight / 2 };
    const to = {
      x: Math.min(Math.max(from.x + move.x, 0), clientWidth),
      y: Math.min(Math.max(from.y + move.y, 0), clientHeight),
    };
    if (!keyPointRef.current) frostRef.current?.startStroke(from);
    frostRef.current?.extendStroke(to);
    keyPointRef.current = to;
    syncStrokes();
  };

  const undo = () => {
    keyPointRef.current = null;
    frostRef.current?.undo();
    syncStrokes();
  };

  const sendToSanta = () => {
    const frost = frostRef.current;
    // aria-disabled does not stop the Enter key, so the magic could start twice.
    if (!frost || phase !== 'painting') return;
    if (!strokeCount) {
      setNote('Paint something first. Santa cannot read minds.');
      return;
    }
    pointerRef.current = null;
    setPhase('magic');
    setNote('Santa is looking at your wish...');
    const count = frost.grantWishes({
      animate: !matches('(prefers-reduced-motion: reduce)'),
      onDone: () => {
        setPhase('answered');
        setNote('');
      },
    });
    setWishCount(count);
  };

  const paintAgain = () => {
    keyPointRef.current = null;
    frostRef.current?.clear();
    setPhase('painting');
    syncStrokes();
  };

  const prankFriend = async () => {
    const url = absoluteUrl(SANTA_PAGE.path);
    try {
      // On a computer a copied link is quicker than the system share window.
      if (navigator.share && matches('(pointer: coarse)')) {
        await navigator.share({ title: SANTA_PAGE.title, text: SANTA_PAGE.description, url });
        return;
      }
      await navigator.clipboard.writeText(url);
      setNote('Link copied. Send it to someone who trusts you.');
    } catch (error) {
      // Closing the share menu is a choice, not a failure.
      if (error instanceof DOMException && error.name === 'AbortError') return;
      setNote(`Copy this link: ${url}`);
    }
  };

  const answered = phase === 'answered';
  const answer =
    wishCount > 1
      ? `Santa saw your ${wishCount} wishes. Here are his answers.`
      : 'Santa saw your wish. Here is his answer.';

  return (
    <main className={styles.room}>
      <div className={styles.window}>
        <header className={styles.title}>
          <h1 aria-live='polite'>{answered ? answer : SANTA_PAGE.title}</h1>
          {answered ? (
            <p>
              Merry Christmas and a Happy New Year, from{' '}
              <Link href='/' className={styles.signature}>
                {SITE_NAME}
              </Link>
            </p>
          ) : (
            <p>Paint it on the frosty window. One thing or many, he sees them all.</p>
          )}
        </header>
        <div className={styles.glass}>
          <NightVillage />
          <canvas
            ref={canvasRef}
            className={styles.pane}
            data-phase={phase}
            role='img'
            aria-label={
              answered
                ? 'Your painting turned into a middle finger in the frost'
                : 'Frosty window. Paint with a finger, a mouse or the arrow keys.'
            }
            tabIndex={0}
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerEnd}
            onPointerCancel={handlePointerEnd}
            onKeyDown={handleKeyDown}
          />
          {phase === 'painting' && !strokeCount && <PaintHint />}
        </div>
      </div>

      <div className={styles.sill}>
        <p className={styles.note} role='status'>
          {note}
        </p>
        <div className={styles.actions}>
          {answered ? (
            <Button variant='secondary' onClick={paintAgain}>
              Paint again
            </Button>
          ) : (
            <Button variant='secondary' onClick={undo} disabled={!strokeCount || phase === 'magic'}>
              Undo
            </Button>
          )}
          {/* One button in every phase, so the keyboard focus never gets lost. */}
          <Button onClick={answered ? prankFriend : sendToSanta} aria-disabled={phase === 'magic'}>
            {answered ? 'Prank a friend' : 'Send it to Santa'}
          </Button>
        </div>
      </div>
    </main>
  );
}

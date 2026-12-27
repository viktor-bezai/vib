import styles from '@/styles/Santa.module.css';

/** One line, so a single fingertip can follow it: the bow, the box, then the ribbon. */
const GIFT =
  'M100 62C70 10 28 18 42 46C50 60 80 62 100 62C130 10 172 18 158 46C150 60 120 62 100 62H20V170H180V62H100V170';

/** Shows how the page works: a gift draws itself, then an arrow points at the send button. */
export default function PaintHint() {
  return (
    <div className={styles.hint} aria-hidden='true'>
      <div className={styles.example}>
        <svg viewBox='0 0 200 180'>
          <path className={styles.exampleLine} d={GIFT} pathLength={1} />
          <circle className={styles.fingertip} r='9' style={{ offsetPath: `path('${GIFT}')` }} />
        </svg>
        <p>Draw something</p>
      </div>
      <div className={styles.pointer}>
        <p>Then send it</p>
        <svg viewBox='0 0 60 90'>
          <path d='M10 4C44 14 50 44 40 80M24 66L40 82L52 62' pathLength={1} />
        </svg>
      </div>
    </div>
  );
}

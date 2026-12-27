import styles from '@/styles/Santa.module.css';

const STARS = [
  [90, 70], [210, 160], [330, 50], [470, 130], [560, 60], [690, 170], [800, 80], [930, 140],
  [1290, 90], [1380, 190], [1010, 50], [140, 270], [400, 250], [620, 290], [1230, 280], [860, 260],
]; // prettier-ignore

/** Each house: its left edge, its ground line and its size. */
const HOUSES = [
  { x: 170, y: 640, size: 110 },
  { x: 330, y: 665, size: 85 },
  { x: 640, y: 640, size: 120 },
  { x: 930, y: 665, size: 95 },
  { x: 1090, y: 645, size: 125 },
];

const TREES = [
  { x: 90, y: 650, size: 130 },
  { x: 500, y: 660, size: 170 },
  { x: 840, y: 655, size: 120 },
  { x: 1300, y: 665, size: 180 },
];

/** What is outside the window: a sleeping village under the moon. Seen where the frost is wiped. */
export default function NightVillage() {
  return (
    <svg
      className={styles.village}
      viewBox='0 0 1440 780'
      preserveAspectRatio='xMidYMax slice'
      aria-hidden='true'
    >
      <circle className={styles.lamp} cx='1130' cy='150' r='58' />
      {STARS.map(([x, y]) => (
        <circle key={x} className={styles.star} cx={x} cy={y} r='3' />
      ))}
      <path className={styles.hill} d='M0 520Q300 380 640 510T1440 440V780H0Z' />
      <path className={styles.snow} d='M0 650Q380 590 760 645T1440 630V780H0Z' />
      {TREES.map(({ x, y, size }) => (
        <path
          key={x}
          className={styles.hill}
          d={`M${x} ${y - size}l${size * 0.32} ${size}h${-size * 0.64}z`}
        />
      ))}
      {HOUSES.map(({ x, y, size }) => (
        <g key={x} transform={`translate(${x} ${y - size}) scale(${size / 100})`}>
          <path className={styles.night} d='M8 40h84v62H8z' />
          <path className={styles.snow} d='M50 0l54 46H-4z' />
          <path className={styles.lamp} d='M22 54h20v20H22zM58 54h20v20H58z' />
        </g>
      ))}
    </svg>
  );
}

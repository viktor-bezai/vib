import Link from 'next/link';
import type { Crumb } from '@/constants/breadcrumbs';
import styles from '@/styles/ui/Breadcrumbs.module.css';

/** The way back up from a page. First thing under the header, on every page but the home page. */
export default function Breadcrumbs({ trail }: { trail: Crumb[] }) {
  const parents = trail.slice(0, -1);
  const current = trail[trail.length - 1];
  return (
    <nav aria-label='Breadcrumb'>
      <ol className={styles.trail}>
        {parents.map((crumb) => (
          <li key={crumb.path} className={styles.crumb}>
            <Link href={crumb.path} className={styles.link}>
              {crumb.name}
            </Link>
          </li>
        ))}
        <li className={styles.crumb} aria-current='page'>
          {current.name}
        </li>
      </ol>
    </nav>
  );
}

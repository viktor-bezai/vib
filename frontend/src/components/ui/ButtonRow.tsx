import type { ReactNode } from 'react';
import styles from '@/styles/ui/ButtonRow.module.css';

/** Buttons side by side, stacked at one width on a phone. */
export default function ButtonRow({ children }: { children: ReactNode }) {
  return <div className={styles.row}>{children}</div>;
}

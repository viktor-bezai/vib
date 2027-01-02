import type { ReactNode } from 'react';
import styles from '@/styles/ui/ButtonRow.module.css';

interface ButtonRowProps {
  /** 'start' for a row under left-aligned text. */
  align?: 'center' | 'start';
  children: ReactNode;
}

/** Buttons side by side, stacked at one width on a phone. */
export default function ButtonRow({ align = 'center', children }: ButtonRowProps) {
  return (
    <div className={align === 'start' ? `${styles.row} ${styles.start}` : styles.row}>
      {children}
    </div>
  );
}

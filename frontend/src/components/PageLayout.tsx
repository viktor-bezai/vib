import type { ReactNode } from 'react';
import Header from '@/components/Header';
import ScrollToTop from '@/components/ScrollToTop';
import styles from '@/styles/PageLayout.module.css';

/** The frame around every page: the canvas, the header, the centred column and the back-to-top button. */
export default function PageLayout({ children }: { children: ReactNode }) {
  return (
    <main className={styles.main}>
      <Header />
      <div className={styles.container}>{children}</div>
      <ScrollToTop />
    </main>
  );
}

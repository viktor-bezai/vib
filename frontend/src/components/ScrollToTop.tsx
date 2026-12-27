import { useEffect, useState } from 'react';
import Icon from '@/components/ui/Icon';
import styles from '@/styles/ScrollToTop.module.css';

type Props = {
  /** Scroll distance (px) after which the button appears. */
  threshold?: number;
};

export default function ScrollToTop({ threshold = 300 }: Props) {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const onScroll = () => setVisible(window.scrollY > threshold);
    onScroll(); // sync on mount (e.g. reload while scrolled down)
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, [threshold]);

  const scrollToTop = () => {
    const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    window.scrollTo({ top: 0, behavior: prefersReduced ? 'auto' : 'smooth' });
  };

  if (!visible) return null;

  return (
    <button
      type='button'
      onClick={scrollToTop}
      className={styles.scrollToTop}
      aria-label='Scroll to top'
    >
      <Icon name='chevronUp' className={styles.icon} />
    </button>
  );
}

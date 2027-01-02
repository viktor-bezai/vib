import styles from '@/styles/ui/SectionTitle.module.css';

interface SectionTitleProps {
  title: string;
  /** One sentence under the title. */
  intro?: string;
  /** 'start' when the section's content sits on the left edge. */
  align?: 'center' | 'start';
}

/** The h2 that opens a section. */
export default function SectionTitle({ title, intro, align = 'center' }: SectionTitleProps) {
  return (
    <div className={align === 'start' ? `${styles.header} ${styles.start}` : styles.header}>
      <h2 className={styles.title}>{title}</h2>
      {intro && <p className={styles.intro}>{intro}</p>}
    </div>
  );
}

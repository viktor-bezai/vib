import styles from '@/styles/ui/SectionTitle.module.css';

interface SectionTitleProps {
  title: string;
  /** One sentence under the title. */
  intro?: string;
  /** The short accent bar under the title. */
  underlined?: boolean;
  /** 'start' when the section's content sits on the left edge. */
  align?: 'center' | 'start';
}

/** The h2 that opens a section. */
export default function SectionTitle({
  title,
  intro,
  underlined = false,
  align = 'center',
}: SectionTitleProps) {
  return (
    <div className={align === 'start' ? `${styles.header} ${styles.start}` : styles.header}>
      <h2 className={underlined ? `${styles.title} ${styles.underlined}` : styles.title}>
        {title}
      </h2>
      {intro && <p className={styles.intro}>{intro}</p>}
    </div>
  );
}

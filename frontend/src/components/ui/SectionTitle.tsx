import styles from '@/styles/ui/SectionTitle.module.css';

interface SectionTitleProps {
  title: string;
  /** One sentence under the title. */
  intro?: string;
  /** The short accent bar under the title. */
  underlined?: boolean;
}

/** The centred h2 that opens a section. */
export default function SectionTitle({ title, intro, underlined = false }: SectionTitleProps) {
  return (
    <div className={styles.header}>
      <h2 className={underlined ? `${styles.title} ${styles.underlined}` : styles.title}>
        {title}
      </h2>
      {intro && <p className={styles.intro}>{intro}</p>}
    </div>
  );
}

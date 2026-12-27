import type { ReactNode } from 'react';
import Icon, { type IconName } from '@/components/ui/Icon';
import styles from '@/styles/ui/FeatureCard.module.css';

interface FeatureCardProps {
  title: string;
  icon?: IconName;
  children: ReactNode;
}

/** One of a set of points: a title and a sentence or two. Sits in a FeatureGrid. */
export default function FeatureCard({ title, icon, children }: FeatureCardProps) {
  return (
    <div className={styles.card}>
      {icon && (
        <div className={styles.iconTile}>
          <Icon name={icon} className={styles.icon} />
        </div>
      )}
      <h3 className={styles.title}>{title}</h3>
      <p className={styles.text}>{children}</p>
    </div>
  );
}

/** Lays FeatureCards out in as many equal columns as fit. */
export function FeatureGrid({ children }: { children: ReactNode }) {
  return <div className={styles.grid}>{children}</div>;
}

import styles from '@/styles/ui/TagList.module.css';

/** Short names in pills: skills, languages, a project's stack. */
export default function TagList({ items }: { items: readonly string[] }) {
  return (
    <ul className={styles.list}>
      {items.map((item) => (
        <li key={item} className={styles.tag}>
          {item}
        </li>
      ))}
    </ul>
  );
}

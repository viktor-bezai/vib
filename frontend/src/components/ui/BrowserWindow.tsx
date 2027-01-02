import Image from 'next/image';
import type { ProjectScreenProps } from '@/components/ui/ProjectScreen';
import styles from '@/styles/ui/BrowserWindow.module.css';

/** A real screen of a live project, in a browser frame with its address. */
export default function BrowserWindow({ project, sizes, preload = false }: ProjectScreenProps) {
  const { src, width, height } = project.screenshot;
  return (
    <div className={styles.window}>
      <div className={styles.bar}>
        <span className={styles.dot} />
        <span className={styles.dot} />
        <span className={styles.dot} />
        <span className={styles.address}>{new URL(project.url).host}</span>
      </div>
      <Image
        src={src}
        alt={`The ${project.name} site`}
        width={width}
        height={height}
        sizes={sizes}
        preload={preload}
        className={styles.screen}
      />
    </div>
  );
}

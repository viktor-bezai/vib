import Image from 'next/image';
import type { HomeWindow, Project } from '@/constants/projects';
import styles from '@/styles/ui/BrowserWindow.module.css';

interface BrowserWindowProps {
  project: Project;
  screenshot: HomeWindow['screenshot'];
  /** How wide the picture is shown, so a phone does not load the desktop file. */
  sizes: string;
  /** Only for a window on the first screen. */
  preload?: boolean;
}

/** A real screen of a live project, in a browser frame with its address. */
export default function BrowserWindow({
  project,
  screenshot,
  sizes,
  preload = false,
}: BrowserWindowProps) {
  const { src, width, height } = screenshot;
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

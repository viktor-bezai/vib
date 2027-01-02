import Image from 'next/image';
import type { ProjectScreenProps } from '@/components/ui/ProjectScreen';
import styles from '@/styles/ui/PhoneFrame.module.css';

/** A real screen of a project made for phones, in a phone. */
export default function PhoneFrame({ project, sizes, preload = false }: ProjectScreenProps) {
  const { src, width, height } = project.screenshot;
  return (
    <div className={styles.phone}>
      <Image
        src={src}
        alt={`The ${project.name} site on a phone`}
        width={width}
        height={height}
        sizes={sizes}
        preload={preload}
        className={styles.screen}
      />
    </div>
  );
}

import type { ButtonHTMLAttributes } from 'react';
import styles from '@/styles/ui/ButtonLink.module.css';

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  /** One primary per view, shared with ButtonLink. */
  variant?: 'primary' | 'secondary';
}

/** A button that acts on the page. It looks the same as ButtonLink, which goes somewhere. */
export default function Button({ variant = 'primary', ...props }: ButtonProps) {
  return <button type='button' {...props} className={`${styles.button} ${styles[variant]}`} />;
}

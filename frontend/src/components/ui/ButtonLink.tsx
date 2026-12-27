import type { ReactNode } from 'react';
import Link from 'next/link';
import Icon, { type IconName } from '@/components/ui/Icon';
import styles from '@/styles/ui/ButtonLink.module.css';

interface ButtonLinkProps {
  href: string;
  /** One primary per view: it is the action we most want a visitor to take. */
  variant?: 'primary' | 'secondary';
  icon?: IconName;
  newTab?: boolean;
  children: ReactNode;
}

/** A link that looks like a button: a page of ours, another site, a file or an email address. */
export default function ButtonLink({
  href,
  variant = 'primary',
  icon,
  newTab = false,
  children,
}: ButtonLinkProps) {
  const className = `${styles.button} ${styles[variant]}`;
  const content = (
    <>
      {icon && <Icon name={icon} className={styles.icon} />}
      {children}
    </>
  );

  if (href.startsWith('/')) {
    return (
      <Link href={href} className={className}>
        {content}
      </Link>
    );
  }
  return (
    <a
      href={href}
      className={className}
      {...(newTab && { target: '_blank', rel: 'noopener noreferrer' })}
    >
      {content}
    </a>
  );
}

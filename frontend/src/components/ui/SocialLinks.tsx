import Icon, { type IconName } from '@/components/ui/Icon';
import { CONTACT, SOCIAL_LINKS } from '@/constants/site';
import styles from '@/styles/ui/SocialLinks.module.css';

const CHANNELS = {
  linkedin: { label: 'LinkedIn', href: SOCIAL_LINKS.linkedin, icon: 'linkedin', newTab: true },
  github: { label: 'GitHub', href: SOCIAL_LINKS.github, icon: 'github', newTab: true },
  email: { label: 'Email', href: `mailto:${CONTACT.email}`, icon: 'mailSolid', newTab: false },
  phone: { label: 'Phone', href: `tel:${CONTACT.phone}`, icon: 'phone', newTab: false },
} satisfies Record<string, { label: string; href: string; icon: IconName; newTab: boolean }>;

export type Channel = keyof typeof CHANNELS;

/** Round icon links to the given ways to reach Viktor, in the order given. */
export default function SocialLinks({ channels }: { channels: Channel[] }) {
  return (
    <div className={styles.links}>
      {channels.map((channel) => {
        const { label, href, icon, newTab } = CHANNELS[channel];
        return (
          <a
            key={channel}
            href={href}
            className={styles.link}
            aria-label={label}
            {...(newTab && { target: '_blank', rel: 'noopener noreferrer' })}
          >
            <Icon name={icon} className={styles.icon} />
          </a>
        );
      })}
    </div>
  );
}

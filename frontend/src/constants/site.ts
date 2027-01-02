/**
 * Single source of truth for the public site identity.
 *
 * Every canonical URL, OG tag and sitemap entry must build on these. Moving the
 * domain should mean changing SITE_URL here and nothing else.
 */
export const SITE_URL = 'https://viktorbezai.com';
export const SITE_HOST = 'viktorbezai.com';
export const SITE_NAME = 'Viktor Bezai';
export const SITE_ROLE = 'Software Developer';
/** What Viktor does, in one line. The home page's h1. */
export const SITE_HEADLINE = 'I build websites and web apps, and keep them running';
export const SITE_LOCATION = 'London, Ontario, Canada';
export const SITE_DESCRIPTION = `${SITE_ROLE} in ${SITE_LOCATION}. ${SITE_HEADLINE}. Builder of EnvolPrep, Anna-Egypt and SelfieLegend.`;

/** Profiles Google can use to tie this person to the same entity elsewhere. */
export const SOCIAL_LINKS = {
  linkedin: 'https://www.linkedin.com/in/viktor-bezai/',
  github: 'https://github.com/viktor-bezai',
} as const;

/** Ways to reach Viktor directly, already public on the site. */
export const CONTACT = {
  email: 'viktorbezai@gmail.com',
  phone: '+12269739711',
} as const;

/** The line above the contact links. */
export const CONTACT_INVITE =
  'Have a question about my work, or an idea you want to talk over? Write to me.';

/** Absolute URL for a site-relative path. The trailing slash on "/" is dropped so canonicals never vary by a slash. */
export const absoluteUrl = (path: string): string => `${SITE_URL}${path === '/' ? '' : path}`;

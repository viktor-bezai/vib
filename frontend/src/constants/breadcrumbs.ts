import type { Project } from '@/constants/projects';

/** One step of the way to a page. */
export interface Crumb {
  name: string;
  path: string;
}

/**
 * The way to each page, from the home page down to the page itself.
 *
 * The breadcrumbs on the page and the ones search engines read both come from here.
 */
const HOME_TRAIL: Crumb[] = [{ name: 'Home', path: '/' }];

export const ABOUT_TRAIL: Crumb[] = [...HOME_TRAIL, { name: 'About', path: '/about' }];

export const PROJECTS_TRAIL: Crumb[] = [...HOME_TRAIL, { name: 'Projects', path: '/projects' }];

export const projectTrail = (project: Project): Crumb[] => [
  ...PROJECTS_TRAIL,
  { name: project.name, path: `/projects/${project.slug}` },
];

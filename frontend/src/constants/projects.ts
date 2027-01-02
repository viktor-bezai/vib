/**
 * The projects linked from this site.
 *
 * This is the only place they are described. The nav, the home page windows, the
 * /projects pages, the sitemap and the structured data all read from here, so a
 * project can never be listed in one place and missing from another.
 *
 * The home page windows and the phone nav are laid out for three. A fourth needs
 * its own place in Home.module.css and Header.module.css.
 */
export interface Project {
  /** URL segment under /projects. */
  slug: string;
  name: string;
  /** The live site. Used for the outbound link and for Person.sameAs. */
  url: string;
  /** The project's own icon, square. Shown small, next to the name in the nav. */
  icon: string;
  /** One line, used next to the name in cards. */
  tagline: string;
  /** What people use the site on. Decides the frame around its screenshot. */
  device: 'computer' | 'phone';
  /** A real screen of the live site. On a computer, without the site's own header. */
  screenshot: { src: string; width: number; height: number };
  /** What a visitor can do there, in plain words. Used under the home page screenshots. */
  pitch: string;
  /** One sentence, used for the card body and the page meta description. */
  summary: string;
  /** Body copy for the project page, one string per paragraph. */
  body: string[];
  highlights: string[];
  stack: string[];
}

export const PROJECTS: Project[] = [
  {
    slug: 'envolprep',
    name: 'EnvolPrep',
    url: 'https://envolprep.com/',
    icon: '/projects/icons/envolprep.png',
    tagline: 'Free CELPIP practice with AI feedback',
    device: 'computer',
    screenshot: { src: '/projects/envolprep.jpg', width: 1752, height: 957 },
    pitch:
      'Free practice for the CELPIP English test. Writing and speaking feedback is free up to a daily limit.',
    summary:
      'A free platform for practising the four CELPIP skills, with AI feedback on writing and speaking answers.',
    body: [
      'EnvolPrep started as a tool I built for myself while preparing for the CELPIP test. The official practice material is good for reading and listening, but it does not tell you what was wrong with a writing or speaking answer. That gap is the whole reason the site exists.',
      'It covers all four skills. Reading and listening are scored automatically. Writing and speaking answers go to an AI evaluator that returns feedback against the criteria the real test uses, so the response says what to change rather than just giving a number.',
      'Practice is free. AI feedback has a free daily limit, and optional passes add more reviews for people who want them.',
      'EnvolPrep is not affiliated with Paragon Testing Enterprises, and CELPIP is their registered trademark. The practice material is CELPIP-inspired, written to match the format of the real exam.',
    ],
    highlights: [
      'Reading, listening, writing and speaking practice in one place',
      'AI feedback on writing and speaking, mapped to the exam criteria',
      'Audio transcription so spoken answers can be evaluated',
      'Free practice, with optional passes for more AI reviews',
    ],
    stack: [
      'Django',
      'Django REST Framework',
      'PostgreSQL',
      'Celery',
      'Redis',
      'Next.js',
      'TypeScript',
      'MUI',
      'OpenAI',
      'Whisper',
      'Stripe',
      'Docker',
      'GitHub Actions',
      'Nginx',
    ],
  },
  {
    slug: 'anna-egypt',
    name: 'Anna-Egypt',
    url: 'https://anna-egypt.com/',
    icon: '/projects/icons/anna-egypt.png',
    tagline: 'Guided tours across Egypt',
    device: 'computer',
    screenshot: { src: '/projects/anna-egypt.jpg', width: 1725, height: 942 },
    pitch: 'Tours in Egypt with a local guide. Visitors pick a tour and write to her to book.',
    summary:
      'A booking site for individual and group excursions in Hurghada, Sharm el-Sheikh, Cairo and Luxor.',
    body: [
      'Anna-Egypt is a booking site for guided excursions in Egypt, covering Hurghada, Sharm el-Sheikh, Cairo and Luxor.',
      'The routes are put together by a guide who has lived in Egypt since 2014, so the tours are built on first-hand knowledge rather than resold from an operator. Both individual and group excursions can be booked.',
      'I built and run the site. The work is the same shape as the rest of my projects: a Django backend, a Next.js front end, and a deployment that one person can maintain.',
    ],
    highlights: [
      'Individual and group excursions',
      'Hurghada, Sharm el-Sheikh, Cairo and Luxor',
      'Routes designed by a guide living in Egypt since 2014',
    ],
    stack: ['Django', 'PostgreSQL', 'Next.js', 'TypeScript', 'Docker'],
  },
  {
    slug: 'selfielegend',
    name: 'SelfieLegend',
    url: 'https://selfielegend.com/',
    icon: '/projects/icons/selfielegend.png',
    tagline: 'Who are you in a parallel reality?',
    device: 'phone',
    screenshot: { src: '/projects/selfielegend.jpg', width: 780, height: 1600 },
    pitch:
      'A selfie becomes a card about who you are in a 3D world. Made for phones, just for fun.',
    summary:
      'A phone app in the browser: take a selfie, pick one of 30 animated 3D worlds and get a card about who you are there today.',
    body: [
      'SelfieLegend turns a selfie into a card about who you are today in a parallel reality. You pick a 3D world, like a pirate ship, film noir or deep space, take a photo, and get a drawn portrait and a short story to share with friends. It is just for fun, and for adults only.',
      'It is made for phones first. Each world is animated 3D that runs right in the browser, with nothing to install. A world loads only when somebody opens it, so adding new ones does not slow down the first visit.',
      'AI writes the story and draws the portrait, and the page says which companies get the photo before anyone uploads it. Friends can see the picture on a shared card for 7 days, and the person who made the card can delete it sooner.',
    ],
    highlights: [
      '30 animated 3D worlds, made for a phone screen',
      'A portrait and a story drawn and written for each photo',
      'English, Ukrainian and Russian',
      'A share link that the maker of the card can delete',
    ],
    stack: [
      'Django',
      'Django REST Framework',
      'PostgreSQL',
      'Next.js',
      'React',
      'TypeScript',
      'three.js',
      'Claude',
      'OpenAI',
      'Docker',
    ],
  },
];

export const getProject = (slug: string): Project | undefined =>
  PROJECTS.find((project) => project.slug === slug);

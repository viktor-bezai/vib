/**
 * Viktor's career, skills, education and languages.
 *
 * The only place they are described. The About page and the Person schema both
 * read from here. Every line must match LinkedIn or work that can be shown.
 */

export interface Experience {
  title: string;
  company: string;
  period: string;
  location: string;
  highlights: string[];
}

export interface Education {
  degree: string;
  school: string;
  period: string;
}

/** One step of the short career story on the home page. */
export interface CareerStep {
  since: string;
  title: string;
  description: string;
}

/** Something people can count on when they work with Viktor. */
export interface Strength {
  title: string;
  description: string;
}

export const EXPERIENCES: Experience[] = [
  {
    title: 'Intermediate Software Developer',
    company: 'Bucketlist Rewards and Recognition',
    period: 'April 2025 - Present',
    location: 'Remote, Canada',
    highlights: [
      'Extended and maintained employee data sync with HR systems: Dayforce, Merge and Workday',
      'Built integrations that bring employee recognition into other workplace apps, with React, Node.js and webhooks',
      'Made busy pages faster, such as the activity feed, search and leaderboards, by improving slow database queries',
      'Built recognition features in Django, React and Angular, and scheduled reports with secure file delivery',
      "Added an AI agent that reviews the team's pull requests, and tuned it with feedback from developers",
      'Set up cloud infrastructure for new services with Terraform, AWS and Kubernetes',
    ],
  },
  {
    title: 'Software Developer (contract)',
    // Under NDA: the client is not named, only the kind of work.
    company: 'AI product platform',
    period: 'December 2025 - August 2026',
    location: 'Remote',
    highlights: [
      'Built AI image features in Python and Next.js with leading image models, such as Nano Banana (Gemini), GPT Image and Flux',
      'Built an internal tool for testing new AI models: set up a test, run it, stop it and export the results',
      'Added tracking for each step of image generation, so the team can see where a run failed',
      'Built features that place generated designs on product photos and 3D scenes, and scaled their workers on Google Kubernetes Engine (GKE)',
      'Set up the local stack with Docker Compose, so the whole platform runs on one machine',
    ],
  },
  {
    title: 'Software Developer',
    company: 'Peavey Industries LP',
    period: 'July 2023 - February 2025',
    location: 'London, Ontario',
    highlights: [
      'Built and deployed Django and React/Next.js applications on Azure Kubernetes Service and Azure Web Apps',
      'Built secure REST APIs with authentication, authorization and data validation',
      'Built AI automation with Azure AI Document Intelligence, Pandas and OpenAI, cutting manual processing time by 40%',
      'Integrated KIBO, Builder.io, Shopify, Facebook, Google APIs and Azure services',
      'Set up CI/CD pipelines with Azure DevOps, Jenkins and GitHub Actions',
      'Modernized legacy applications with design patterns',
    ],
  },
  {
    title: 'Python Developer',
    company: 'Andersen Lab',
    period: 'December 2020 - July 2023',
    location: 'Remote, Ukraine',
    highlights: [
      'Banking: a platform that runs destructive tests against other services (Django, DRF, Kubernetes, boto3), in a team of 8',
      'Training tracker for a team of 20: event-driven microservices with FastAPI, Kafka and Celery',
      'Achieved 94% test coverage following TDD principles',
      'Optimized SQL queries, reducing database response times by up to 30%',
      'Mentored junior developers and conducted technical interviews',
    ],
  },
  {
    title: 'Python Developer',
    company: 'AXAS',
    period: 'January 2020 - December 2020',
    location: 'On-site, Ukraine',
    highlights: [
      'Built backends for web and mobile apps with Django and FastAPI',
      'Built chat bots and data scrapers',
      'Led a team of 12, introduced Scrum and worked directly with clients',
    ],
  },
  {
    title: 'Python Developer (part-time contracts)',
    company: 'Freelance',
    period: 'August 2018 - December 2019',
    location: 'Remote',
    highlights: [
      'An online wallet for cryptocurrency and real money transfers (Django, PostgreSQL), in a team of 10',
      'Telegram and Discord bots with Aiogram',
      'Web scraping with Requests, BeautifulSoup and Scrapy',
    ],
  },
  {
    title: 'Project Manager',
    company: 'Ventservice and Master Technology',
    period: 'September 2011 - August 2018',
    location: 'Kyiv, Ukraine',
    highlights: [
      'Coordinated engineering, production and logistics teams',
      'Managed timelines, budgets and quality control',
      'Worked with internal and external stakeholders',
    ],
  },
];

/** EXPERIENCES told in five lines, for people who will not read a resume. Keep the two in step. */
export const CAREER_PATH: CareerStep[] = [
  {
    since: '2011',
    title: 'Project manager',
    description: 'Seven years of plans, budgets and deadlines.',
  },
  {
    since: '2018',
    title: 'First paid code',
    description:
      'Telegram bots, tools that collect data from websites, and an online wallet built in a team.',
  },
  {
    since: '2020',
    title: 'Bigger teams',
    description: 'I led a team of 12, then joined a banking project as a Python developer.',
  },
  {
    since: '2023',
    title: 'Web apps for retail',
    description:
      'I connected online store systems and automated document work, cutting manual time by 40%.',
  },
  {
    since: 'Now',
    title: 'Full-stack developer',
    description: 'A full-time developer job, plus live sites I build and run myself.',
  },
];

export const SKILLS: Record<string, string[]> = {
  Languages: ['Python', 'TypeScript', 'JavaScript', 'SQL', 'HTML5', 'CSS3'],
  Backend: [
    'Django',
    'Django REST Framework',
    'FastAPI',
    'Pydantic',
    'SQLAlchemy',
    'Celery',
    'Node.js',
  ],
  Frontend: [
    'React',
    'Next.js',
    'Angular',
    'MUI',
    'Tailwind CSS',
    'Redux',
    'Zustand',
    'TanStack Query',
    'i18next',
  ],
  'Data & Messaging': [
    'PostgreSQL',
    'MySQL',
    'Redis',
    'MongoDB',
    'Kafka',
    'RabbitMQ',
    'Elasticsearch',
    'Firestore',
    'Pandas',
  ],
  AI: [
    'OpenAI API',
    'Claude API (Anthropic)',
    'Google Gemini',
    'Nano Banana',
    'GPT Image',
    'Flux',
    'fal.ai',
    'Modal',
    'LangGraph',
    'LangSmith',
    'MCP',
    'Whisper speech-to-text',
    'Azure AI Document Intelligence',
    'ElevenLabs',
  ],
  'Cloud & DevOps': [
    'Docker',
    'Kubernetes',
    'GKE',
    'Helm',
    'Terraform',
    'Azure',
    'AWS',
    'DigitalOcean',
    'Nginx',
    'Cloudflare',
    'GitHub Actions',
    'Jenkins',
    'Linux',
  ],
  'Testing & Quality': [
    'Pytest',
    'unittest',
    'Vitest',
    'Testing Library',
    'Ruff',
    'ESLint',
    'Sentry',
  ],
  Integrations: [
    'Stripe',
    'Shopify',
    'KIBO',
    'Builder.io',
    'Google APIs',
    'Google OAuth',
    'Telegram bots',
    'Dayforce',
    'Merge',
    'Workday',
  ],
  Practices: [
    'TDD',
    'SOLID',
    'Clean Architecture',
    'Design patterns',
    'Code review',
    'Mentoring',
    'Scrum',
  ],
};

/** Each one rests on EXPERIENCES or on a site Viktor runs. Keep them in step. */
export const STRENGTHS: Strength[] = [
  {
    title: 'Results you can measure',
    description:
      '94% of the code covered by tests, database responses up to 30% faster, and 40% less manual work. These are results from my past jobs.',
  },
  {
    title: 'Systems that work together',
    description:
      'I connect online stores, payments and outside services, such as Shopify, Stripe, Google and Azure, so data moves without manual work.',
  },
  {
    title: 'Reliable AI features',
    description:
      'I build AI features for text, voice, documents, images and video, and use MCP to connect AI to other tools. I check what the AI returns before it is used, and set limits so costs stay under control.',
  },
  {
    title: 'Safe releases',
    description:
      'On my own sites, a new version goes live only after its tests pass. The site stays online during the update, and a failed release goes back on its own.',
  },
  {
    title: 'Security and care after launch',
    description:
      'I build secure APIs with protected logins, keep passwords and keys out of the code, and update libraries every week on the sites I run.',
  },
  {
    title: 'Clear plans and plain words',
    description:
      'I led a team of 12, mentored developers and managed projects for seven years. I explain what is done, what comes next and what it takes.',
  },
];

export const EDUCATION: Education[] = [
  {
    degree: "Master's degree, Electromechanical Engineering",
    school: "National Technical University of Ukraine 'Kyiv Polytechnic Institute'",
    period: '2009 - 2011',
  },
  {
    degree: "Bachelor's degree, Instrumentation Technology",
    school: "National Technical University of Ukraine 'Kyiv Polytechnic Institute'",
    period: '2005 - 2009',
  },
];

/** BCP 47 codes, so the Person schema can state them too. */
export const SPOKEN_LANGUAGES = [
  { name: 'English', code: 'en' },
  { name: 'Ukrainian', code: 'uk' },
  { name: 'Russian', code: 'ru' },
  { name: 'French', code: 'fr' },
] as const;

/** The year Viktor started writing code professionally (part-time contracts). */
export const CODING_SINCE = 2018;

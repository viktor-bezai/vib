import Link from 'next/link';
import PageLayout from '@/components/PageLayout';
import SEOHead from '@/components/SEOHead';
import ProjectScreen from '@/components/ui/ProjectScreen';
import { PROJECTS } from '@/constants/projects';
import { SITE_NAME } from '@/constants/site';
import { projectsPageSchema } from '@/utils/structuredData';
import styles from '@/styles/Projects.module.css';

const DESCRIPTION = `Sites built and run by ${SITE_NAME}: ${PROJECTS.map(({ name }) => name).join(', ')}.`;

export default function Projects() {
  return (
    <>
      <SEOHead
        title={`Projects - ${SITE_NAME}`}
        description={DESCRIPTION}
        structuredData={projectsPageSchema()}
      />
      <PageLayout>
        <header className={styles.header}>
          <nav className={styles.breadcrumb} aria-label='Breadcrumb'>
            <Link href='/'>Home</Link>
            <span className={styles.breadcrumbSep}>/</span>
            <span>Projects</span>
          </nav>
          <h1 className={styles.title}>Projects</h1>
          <p className={styles.intro}>
            Products I built. All of them are live, and I run them myself.
          </p>
        </header>

        <div className={styles.list}>
          {PROJECTS.map((project, index) => (
            <Link key={project.slug} href={`/projects/${project.slug}`} className={styles.card}>
              <div>
                <h2 className={styles.cardTitle}>{project.name}</h2>
                <p className={styles.cardTagline}>{project.tagline}</p>
                <p className={styles.cardSummary}>{project.summary}</p>
              </div>
              {/* Hidden so a screen reader does not say the project's name twice. */}
              <div className={styles.cardScreen} data-device={project.device} aria-hidden='true'>
                <ProjectScreen
                  project={project}
                  sizes='(max-width: 768px) 82vw, 420px'
                  preload={index === 0}
                />
              </div>
            </Link>
          ))}
        </div>
      </PageLayout>
    </>
  );
}

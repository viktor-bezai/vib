import Link from 'next/link';
import PageLayout from '@/components/PageLayout';
import SEOHead from '@/components/SEOHead';
import { PROJECTS } from '@/constants/projects';
import { SITE_NAME } from '@/constants/site';
import { projectsPageSchema } from '@/utils/structuredData';
import styles from '@/styles/Projects.module.css';

export default function Projects() {
  return (
    <>
      <SEOHead
        title={`Projects - ${SITE_NAME}`}
        description='Sites built and run by Viktor Bezai: EnvolPrep, free CELPIP practice with AI feedback, Anna-Egypt, guided tours across Egypt, and SelfieLegend, a selfie card in a 3D world.'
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
            Three products I built. All of them are live, and I run them myself.
          </p>
        </header>

        <div className={styles.list}>
          {PROJECTS.map((project) => (
            <Link key={project.slug} href={`/projects/${project.slug}`} className={styles.card}>
              <h2 className={styles.cardTitle}>{project.name}</h2>
              <p className={styles.cardTagline}>{project.tagline}</p>
              <p className={styles.cardSummary}>{project.summary}</p>
            </Link>
          ))}
        </div>
      </PageLayout>
    </>
  );
}

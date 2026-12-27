import Link from 'next/link';
import PageLayout from '@/components/PageLayout';
import SEOHead from '@/components/SEOHead';
import ButtonLink from '@/components/ui/ButtonLink';
import ButtonRow from '@/components/ui/ButtonRow';
import FeatureCard, { FeatureGrid } from '@/components/ui/FeatureCard';
import Icon, { type IconName } from '@/components/ui/Icon';
import SectionTitle from '@/components/ui/SectionTitle';
import SocialLinks from '@/components/ui/SocialLinks';
import { PROJECTS } from '@/constants/projects';
import { CONTACT, SITE_DESCRIPTION, SITE_NAME, SITE_ROLE } from '@/constants/site';
import styles from '@/styles/Home.module.css';
import { getDirectApiUrl } from '@/utils/api';
import { homePageSchema } from '@/utils/structuredData';

/** Keyed by slug so the card art stays with the page and the copy stays in constants. */
const PROJECT_ICONS: Record<string, IconName> = {
  envolprep: 'book',
  'anna-egypt': 'mapPin',
};

interface LinkCardProps {
  href: string;
  icon: IconName;
  title: string;
  text: string;
}

function LinkCard({ href, icon, title, text }: LinkCardProps) {
  return (
    <Link href={href} className={styles.linkCard}>
      <div className={styles.linkIcon}>
        <Icon name={icon} />
      </div>
      <div className={styles.linkContent}>
        <h3>{title}</h3>
        <p>{text}</p>
      </div>
      <Icon name='chevronRight' className={styles.linkArrow} />
    </Link>
  );
}

export default function Home() {
  return (
    <>
      <SEOHead
        title={`${SITE_NAME} - ${SITE_ROLE}`}
        description={SITE_DESCRIPTION}
        structuredData={homePageSchema()}
      />
      <PageLayout>
        <section className={styles.hero}>
          <div className={styles.heroContent}>
            <p className={styles.greeting}>{"Hello, I'm"}</p>
            <h1 className={styles.name}>{SITE_NAME}</h1>
            <p className={styles.tagline}>{SITE_ROLE}</p>
            <p className={styles.description}>
              Building scalable web applications with modern technologies. Specializing in Python,
              Django, React, and cloud infrastructure.
            </p>
            <ButtonRow>
              <ButtonLink
                href={getDirectApiUrl(`/api/v1/accounts/resume/${CONTACT.email}/download/`)}
                icon='document'
              >
                Download Resume
              </ButtonLink>
              <ButtonLink href='/about' variant='secondary'>
                Learn More
              </ButtonLink>
            </ButtonRow>
          </div>

          <div className={styles.heroVisual}>
            <div className={styles.codeWindow}>
              <div className={styles.codeHeader}>
                <span className={styles.dot} />
                <span className={styles.dot} />
                <span className={styles.dot} />
              </div>
              <pre className={styles.code}>
                {`class SoftwareDeveloper:
    def __init__(self):
        self.name = "Viktor Bezai"
        self.role = "Software Developer"
        self.location = "London, ON"
        
    def skills(self):
        return {
            "backend": ["Django", "FastAPI", "Node.js", "Express"],
            "frontend": ["React", "Next.js", "Angular"],
            "database": ["PostgreSQL", "Redis"],
            "cloud": ["AWS", "Azure", "Docker", "K8S"]
        }`}
              </pre>
            </div>
          </div>
        </section>

        <section className={styles.section}>
          <SectionTitle title='My Experience' />
          <FeatureGrid>
            <FeatureCard icon='code' title='Full-Stack Development'>
              End-to-end web application development with modern frameworks and best practices
            </FeatureCard>
            <FeatureCard icon='cloud' title='Cloud Solutions'>
              Scalable cloud infrastructure on AWS and Azure with CI/CD pipelines
            </FeatureCard>
            <FeatureCard icon='layout' title='API Development'>
              RESTful APIs and microservices with high performance and reliability
            </FeatureCard>
          </FeatureGrid>
        </section>

        <section className={`${styles.section} ${styles.band}`}>
          <SectionTitle title='Explore More' />
          <div className={styles.linkGrid}>
            <LinkCard
              href='/about'
              icon='user'
              title='About Me'
              text='Learn about my journey and experience'
            />
            {PROJECTS.map((project) => (
              <LinkCard
                key={project.slug}
                href={`/projects/${project.slug}`}
                icon={PROJECT_ICONS[project.slug]}
                title={`${project.name} - ${project.tagline}`}
                text={project.summary}
              />
            ))}
          </div>
        </section>

        <section className={styles.section}>
          <SectionTitle title="Let's Connect" />
          <p className={styles.contactText}>
            {"I'm always interested in new opportunities and collaborations"}
          </p>
          <SocialLinks channels={['linkedin', 'github', 'email']} />
        </section>
      </PageLayout>
    </>
  );
}

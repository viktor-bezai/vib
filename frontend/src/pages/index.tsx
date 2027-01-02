import Link from 'next/link';
import PageLayout from '@/components/PageLayout';
import SEOHead from '@/components/SEOHead';
import BrowserWindow from '@/components/ui/BrowserWindow';
import ButtonLink from '@/components/ui/ButtonLink';
import ButtonRow from '@/components/ui/ButtonRow';
import SectionTitle from '@/components/ui/SectionTitle';
import SocialLinks from '@/components/ui/SocialLinks';
import { CAREER_PATH, CODING_SINCE } from '@/constants/profile';
import { FEATURED_PROJECTS } from '@/constants/projects';
import {
  CONTACT,
  CONTACT_INVITE,
  SITE_DESCRIPTION,
  SITE_HEADLINE,
  SITE_LOCATION,
  SITE_NAME,
  SITE_ROLE,
} from '@/constants/site';
import styles from '@/styles/Home.module.css';
import { homePageSchema } from '@/utils/structuredData';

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
          <div className={styles.intro}>
            <p
              className={styles.who}
            >{`${SITE_NAME}, ${SITE_ROLE.toLowerCase()} in ${SITE_LOCATION}`}</p>
            <h1 className={styles.headline}>{SITE_HEADLINE}</h1>
            <p className={styles.description}>
              Writing code since {CODING_SINCE}: for banking, for retail, and for live sites I run
              myself. You work directly with me, from the first idea to launch and after.
            </p>
            <ButtonRow align='start'>
              <ButtonLink href={`mailto:${CONTACT.email}`} icon='mail'>
                Send an email
              </ButtonLink>
              <ButtonLink href='/projects' variant='secondary'>
                See my projects
              </ButtonLink>
            </ButtonRow>
          </div>

          <div className={styles.proof}>
            {/* The captions below are the real links; these only make the pictures clickable. */}
            <div className={styles.windows} aria-hidden='true'>
              {FEATURED_PROJECTS.map((project) => (
                <Link key={project.slug} href={`/projects/${project.slug}`} tabIndex={-1}>
                  <BrowserWindow
                    project={project}
                    screenshot={project.homeWindow.screenshot}
                    sizes='(max-width: 768px) 82vw, 500px'
                    preload
                  />
                </Link>
              ))}
            </div>
            <div className={styles.captions}>
              {FEATURED_PROJECTS.map((project) => (
                <Link
                  key={project.slug}
                  href={`/projects/${project.slug}`}
                  className={styles.caption}
                >
                  <h2>{project.name}</h2>
                  <p>{project.homeWindow.pitch}</p>
                </Link>
              ))}
            </div>
          </div>
        </section>

        <section className={styles.path}>
          <SectionTitle
            title='How I got here'
            intro='I learned this work step by step, in real teams and on real products.'
            align='start'
          />
          <ol className={styles.steps}>
            {CAREER_PATH.map((step) => (
              <li key={step.since} className={styles.step}>
                <span className={styles.since}>{step.since}</span>
                <h3>{step.title}</h3>
                <p>{step.description}</p>
              </li>
            ))}
          </ol>
          <Link href='/about' className={styles.textLink}>
            See my work history
          </Link>
        </section>

        <section className={styles.contact}>
          <SectionTitle title='Get in touch' intro={CONTACT_INVITE} align='start' />
          <div className={styles.contactLinks}>
            <ButtonLink href={`mailto:${CONTACT.email}`} icon='mail'>
              Send an email
            </ButtonLink>
            <SocialLinks channels={['linkedin', 'github']} />
          </div>
        </section>
      </PageLayout>
    </>
  );
}

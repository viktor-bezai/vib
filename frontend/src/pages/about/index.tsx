import Image from 'next/image';
import PageLayout from '@/components/PageLayout';
import SEOHead from '@/components/SEOHead';
import Breadcrumbs from '@/components/ui/Breadcrumbs';
import ButtonLink from '@/components/ui/ButtonLink';
import SocialLinks from '@/components/ui/SocialLinks';
import { ABOUT_TRAIL } from '@/constants/breadcrumbs';
import {
  CODING_SINCE,
  EDUCATION,
  EXPERIENCES,
  PRODUCTION_PRACTICES,
  SKILLS,
  SPOKEN_LANGUAGES,
} from '@/constants/profile';
import { CONTACT, CONTACT_INVITE, SITE_LOCATION, SITE_NAME } from '@/constants/site';
import styles from '@/styles/About.module.css';
import { getDirectApiUrl } from '@/utils/api';
import { aboutPageSchema } from '@/utils/structuredData';

export default function AboutPage() {
  return (
    <>
      <SEOHead
        title={`About ${SITE_NAME}`}
        description={`Full-stack software developer in ${SITE_LOCATION}. Writing code professionally since ${CODING_SINCE}: banking, retail, and live sites I build and run myself.`}
        ogType='profile'
        structuredData={aboutPageSchema()}
      />
      <PageLayout>
        <Breadcrumbs trail={ABOUT_TRAIL} />

        <section className={styles.hero}>
          <Image
            src='/viktor-bezai.jpg'
            alt={SITE_NAME}
            className={styles.photo}
            width={120}
            height={120}
            priority
          />
          <div className={styles.who}>
            <h1 className={styles.name}>{SITE_NAME}</h1>
            <p className={styles.role}>Full-stack software developer in {SITE_LOCATION}</p>
          </div>
          <p className={styles.summary}>
            I build complete web products, from the database to the screen, and I run them after
            launch. I have been writing code since {CODING_SINCE}: bots and web scrapers first, then
            banking and retail systems. Before software, I spent seven years as a project manager,
            so I plan the work, keep an eye on dates and budget, and explain things in plain words.
          </p>
          <div className={styles.actions}>
            <ButtonLink href={`mailto:${CONTACT.email}`} icon='mail'>
              Send an email
            </ButtonLink>
            <ButtonLink
              href={getDirectApiUrl('/api/v1/accounts/resume/download/')}
              variant='secondary'
              icon='document'
            >
              Download resume
            </ButtonLink>
          </div>
        </section>

        <div className={styles.columns}>
          <section>
            <h2 className={styles.title}>Work</h2>
            {EXPERIENCES.map((experience) => (
              <article key={`${experience.company} ${experience.period}`} className={styles.job}>
                <div className={styles.jobHeader}>
                  <div>
                    <h3 className={styles.jobTitle}>{experience.title}</h3>
                    <p className={styles.company}>{experience.company}</p>
                  </div>
                  <p className={styles.when}>
                    <span>{experience.period}</span> <span>{experience.location}</span>
                  </p>
                </div>
                <ul className={styles.highlights}>
                  {experience.highlights.map((highlight) => (
                    <li key={highlight}>{highlight}</li>
                  ))}
                </ul>
              </article>
            ))}
          </section>

          <div className={styles.side}>
            <section>
              <h2 className={styles.title}>Skills</h2>
              <dl>
                {Object.entries(SKILLS).map(([category, items]) => (
                  <div key={category} className={styles.fact}>
                    <dt>{category}</dt>
                    <dd>{items.join(', ')}</dd>
                  </div>
                ))}
              </dl>
            </section>
            <section>
              <h2 className={styles.title}>Education</h2>
              <dl>
                {EDUCATION.map((item) => (
                  <div key={item.degree} className={styles.fact}>
                    <dt>{item.degree}</dt>
                    <dd>
                      {item.school}, {item.period}
                    </dd>
                  </div>
                ))}
              </dl>
            </section>
            <section>
              <h2 className={styles.title}>Languages I speak</h2>
              <p className={styles.fact}>
                {SPOKEN_LANGUAGES.map((language) => language.name).join(', ')}
              </p>
            </section>
          </div>
        </div>

        <section className={styles.band}>
          <h2 className={styles.title}>How I run my own sites</h2>
          <dl className={styles.practices}>
            {PRODUCTION_PRACTICES.map((practice) => (
              <div key={practice.title}>
                <dt>{practice.title}</dt>
                <dd>{practice.description}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section className={styles.contact}>
          <div>
            <h2 className={styles.title}>Get in touch</h2>
            <p>{CONTACT_INVITE}</p>
          </div>
          <SocialLinks channels={['email', 'linkedin', 'github', 'phone']} />
        </section>
      </PageLayout>
    </>
  );
}

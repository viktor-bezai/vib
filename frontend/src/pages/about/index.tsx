import Image from 'next/image';
import Link from 'next/link';
import PageLayout from '@/components/PageLayout';
import SEOHead from '@/components/SEOHead';
import ButtonLink from '@/components/ui/ButtonLink';
import ButtonRow from '@/components/ui/ButtonRow';
import FeatureCard, { FeatureGrid } from '@/components/ui/FeatureCard';
import Icon from '@/components/ui/Icon';
import SectionTitle from '@/components/ui/SectionTitle';
import SocialLinks from '@/components/ui/SocialLinks';
import TagList from '@/components/ui/TagList';
import {
  CODING_SINCE,
  EDUCATION,
  EXPERIENCES,
  PRODUCTION_PRACTICES,
  SKILLS,
  SPOKEN_LANGUAGES,
} from '@/constants/profile';
import { CONTACT, CONTACT_INVITE, SITE_LOCATION, SITE_NAME, SOCIAL_LINKS } from '@/constants/site';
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
        <nav className={styles.navigation} aria-label='Back'>
          <Link href='/' className={styles.backLink}>
            <Icon name='chevronLeft' className={styles.smallIcon} />
            Back to Home
          </Link>
        </nav>

        <section className={styles.hero}>
          <div className={styles.heroCard}>
            <div className={styles.profile}>
              <div className={styles.photoRing}>
                <Image
                  src='/viktor-bezai.jpg'
                  alt={SITE_NAME}
                  className={styles.photo}
                  width={120}
                  height={120}
                  priority
                />
              </div>
              <div>
                <h1 className={styles.name}>{SITE_NAME}</h1>
                <p className={styles.role}>Full-Stack Software Developer</p>
                <p className={styles.location}>
                  <Icon name='mapPin' className={styles.smallIcon} />
                  London, ON, Canada
                </p>
              </div>
            </div>

            <div className={styles.summary}>
              <p>
                I build complete web products, from the database to the screen, and I run them after
                launch. I started with bots and web scrapers, then worked on banking and retail
                systems. I also build and run live sites myself.
              </p>
              <p>
                Before software, I spent seven years as a project manager. So I plan the work, keep
                an eye on dates and budget, and explain things in plain words.
              </p>
            </div>

            <div className={styles.resume}>
              <ButtonLink
                href={getDirectApiUrl('/api/v1/accounts/resume/download/')}
                variant='secondary'
                icon='document'
              >
                Download resume
              </ButtonLink>
            </div>

            <div className={styles.stats}>
              <div className={styles.statCard}>
                <h3>{CODING_SINCE}</h3>
                <p>Writing Code Since</p>
              </div>
              <div className={styles.statCard}>
                <h3>20+</h3>
                <p>Projects Delivered</p>
              </div>
              <div className={styles.statCard}>
                <h3>TDD</h3>
                <p>Every Change Ships With Tests</p>
              </div>
            </div>
          </div>
        </section>

        <section className={styles.section}>
          <SectionTitle title='Professional Journey' underlined />
          <div className={styles.timeline}>
            {EXPERIENCES.map((experience) => (
              <div
                key={`${experience.company} ${experience.period}`}
                className={styles.timelineItem}
              >
                <div className={styles.timelineMarker} />
                <div className={styles.jobCard}>
                  <div className={styles.jobHeader}>
                    <div>
                      <h3 className={styles.jobTitle}>{experience.title}</h3>
                      <h4 className={styles.company}>{experience.company}</h4>
                    </div>
                    <div className={styles.jobMeta}>
                      <p className={styles.period}>{experience.period}</p>
                      <p className={styles.jobLocation}>{experience.location}</p>
                    </div>
                  </div>
                  <ul className={styles.highlights}>
                    {experience.highlights.map((highlight) => (
                      <li key={highlight}>{highlight}</li>
                    ))}
                  </ul>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className={styles.band}>
          <SectionTitle title='Technical Expertise' underlined />
          <div className={styles.groups}>
            {Object.entries(SKILLS).map(([category, items]) => (
              <div key={category} className={styles.group}>
                <h3 className={styles.groupTitle}>{category}</h3>
                <TagList items={items} />
              </div>
            ))}
          </div>
        </section>

        <section className={styles.section}>
          <SectionTitle
            title='How I Run Production'
            intro='My own sites run on these, built and maintained by me alone.'
            underlined
          />
          <FeatureGrid>
            {PRODUCTION_PRACTICES.map((practice) => (
              <FeatureCard key={practice.title} title={practice.title}>
                {practice.description}
              </FeatureCard>
            ))}
          </FeatureGrid>
        </section>

        <section className={styles.band}>
          <SectionTitle title='Education and Languages' underlined />
          <div className={styles.groups}>
            {EDUCATION.map((item) => (
              <div key={item.degree} className={styles.group}>
                <h3 className={styles.groupTitle}>{item.degree}</h3>
                <p>{item.school}</p>
                <p className={styles.period}>{item.period}</p>
              </div>
            ))}
            <div className={styles.group}>
              <h3 className={styles.groupTitle}>Languages I Speak</h3>
              <TagList items={SPOKEN_LANGUAGES.map((language) => language.name)} />
            </div>
          </div>
        </section>

        <section className={styles.section}>
          <SectionTitle title='Core Competencies' underlined />
          <FeatureGrid>
            <FeatureCard icon='lightbulb' title='Problem Solving'>
              Strong analytical skills with a track record of solving complex technical challenges
            </FeatureCard>
            <FeatureCard icon='team' title='Team Collaboration'>
              Excellent team player with experience mentoring juniors and leading technical
              initiatives
            </FeatureCard>
            <FeatureCard icon='bolt' title='Performance Focus'>
              Dedicated to optimizing applications for speed, scalability, and reliability
            </FeatureCard>
          </FeatureGrid>
        </section>

        <section className={styles.contact}>
          <SectionTitle title='Get in touch' underlined />
          <p className={styles.contactText}>{CONTACT_INVITE}</p>
          <div className={styles.contactButtons}>
            <ButtonRow>
              <ButtonLink href={`mailto:${CONTACT.email}`} icon='mail'>
                Send an email
              </ButtonLink>
              <ButtonLink href={SOCIAL_LINKS.linkedin} variant='secondary' icon='linkedin' newTab>
                Connect on LinkedIn
              </ButtonLink>
            </ButtonRow>
          </div>
          <SocialLinks channels={['github', 'phone']} />
        </section>
      </PageLayout>
    </>
  );
}

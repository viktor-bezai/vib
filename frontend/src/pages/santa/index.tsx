import SantaWindow from '@/components/santa/SantaWindow';
import SEOHead from '@/components/SEOHead';
import { SANTA_PAGE } from '@/constants/santa';

/** A Christmas joke for people who get the link. Not in the menu, the sitemap or Google. */
export default function Santa() {
  return (
    <>
      <SEOHead
        title={SANTA_PAGE.title}
        description={SANTA_PAGE.description}
        ogImage={SANTA_PAGE.previewImage}
        robots='noindex, nofollow'
      />
      <SantaWindow />
    </>
  );
}

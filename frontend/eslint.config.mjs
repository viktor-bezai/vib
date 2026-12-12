import { createRequire } from 'node:module';

import { defineConfig, globalIgnores } from 'eslint/config';
import nextVitals from 'eslint-config-next/core-web-vitals';
import nextTs from 'eslint-config-next/typescript';

// eslint-plugin-react's 'detect' crashes on ESLint 10 (vercel/next.js#89764), so read the version
// ourselves. Drop this once eslint-config-next supports ESLint 10.
const { version: reactVersion } = createRequire(import.meta.url)('react/package.json');

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  // On top of eslint-config-next's own ignores (.next, out, build, next-env.d.ts).
  globalIgnores(['public/**']),
  {
    settings: { react: { version: reactVersion } },
    rules: {
      // New in ESLint 10's recommended set. We do not extend that set, so they are named here.
      'no-unassigned-vars': 'error',
      'no-useless-assignment': 'error',
      'preserve-caught-error': 'error',
    },
  },
]);

export default eslintConfig;

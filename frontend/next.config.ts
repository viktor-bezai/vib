import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // A self-contained server for the prod image (Dockerfile.prod.simple). Dev is unaffected.
  output: 'standalone',
  typescript: {
    // Warning: Dangerously allow production builds to successfully complete even if
    // your project has type errors.
    ignoreBuildErrors: true,
  },
  async rewrites() {
    const backendUrl = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8200';
    console.log('Backend URL from env:', process.env.NEXT_PUBLIC_API_BASE_URL);
    console.log('Using backend URL:', backendUrl);

    // Ensure the URL has proper protocol
    let finalUrl = backendUrl;
    if (!backendUrl.startsWith('http://') && !backendUrl.startsWith('https://')) {
      finalUrl = 'http://localhost:8200';
      console.log('Invalid URL format, using default:', finalUrl);
    }

    return [
      {
        source: '/api/:path*',
        destination: `${finalUrl}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;

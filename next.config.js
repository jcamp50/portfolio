/** @type {import('next').NextConfig} */
const nextConfig = {
  poweredByHeader: false,
  // The site is plain files in public/. Next serves them, the APIs in app/api and the 404 page.
  rewrites: async () => ({ beforeFiles: [{ source: '/', destination: '/index.html' }, { source: '/stats', destination: '/stats/index.html' }] }),
  // Links to the old site's resume land on the new site. Temporary, so no browser remembers it for good.
  redirects: async () => [{ source: '/:file(Jordan_Campbell_Resume.*\\.pdf)', destination: '/', permanent: false }],
};

module.exports = nextConfig;

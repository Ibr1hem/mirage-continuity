const API_ORIGIN = process.env.MIRAGE_API_ORIGIN ?? "http://localhost:8000";

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  async rewrites() {
    // Same-origin proxy to the FastAPI backend - the operator console talks
    // to `/api/v1/...` on its own origin, Next.js forwards it to
    // MIRAGE_API_ORIGIN. Avoids needing CORS on the API for what is an
    // internal operator tool, not a public-facing client.
    return [{ source: "/api/:path*", destination: `${API_ORIGIN}/api/:path*` }];
  },
};

export default nextConfig;

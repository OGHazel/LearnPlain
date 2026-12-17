// Das Frontend ist der einzige Einstiegspunkt: /api und /audio gehen an Django. Der Aussprache-Dienst
// ist nur über /api/speech erreichbar (Login und Größenlimit im Backend). Alles auf einem Origin.
const BACKEND = process.env.BACKEND_URL || "http://localhost:8000";

/** @type {import('next').NextConfig} */
export default {
  output: "standalone",
  skipTrailingSlashRedirect: true,
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${BACKEND}/api/:path*` },
      { source: "/audio/:path*", destination: `${BACKEND}/audio/:path*` },
      // Django-Admin braucht den abschließenden Schrägstrich
      { source: "/admin", destination: `${BACKEND}/admin/` },
      { source: "/admin/:path+/", destination: `${BACKEND}/admin/:path+/` },
      { source: "/admin/:path*", destination: `${BACKEND}/admin/:path*` },
      { source: "/django-static/:path*", destination: `${BACKEND}/django-static/:path*` },
    ];
  },
};

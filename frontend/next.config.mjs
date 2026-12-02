// Das Frontend ist der einzige Einstiegspunkt: /api und /audio gehen an Django,
// /speech an den Aussprache-Dienst. So bleibt alles auf einem Origin (Cookies, Mikrofon).
const BACKEND = process.env.BACKEND_URL || "http://localhost:8000";
const SPEECH = process.env.SPEECH_URL || "http://localhost:8001";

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
      { source: "/speech/:path*", destination: `${SPEECH}/api/:path*` },
    ];
  },
};

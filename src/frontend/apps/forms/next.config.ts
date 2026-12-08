import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "export",
  reactStrictMode: false,
  // Framing headers of the dev server only (compose `frontend-dev`): `next build` exports
  // static files and ignores `headers`, where `conf/default.conf` (nginx) sets the same rules.
  // Respond pages (/f/*) are embeddable; everything else refuses to be framed.
  ...(process.env.NODE_ENV !== "production" && {
    async headers() {
      return [
        {
          source: "/f/:path*",
          headers: [
            { key: "Content-Security-Policy", value: "frame-ancestors *" },
            { key: "X-Robots-Tag", value: "noindex, nofollow" },
          ],
        },
        {
          source: "/((?!f/).*)",
          headers: [
            { key: "X-Frame-Options", value: "DENY" },
            {
              key: "Content-Security-Policy",
              value: "frame-ancestors 'none'",
            },
          ],
        },
      ];
    },
  }),
};

export default nextConfig;

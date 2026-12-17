import path from "node:path";
import type { NextConfig } from "next";

// Static export: every page fetches in the browser with the Cognito token, so the site is plain
// files that Amplify Hosting (or any static host) serves. `trailingSlash` writes /home/index.html.
const nextConfig: NextConfig = {
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
  turbopack: {
    // Lets the web import the contract fixtures in ../contracts/mocks (single source of truth).
    root: path.join(__dirname, ".."),
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;

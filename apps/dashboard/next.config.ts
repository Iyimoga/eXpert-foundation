import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Dashboard is currently a static client shell and can use Azure Static Web Apps Free.
  // Remove this only when server-rendered dashboard features are introduced.
  output: "export",
  // Keep production builds from replacing the manifest and chunks used by `next dev`.
  distDir: process.env.NODE_ENV === "development" ? ".next" : "next-build",
  images: { unoptimized: true },
};

export default nextConfig;

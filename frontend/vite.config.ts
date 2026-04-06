import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      // workbox-build has a Node 20.17 incompatibility; disable SW generation
      // until Node is upgraded to >=22. Manifest + installability still work.
      selfDestroying: true,
      manifest: {
        name: "News Intelligence Dashboard",
        short_name: "NewsIntel",
        description: "Configurable news intelligence feed builder",
        theme_color: "#0c0c0d",
        background_color: "#0c0c0d",
        display: "standalone",
        icons: [
          {
            src: "/icon-192.png",
            sizes: "192x192",
            type: "image/png",
          },
          {
            src: "/icon-512.png",
            sizes: "512x512",
            type: "image/png",
          },
        ],
      },
    }),
  ],
  server: {
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});

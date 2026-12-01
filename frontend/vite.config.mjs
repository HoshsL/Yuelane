import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const repositoryRoot = fileURLToPath(new URL("..", import.meta.url));
const apiProxy = {
  "/api": {
    target: process.env.YUELANE_API_PROXY_TARGET || "http://127.0.0.1:8000",
    changeOrigin: true,
  },
};

export default defineConfig({
  plugins: [react()],
  server: {
    fs: { allow: [repositoryRoot] },
    proxy: apiProxy,
  },
  preview: { proxy: apiProxy },
});

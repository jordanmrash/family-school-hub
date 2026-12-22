import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { defineConfig, type Plugin } from "vite";

// Local viewing only: serves the git-ignored data copy while developing.
// "apply: serve" keeps it out of every build, so real data can't be published with the site.
const preview: Plugin = {
  name: "local-preview-data",
  apply: "serve",
  configureServer(server) {
    for (const [path, name] of [["/__preview.json", "preview.json"], ["/__/firebase/init.json", "firebase.json"]])
      server.middlewares.use(path, (_req, res) => {
        const file = resolve(import.meta.dirname, "../fixtures", name);
        res.statusCode = existsSync(file) ? 200 : 404;
        res.setHeader("Content-Type", "application/json");
        res.end(existsSync(file) ? readFileSync(file) : "{}");
      });
  },
};

export default defineConfig({ plugins: [react(), tailwindcss(), preview] });

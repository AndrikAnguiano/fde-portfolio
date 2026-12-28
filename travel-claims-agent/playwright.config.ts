import { defineConfig } from "@playwright/test";

// Separate ports and database, so tests leave the working queue alone.
export default defineConfig({
  testDir: "e2e",
  use: { baseURL: "http://localhost:5199" },
  webServer: [
    {
      command:
        "uv run -m backend.store && uv run uvicorn backend.main:app --port 8099",
      env: { CLAIMS_DB: "e2e.db" },
      url: "http://127.0.0.1:8099/api/reviewers",
    },
    {
      command: "npx vite dashboard --port 5199 --strictPort",
      env: { API_URL: "http://127.0.0.1:8099" },
      url: "http://localhost:5199",
    },
  ],
});

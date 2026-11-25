import { defineConfig, devices } from "@playwright/test";

const python =
  process.env.PYTHON ||
  (process.env.CI ? "python" : process.platform === "win32" ? "..\\.venv\\Scripts\\python.exe" : "python3");
const pythonCommand = `"${python}"`;
const reuseExistingServer = !process.env.CI;

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  use: {
    baseURL: "http://127.0.0.1:5173",
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      command: `${pythonCommand} manage.py migrate --noinput && ${pythonCommand} manage.py runserver 127.0.0.1:8000`,
      cwd: "../backend",
      url: "http://127.0.0.1:8000/api/v1/auth/csrf/",
      reuseExistingServer,
      env: {
        AUTOBAHN_USE_NVX: "0",
        DJANGO_DEBUG: "1",
        DJANGO_ALLOWED_HOSTS: "localhost,127.0.0.1",
      },
    },
    {
      command: "npm run dev -- --host 127.0.0.1 --port 5173",
      url: "http://127.0.0.1:5173",
      reuseExistingServer,
    },
  ],
});

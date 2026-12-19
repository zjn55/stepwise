import { defineConfig, devices } from "@playwright/test";

/**
 * Playwright 配置（B 维护，选择器由 A 提供 data-testid）。
 * 用法：cd frontend && npx playwright test
 * 当前联调用例见 cloudstep.spec.ts，需独立测试库与 AI_MODE=fake。历史 fixme 骨架不计入通过数。
 */
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:5173",
    trace: "on-first-retry",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: {
    command: "npm run dev",
    url: "http://localhost:5173",
    reuseExistingServer: true,
    timeout: 60_000,
  },
});
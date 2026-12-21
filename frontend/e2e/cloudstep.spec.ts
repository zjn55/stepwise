import { test, expect } from "@playwright/test";

// Run with VITE_USE_MOCK=false against a disposable backend with AI_MODE=fake.
test.beforeEach(async ({ page }) => {
  const base = process.env.E2E_BASE_URL ?? "http://localhost:5173";
  const response = await page.request.get(base + "/healthz");
  expect((await response.json()).aiMode).toBe("fake");
});

test("云阶：从访客规划到账号合并、登录续学", async ({ page }) => {
  const id = (name: string) => page.getByTestId(name);
  const shot = async (name: string) => {
    if (process.env.CLOUD_SHOTS)
      await page.screenshot({ path: process.env.CLOUD_SHOTS + "/" + name + ".png", fullPage: true });
  };
  const checkWidth = async () =>
    expect(await page.evaluate(() => document.body.scrollWidth <= innerWidth)).toBe(true);
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await expect(page.locator(".suggestions")).toBeVisible();
  await shot("new");
  const goal = "学 Linux";
  await id("user-input").fill(goal);
  const request = page.waitForRequest((r) => r.url().endsWith("/api/projects") && r.method() === "POST");
  await id("submit-job").click();
  expect((await request).postDataJSON()).toEqual({ userInput: goal });
  await expect(id("skill-tree-graph")).toBeVisible();
  await shot("tree");
  await page.locator(".skill-card").filter({ hasText: "Linux 文件权限管理" }).first().click();
  await expect(id("lesson-resource")).toBeVisible();
  await expect(id("learning-card").locator("strong").filter({ hasText: "所有者" })).toHaveCount(1);
  await shot("lesson");
  await page.locator(".pager-tab").nth(1).click();
  await expect(id("lesson-resource")).toBeVisible();
  await page.locator(".pager-tab").nth(2).click();
  const confirm = () => page.getByRole("button", { name: "确认答案" }).click();
  const next = () => page.getByRole("button", { name: /下一题/ }).click();
  await page.locator(".option").nth(0).click();
  await confirm();
  await expect(page.locator(".feedback-wrong")).toBeVisible();
  await page.locator(".option").nth(1).click();
  await confirm();
  await next();
  for (const n of [0, 1, 3]) await page.locator(".option").nth(n).click();
  await confirm();
  await next();
  await page.locator(".quiz-blank").fill("-l");
  await confirm();
  await expect(page.locator(".course-progress-row strong")).toHaveText("33%");
  await expect(page.getByText(/解锁成就.*第一级台阶/)).toBeVisible();
  await shot("earned");
  await page.locator(".rail .brand").click();
  await expect(page.locator(".point")).toHaveCount(3);
  await expect(page.locator(".point.done")).toHaveCount(1);
  await expect(page.locator(".hiker")).toHaveAttribute("data-stage", "2");
  await expect(page.locator(".hiker")).toHaveClass(/walking/);
  await expect(page.locator(".percent b")).toHaveText("33%");
  await page.locator(".point.lock").click();
  await expect(page.locator(".lock-tip")).toBeVisible();
  await page.locator(".lock-tip").click();
  await page.locator(".toggle").click();
  await expect(page.locator(".point.now")).toBeHidden();
  await page.locator(".toggle").click();
  await id("login-entry").click();
  await id("auth-tab-register").click();
  const username = "云阶_" + Date.now();
  const password = "Local-" + Date.now();
  await id("auth-username").fill(username);
  await id("auth-password").fill(password);
  await id("auth-submit").click();
  await expect(page.locator(".point.now")).toBeVisible();
  await page.reload();
  await expect(page.locator(".point.now")).toBeVisible();
  await expect(page.locator(".hello")).toContainText(username);
  await shot("home");
  for (const width of [1024, 820, 390, 360]) {
    await page.setViewportSize({ width, height: 844 });
    await checkWidth();
    if (width === 390) await shot("phone");
  }
  await page.getByLabel("打开导航").click();
  await page.getByText("我的路径", { exact: true }).click();
  await expect(page.locator(".path-card-cover")).toContainText("Linux 运维实习生");
  await checkWidth();
  await page.getByLabel("打开导航").click();
  await page.locator(".navbtn").filter({ hasText: "学习记录" }).click();
  await expect(id("history-list")).toContainText("Linux 文件权限管理");
  await expect(id("badge-first_unit")).toContainText("已达成");
  await expect(id("badge-units_3")).toContainText("1 / 3");
  await shot("badges-mobile");
  await page.getByRole("button", { name: "技能成就" }).click();
  await expect(id("badge-skills_3")).toContainText("0 / 3");
  await page.getByRole("button", { name: "学习足迹" }).click();
  await expect(id("badge-first_project")).toContainText("已达成");
  await page.getByRole("button", { name: "单元成就" }).click();
  await page.setViewportSize({ width: 1440, height: 950 });
  await shot("badges");
  if (process.env.CLOUD_SHOTS)
    await page
      .locator(".achievements-section")
      .screenshot({ path: process.env.CLOUD_SHOTS + "/collection.png" });

  // 每个学习路径有自己的复习入口与复习题，侧栏不再提供全局混合复习
  await expect(page.locator("aside.rail")).not.toContainText("复习巩固");
  await page.locator(".navbtn").filter({ hasText: "我的路径" }).click();
  await expect(page.locator(".path-card-actions a").filter({ hasText: "复习" }).first()).toBeVisible();
  await page.locator(".path-card-actions a").filter({ hasText: "复习" }).first().click();
  await expect(page).toHaveURL(/\/paths\/[^/]+\/review$/);
  await expect(page.locator(".page-head")).toContainText("Linux 运维实习生");
  await expect(page.locator(".review-card")).toBeVisible();
  for (let qi = 0; qi < 3; qi++) {
    const card = page.locator(".review-card");
    if ((await card.locator(".quiz-blank").count()) > 0) {
      await card.locator(".quiz-blank").fill("-l");
    } else if (await card.locator(".quiz-progress").getByText("多选", { exact: true }).isVisible()) {
      for (const n of [0, 1, 3]) await card.locator(".option").nth(n).click();
    } else {
      await card.locator(".option").nth(1).click();
    }
    if (qi < 2) await card.getByRole("button", { name: /下一题/ }).click();
    else await card.getByRole("button", { name: "提交答案" }).click();
  }
  await expect(page.locator(".review-result")).toBeVisible();
  await expect(page.locator(".review-result")).toContainText("本次复习完成");
  await expect(page.getByRole("status").filter({ hasText: "复习满分" })).toBeVisible();
  await shot("review-result");

  await page.setViewportSize({ width: 360, height: 844 });
  await checkWidth();
  await page.getByLabel("打开导航").click();
  await page.locator(".signout").click();
  await expect(page.locator(".suggestions")).toBeVisible();
  await expect(id("continue-last")).toHaveCount(0);
  await page.locator('.mobile a[href="/login"]').click();
  await checkWidth();
  await id("auth-username").fill(username);
  await id("auth-password").fill(password);
  await id("auth-submit").click();
  await page.locator(".point.now").click();
  await expect(page.locator(".unit-item.active")).toContainText("第 2 级");
  await expect(id("learning-card")).toBeVisible();
  await checkWidth();
  await shot("phone-lesson");
  expect(errors).toEqual([]);
});

test("单段输入、附件与模板按 v1.3 提交", async ({ page }) => {
  await page.goto("/?new=1");
  const input = page.getByTestId("user-input");
  const submit = page.getByTestId("submit-job");
  await expect(input).toBeFocused();
  await expect(page.locator("textarea")).toHaveCount(1);
  await input.fill("   ");
  await submit.click();
  await expect(page.getByRole("alert")).toContainText("请写下");
  await input.fill("学".repeat(4001));
  await submit.click();
  await expect(page.getByRole("alert")).toContainText("4000");
  await page.getByRole("button", { name: "填入示例" }).click();
  await expect(input).toHaveValue(/React/);
  const file = page.locator('input[type="file"]');
  await file.setInputFiles({ name: "bad.exe", mimeType: "text/plain", buffer: Buffer.from("test") });
  await expect(page.getByRole("alert")).toContainText("仅支持");
  await file.setInputFiles({
    name: "notes.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("Linux 文件权限"),
  });
  const templateId = (await page.getByLabel("预设计划").selectOption({ index: 1 }))[0];
  await input.fill("");
  const upload = page.waitForResponse((r) => r.url().endsWith("/api/files"));
  const project = page.waitForRequest((r) => r.url().endsWith("/api/projects") && r.method() === "POST");
  await submit.click();
  const { fileId } = await (await upload).json();
  expect(fileId).toBeTruthy();
  expect((await project).postDataJSON()).toEqual({ templateId, fileIds: [fileId] });
  await expect(page.getByTestId("skill-tree-graph")).toBeVisible();
});

test("生成失败时保留描述并允许重试", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator(".suggestions")).toBeVisible();
  await page.route(
    "**/api/projects",
    (route) =>
      route.fulfill({
        status: 422,
        json: { error: { code: "AI_FORMAT_INVALID", message: "请重试" } },
      }),
    { times: 1 },
  );
  const input = page.getByTestId("user-input");
  await input.fill("我想学 Linux");
  await input.press("Enter");
  await expect(page.getByRole("alert")).toContainText("请重试");
  await expect(input).toHaveValue("我想学 Linux");
  await page.getByTestId("submit-job").click();
  await expect(page.getByTestId("skill-tree-graph")).toBeVisible();
});

test("登山者按五级进度上山，登顶后刷新保持位置", async ({ page }) => {
  let done = 0;
  await page.addInitScript(() =>
    localStorage.setItem(
      "stepwise.learningHistory",
      JSON.stringify([{ projectId: "p", courseId: "hike", visitedAt: Date.now() }]),
    ),
  );
  await page.route("**/api/projects", (route) =>
    route.fulfill({ json: [{ id: "p", jobTitle: "登山练习" }] }),
  );
  await page.route("**/api/courses/hike", (route) =>
    route.fulfill({
      json: {
        id: "hike",
        projectId: "p",
        skillName: "概率论",
        units: Array.from({ length: 5 }, (_, i) => ({
          unitId: String(i),
          order: i + 1,
          title: "条件概率与乘法公式",
          status: i < done ? "completed" : "not_started",
        })),
        progress: {
          completedUnits: done,
          totalUnits: 5,
          percent: done * 20,
          currentUnitId: done === 5 ? null : String(done),
        },
      },
    }),
  );
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const width of [390, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    let previous = Infinity;
    for (done = 0; done <= 5; done++) {
      await page.goto("/");
      await expect(page.locator(".point")).toHaveCount(5);
      const hiker = page.locator(".hiker");
      await expect(hiker).toHaveAttribute("data-stage", done === 5 ? "summit" : String(done + 1));
      const box = (await hiker.boundingBox())!;
      expect(box.y + box.height).toBeLessThan(previous);
      previous = box.y + box.height;
      expect(await hiker.evaluate((el) => el.getAnimations().length)).toBe(0);
      if (process.env.CLOUD_SHOTS)
        await page
          .locator(".hero")
          .screenshot({ path: process.env.CLOUD_SHOTS + "/trail-" + width + "-" + done + ".png" });
    }
    done = 5;
    await page.reload();
    await expect(page.getByRole("img", { name: "登山者已登顶" })).toBeVisible();
    await page.locator(".toggle").click();
    await expect(page.locator(".hiker")).toBeHidden();
  }

  await page.emulateMedia({ reducedMotion: "no-preference" });
  done = 4;
  await page.goto("/");
  await expect(page.locator(".hiker")).toHaveAttribute("data-stage", "5");
  done = 5;
  await page.reload();
  await expect(page.locator(".hiker.celebrate")).toBeVisible();
  await page.reload();
  await expect(page.locator(".point.done")).toHaveCount(5);
  await expect(page.locator(".hiker")).toHaveClass("hiker");
});

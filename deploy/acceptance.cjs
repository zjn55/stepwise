// 在启动了前端和离线模式后端的本机运行。只使用新建的浏览器上下文。
const path = require("node:path");
const fs = require("node:fs");
const { createRequire } = require("node:module");
const { chromium, expect } = createRequire(path.resolve(__dirname, "../frontend/package.json"))("@playwright/test");

async function main() {
  const url = process.env.E2E_BASE_URL || "http://127.0.0.1:8080";
  const dir = process.argv[2] || "test-results";
  fs.mkdirSync(dir, { recursive: true });
  const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || "chrome" });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
    const health = await page.request.get(url + "/healthz");
    expect((await health.json()).aiMode).toBe("fake");
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    page.on("response", r => {
      if (r.url().includes("/api/") && r.status() >= 400) errors.push(String(r.status()));
    });
    const id = name => page.getByTestId(name);
    const click = name => page.getByRole("button", { name, exact: true }).click();
    const shot = name => page.screenshot({ path: path.join(dir, name + ".png"), fullPage: true });
    await page.goto(url);
    await id("job-title-input").fill("Linux 运维实习生");
    await click("填一段示例");
    await id("submit-job").click();
    await expect(id("skill-card").first()).toContainText("Linux 文件权限管理");
    await shot("01-tree");
    await id("start-course").first().click();
    const units = id("unit-item");
    await expect(units).toHaveCount(3);
    await expect(units.nth(1).getByRole("button")).toBeDisabled();
    console.log("PASS A | 岗位 → 技能树 → 3 个单元，第二级锁定");
    await units.first().getByRole("button").click();
    const title = await page.locator("h1").innerText();
    await id("quiz-submit").click();
    await expect(id("quiz-score")).toHaveText("0");
    await expect(page.getByText("踏下一级")).toHaveCount(0);
    await shot("02-retry");
    console.log("PASS B1 | 空卷 0 分，未出现推进按钮");
    await click("再考一次");
    await page.getByRole("radio").nth(1).check();
    for (const idx of [3, 0, 1]) await page.getByRole("checkbox").nth(idx).check();
    await page.getByPlaceholder("填答案").fill(" -l ");
    await id("quiz-submit").click();
    await expect(id("quiz-score")).toHaveText("100");
    await expect(page.getByText("踏下一级")).toBeDisabled();
    for (let i = 0; i < 2; i++) {
      const read = page.locator("article").nth(i).getByRole("button");
      await read.click();
      await expect(read).toHaveText("已读完");
    }
    await click("踏下一级");
    await expect(page.getByText("踏上去了，下一级已解锁。")).toBeVisible();
    await shot("03-pass");
    console.log("PASS B2 | 重考 100 分，未读时不能推进，确认两张卡后解锁");
    await page.goto(url);
    await id("continue-last").click();
    await page.reload();
    await expect(units.first()).toContainText("最好成绩 100");
    await expect(units.nth(1).getByRole("button")).toBeEnabled();
    await expect(units.nth(2).getByRole("button")).toBeDisabled();
    await expect(page.getByText(/33%/)).toBeVisible();
    await shot("04-resume");
    await units.first().getByRole("button").click();
    await expect(page.locator("h1")).toHaveText(title);
    await expect(page.getByText("已读完")).toHaveCount(2);
    expect(errors).toEqual([]);
    console.log("PASS B3 | 首页续学并刷新，33%，最高 100，已读状态恢复，第三单元锁定");
  } finally {
    await browser.close();
  }
}
main().catch(err => { console.error(err); process.exitCode = 1; });

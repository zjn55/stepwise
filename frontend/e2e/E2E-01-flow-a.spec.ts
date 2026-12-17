import { expect, test } from "@playwright/test";

/**
 * E2E-01 流程 A：填岗位 → 生成技能树 → 点技能 → 生成单元目录
 * 期望：技能树出现 ≥2 个分类、≥3 个技能；单元列表 ≥2 项。
 *
 * 已有选择器（A 已提供）：job-title-input / job-jd-input / submit-job /
 *   skill-card / start-course / unit-item
 * 待 A 补：技能树分类与技能数量断言用选择器（建议 data-testid="tree-category"）。
 */
test.fixme("E2E-01 流程 A：岗位 → 技能树 → 单元目录", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("job-title-input").fill("Linux 运维实习生");
  await page
    .getByTestId("job-jd-input")
    .fill("负责 Linux 服务器日常维护、基础故障排查与 Shell 脚本自动化，需要熟悉文件权限与进程管理。");
  await page.getByTestId("submit-job").click();

  // 等待技能树页出现：分类 ≥2、技能卡片 ≥3（分类选择器待 A 补）
  await expect(page.getByTestId("skill-card").first()).toBeVisible();
  expect(await page.getByTestId("skill-card").count()).toBeGreaterThanOrEqual(3);

  // 点第一个技能的「进入课程」
  await page.getByTestId("skill-card").first().getByTestId("start-course").click();

  // 单元列表 ≥2 项
  await expect(page.getByTestId("unit-item").first()).toBeVisible({
    timeout: 60_000,
  });
  expect(await page.getByTestId("unit-item").count()).toBeGreaterThanOrEqual(2);
});
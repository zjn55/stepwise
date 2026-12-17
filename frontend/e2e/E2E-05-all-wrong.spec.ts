import { expect, test } from "@playwright/test";

/**
 * E2E-05 边界：全错答案
 * 期望：得分 0，不通过（passed=false），允许重试；未通过前不允许完成单元。
 *
 * 已有选择器（A 已提供）：quiz-submit / quiz-score
 * 待 A 补：不通过提示、"再考一次"按钮、单元完成按钮（建议 quiz-fail / quiz-retry / unit-complete）。
 */
test.fixme("E2E-05 边界：全错答案得 0 分且可重考", async ({ page }) => {
  // 前置：进入单元页并完成 lesson / example
  // 1. 故意选错每个选项 / 填空乱填
  // 2. 交卷
  await page.getByTestId("quiz-submit").click();
  await expect(page.getByTestId("quiz-score")).toHaveText("0");
  // 3. 断言显示「没过，回原文再看一遍」类提示（待 A 补 quiz-fail）
  // 4. 点「再考一次」后回到可作答状态（待 A 补 quiz-retry）
  // 5. 断言此时不存在可点击的「踏下一级」/完成按钮
});
import { expect, test } from "@playwright/test";

/**
 * E2E-02 流程 B：进入单元 → 完成讲解/示例 → 答题 → 查看得分
 * 期望：得分正确、单元状态变完成、游标前进到下一单元。
 *
 * 已有选择器（A 已提供）：quiz-submit / quiz-score / unit-item
 * 待 A 补：组件卡片、组件确认按钮、选项 radio/checkbox、填空输入框、踏下一级按钮
 *   （建议 component-card / component-complete / quiz-option / quiz-blank / unit-advance）。
 */
test.fixme("E2E-02 流程 B：学习 → 答题 → 得分 → 单元完成", async ({
  page,
}) => {
  // 前置：已通过 E2E-01 或继续学习入口进入单元页
  await page.getByTestId("unit-item").first().getByRole("button").click();

  // 1. 依次完成 lesson / example 组件（待 A 补 data-testid="component-complete"）
  // for (const btn of await page.getByTestId("component-complete").all()) {
  //   await btn.click();
  // }

  // 2. 作答：按题面选择选项 / 填写答案（待 A 补 quiz-option / quiz-blank）
  // await page.getByTestId("quiz-option").first().check();

  // 3. 交卷并断言得分
  await page.getByTestId("quiz-submit").click();
  await expect(page.getByTestId("quiz-score")).toBeVisible();
  const score = Number(await page.getByTestId("quiz-score").textContent());
  expect(score).toBeGreaterThanOrEqual(80);

  // 4. 踏下一级（待 A 补 unit-advance），回目录断言第一项状态为完成、游标前移
  // await page.getByTestId("unit-advance").click();
  // await expect(page.getByTestId("unit-item").first()).toContainText("已完成");
});
import { expect, test } from "@playwright/test";

/**
 * E2E-04 异常：后端返回 AI_FORMAT_INVALID（422，retryable=true）
 * 期望：页面出现可重试提示，不白屏、不写入脏数据（再查库/再刷新不应出现半成品项目）。
 *
 * 实现建议：用 page.route 拦截 POST /api/projects 返回 422 错误体，模拟 AI 两次校验失败。
 * 待 A 补：错误提示节点选择器（建议 data-testid="error-banner"）与重试按钮（retry-submit）。
 */
test.fixme("E2E-04 异常：AI_FORMAT_INVALID 显示可重试提示", async ({ page }) => {
  await page.route("**/api/projects", async (route) => {
    if (route.request().method() !== "POST") return route.fallback();
    await route.fulfill({
      status: 422,
      contentType: "application/json",
      body: JSON.stringify({
        error: {
          code: "AI_FORMAT_INVALID",
          message: "AI 返回内容未通过校验，可重试",
          details: { retryable: true, errors: ["[T5] 两个技能名称存在包含关系"] },
        },
      }),
    });
  });

  await page.goto("/");
  await page.getByTestId("job-title-input").fill("Linux 运维实习生");
  await page.getByTestId("job-jd-input").fill("负责服务器日常维护。");
  await page.getByTestId("submit-job").click();

  // 断言出现错误提示（待 A 补 data-testid="error-banner"），页面没有跳转/白屏
  // await expect(page.getByTestId("error-banner")).toContainText("可重试");
  await expect(page.getByTestId("submit-job")).toBeEnabled(); // 可再次提交重试
});
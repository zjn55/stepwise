import { expect, test } from "@playwright/test";

/**
 * E2E-06 响应式：375px 视口
 * 期望：首页 / 技能树页 / 单元列表页 三个主要页面无横向滚动、按钮可点。
 * 已有选择器：submit-job / skill-card / start-course / unit-item
 */
test.use({ viewport: { width: 375, height: 812 } });

test.fixme("E2E-06 响应式：375px 下无横向滚动、按钮可点", async ({ page }) => {
  const noHorizontalScroll = async () => {
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    expect(overflow).toBeLessThanOrEqual(1);
  };

  // 首页
  await page.goto("/");
  await noHorizontalScroll();
  await expect(page.getByTestId("submit-job")).toBeVisible();

  // 技能树页（前置：已有项目；可由 localStorage 里的最近项目进入）
  // await page.goto("/projects/<id>/skill-tree");
  // await noHorizontalScroll();
  // await expect(page.getByTestId("start-course").first()).toBeVisible();

  // 单元列表页
  // await page.goto("/courses/<id>");
  // await noHorizontalScroll();
  // await expect(page.getByTestId("unit-item").first()).toBeVisible();
});
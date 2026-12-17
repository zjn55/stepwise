import { expect, test } from "@playwright/test";

/**
 * E2E-03 续学：同一 X-User-Id 重新打开（刷新 / 新开页面）
 * 期望：单元内容文本与首次完全一致；不重新生成（后端日志无新增 ai_call 可证）。
 *
 * 依赖：前端把 X-User-Id 持久化到 localStorage，重开页面仍是同一用户。
 * 待 A 补：后端访问日志抓取方式（或由 B 在联调时用后端日志肉眼/脚本核对）。
 */
test.fixme("E2E-03 续学：重开后内容一致、不重复生成", async ({
  page,
  context,
}) => {
  // 1. 首次进入某个单元，记录整页正文快照
  await page.goto("/");
  // ...走完 E2E-01 到单元页后：
  const firstText = await page.locator("main").innerText();

  // 2. 新开页面（同一浏览器上下文 = 同一 X-User-Id）
  const page2 = await context.newPage();
  await page2.goto(page.url());
  await expect(page2.locator("main")).toContainText(firstText.slice(0, 40));

  // 3. 逐字比对正文
  const secondText = await page2.locator("main").innerText();
  expect(secondText).toBe(firstText);

  // 4. 后端日志核对：这段时间不应出现新的 ai_call 行（手工/脚本检查，见 README 联调步骤）
});
import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import RichBody from "./RichBody";

test("多段粗体和链接各渲染一次，保留后续正文", () => {
  const html = renderToStaticMarkup(
    <RichBody text="**所有者**、**所属组**与[使用说明](https://example.com/)的权限。" />,
  );
  expect(html.match(/<strong>/g)).toHaveLength(2);
  expect(html).toContain("<strong>所有者</strong>、<strong>所属组</strong>");
  expect(html).toContain("使用说明</a>的权限。");
});

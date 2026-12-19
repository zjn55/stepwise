import React from "react";

/** 把后端返回的轻量 Markdown 正文渲染成页面内容（标题、列表、代码块、行内代码/加粗）。 */
export default function RichBody({ text }: { text: string }) {
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const blocks: React.ReactNode[] = [];
  let code: string[] | null = null;
  let list: { ordered: boolean; items: string[] } | null = null;

  const flushList = () => {
    if (!list) return;
    const items = list.items.map((it, i) => <li key={i}>{inline(it)}</li>);
    blocks.push(list.ordered ? <ol key={blocks.length}>{items}</ol> : <ul key={blocks.length}>{items}</ul>);
    list = null;
  };

  const pushLine = (content: string) => {
    if (content.startsWith("### ")) return <h4 key={blocks.length}>{inline(content.slice(4))}</h4>;
    if (content.startsWith("## ")) return <h3 key={blocks.length}>{inline(content.slice(3))}</h3>;
    if (content.startsWith("# ")) return <h2 key={blocks.length}>{inline(content.slice(2))}</h2>;
    return <p key={blocks.length}>{inline(content)}</p>;
  };

  for (const raw of lines) {
    const line = raw.trimEnd();
    if (line.trim().startsWith("```")) {
      if (code) {
        blocks.push(
          <pre key={blocks.length}>
            <code>{code.join("\n")}</code>
          </pre>,
        );
        code = null;
      } else {
        flushList();
        code = [];
      }
      continue;
    }
    if (code) {
      code.push(raw);
      continue;
    }
    const trimmed = line.trim();
    if (!trimmed) {
      flushList();
      continue;
    }
    const ulMatch = trimmed.match(/^[-*]\s+(.*)$/);
    if (ulMatch) {
      if (list && list.ordered) flushList();
      if (!list) list = { ordered: false, items: [] };
      list.items.push(ulMatch[1]);
      continue;
    }
    const olMatch = trimmed.match(/^\d+[.、)]\s+(.*)$/);
    if (olMatch) {
      if (list && !list.ordered) flushList();
      if (!list) list = { ordered: true, items: [] };
      list.items.push(olMatch[1]);
      continue;
    }
    flushList();
    blocks.push(pushLine(trimmed));
  }
  flushList();
  if (code) {
    blocks.push(
      <pre key={blocks.length}>
        <code>{code.join("\n")}</code>
      </pre>,
    );
  }
  return <div className="rich-body">{blocks}</div>;
}

/** 处理行内 `code` 和 **加粗**。 */
function inline(text: string): React.ReactNode[] {
  const parts: React.ReactNode[] = [];
  const regex = /(`[^`]+`|\*\*[^*]+\*\*)/g;
  let last = 0;
  let m: RegExpExecArray | null;
  let key = 0;
  while ((m = regex.exec(text)) !== null) {
    if (m.index > last) parts.push(text.slice(last, m.index));
    const token = m[0];
    if (token.startsWith("`")) {
      parts.push(<code key={key++}>{token.slice(1, -1)}</code>);
    } else {
      parts.push(<strong key={key++}>{token.slice(2, -2)}</strong>);
    }
    last = m.index + token.length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts;
}
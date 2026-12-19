import React, { useState } from "react";

/** 把 AI 返回的 Markdown 正文渲染成美化后的学习内容。 */
export default function RichBody({ text }: { text: string }) {
  const [copied, setCopied] = useState<number | null>(null);
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const blocks: React.ReactNode[] = [];
  let i = 0;
  let blockKey = 0;
  let codeKey = 0;
  const nextKey = () => `md-${blockKey++}`;

  const isBlockStart = (line: string, next?: string) => {
    const t = line.trim();
    if (!t) return true;
    if (/^```/.test(t)) return true;
    if (/^#{1,4}\s+/.test(t)) return true;
    if (/^([-*_])\1{2,}$/.test(t)) return true;
    if (t.startsWith(">")) return true;
    if (/^[-*+]\s+/.test(t) || /^\d+[.、)]\s+/.test(t)) return true;
    if (t.includes("|") && next && isTableSeparator(next)) return true;
    return false;
  };

  const copyCode = (index: number, code: string) => {
    navigator.clipboard
      ?.writeText(code)
      .then(() => {
        setCopied(index);
        window.setTimeout(() => setCopied((cur) => (cur === index ? null : cur)), 1600);
      })
      .catch(() => {});
  };

  while (i < lines.length) {
    const raw = lines[i];
    const trimmed = raw.trim();

    if (!trimmed) {
      i += 1;
      continue;
    }

    // 围栏代码块 ```语言
    if (trimmed.startsWith("```")) {
      const lang = trimmed.slice(3).trim();
      const codeLines: string[] = [];
      i += 1;
      while (i < lines.length && !lines[i].trim().startsWith("```")) {
        codeLines.push(lines[i]);
        i += 1;
      }
      if (i < lines.length) i += 1;
      const codeText = codeLines.join("\n");
      const index = codeKey++;
      blocks.push(
        <div className="code-block" key={nextKey()}>
          <div className="code-block-head">
            <span className="code-lang">{lang || "代码"}</span>
            <button type="button" className="code-copy" onClick={() => copyCode(index, codeText)}>
              {copied === index ? "已复制 ✓" : "复制代码"}
            </button>
          </div>
          <pre>
            <code>{codeText}</code>
          </pre>
        </div>,
      );
      continue;
    }

    // 标题
    const heading = trimmed.match(/^(#{1,4})\s+(.*)$/);
    if (heading) {
      const level = heading[1].length;
      const content = renderInline(heading[2]);
      if (level === 1) blocks.push(<h2 key={nextKey()}>{content}</h2>);
      else if (level === 2) blocks.push(<h3 key={nextKey()}>{content}</h3>);
      else if (level === 3) blocks.push(<h4 key={nextKey()}>{content}</h4>);
      else blocks.push(<h5 key={nextKey()}>{content}</h5>);
      i += 1;
      continue;
    }

    // 分隔线
    if (/^([-*_])\1{2,}$/.test(trimmed)) {
      blocks.push(<hr key={nextKey()} />);
      i += 1;
      continue;
    }

    // 引用 > ...
    if (trimmed.startsWith(">")) {
      const quoteLines: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith(">")) {
        quoteLines.push(lines[i].trim().replace(/^>\s?/, ""));
        i += 1;
      }
      blocks.push(
        <blockquote key={nextKey()}>
          {quoteLines.map((q, qi) => (
            <React.Fragment key={qi}>
              {qi > 0 && <br />}
              {renderInline(q)}
            </React.Fragment>
          ))}
        </blockquote>,
      );
      continue;
    }

    // 表格
    if (trimmed.includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1])) {
      const header = splitTableRow(trimmed);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length) {
        const row = lines[i].trim();
        if (!row || !row.includes("|")) break;
        rows.push(splitTableRow(row));
        i += 1;
      }
      blocks.push(
        <div className="md-table-wrap" key={nextKey()}>
          <table>
            <thead>
              <tr>
                {header.map((cell, ci) => (
                  <th key={ci}>{renderInline(cell)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, ri) => (
                <tr key={ri}>
                  {row.map((cell, ci) => (
                    <td key={ci}>{renderInline(cell)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      );
      continue;
    }

    // 无序 / 有序列表
    const ulMatch = trimmed.match(/^[-*+]\s+(.*)$/);
    const olMatch = trimmed.match(/^\d+[.、)]\s+(.*)$/);
    if (ulMatch || olMatch) {
      const ordered = Boolean(olMatch);
      const items: string[] = [];
      const itemRegex = ordered ? /^\d+[.、)]\s+(.*)$/ : /^[-*+]\s+(.*)$/;
      while (i < lines.length) {
        const m = lines[i].trim().match(itemRegex);
        if (!m) break;
        items.push(m[1]);
        i += 1;
      }
      const rendered = items.map((item, ii) => {
        const task = item.match(/^\[([ xX])\]\s+(.*)$/);
        if (task) {
          return (
            <li className="md-task-item" key={ii}>
              <span className={"md-check" + (task[1].toLowerCase() === "x" ? " on" : "")}>
                {task[1].toLowerCase() === "x" ? "✓" : ""}
              </span>
              {renderInline(task[2])}
            </li>
          );
        }
        return <li key={ii}>{renderInline(item)}</li>;
      });
      blocks.push(ordered ? <ol key={nextKey()}>{rendered}</ol> : <ul key={nextKey()}>{rendered}</ul>);
      continue;
    }

    // 普通段落（连续非空行合并，保留换行）
    const paragraphLines: string[] = [];
    while (i < lines.length) {
      const next = lines[i + 1];
      if (isBlockStart(lines[i], next)) break;
      paragraphLines.push(lines[i].trim());
      i += 1;
    }
    if (paragraphLines.length) {
      blocks.push(
        <p key={nextKey()}>
          {paragraphLines.map((line, li) => (
            <React.Fragment key={li}>
              {li > 0 && <br />}
              {renderInline(line)}
            </React.Fragment>
          ))}
        </p>,
      );
    } else {
      i += 1;
    }
  }

  return <div className="rich-body">{blocks}</div>;
}

function isTableSeparator(line: string): boolean {
  const t = line.trim();
  if (!t.includes("-")) return false;
  const cells = splitTableRow(t);
  return cells.length > 0 && cells.every((cell) => /^:?-{3,}:?$/.test(cell.trim()));
}

function splitTableRow(line: string): string[] {
  return line
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((cell) => cell.trim());
}

/** 行内 Markdown：行内代码、粗体、斜体、删除线、链接。 */
function renderInline(text: string): React.ReactNode[] {
  const parts: React.ReactNode[] = [];
  let last = 0;
  let key = 0;
  let m: RegExpExecArray | null;
  // 每次调用使用独立的局部正则：renderInline 会递归处理粗体/斜体/链接内部文本，
  // 共用同一个 /g 正则会互相重置 lastIndex，导致重复匹配同一片段并无限增长到 OOM。
  const inlineRe =
    /(`[^`\n]+`|\*\*\*[^*\n]+\*\*\*|\*\*[^*\n]+\*\*|~~[^~\n]+~~|\[[^\]\n]+\]\([^)\n]+\)|\*[^*\n]+\*|_[^_\n]+_)/g;
  while ((m = inlineRe.exec(text)) !== null) {
    if (m.index > last) parts.push(text.slice(last, m.index));
    const token = m[0];
    if (token.startsWith("`")) {
      parts.push(<code key={key++}>{token.slice(1, -1)}</code>);
    } else if (token.startsWith("***")) {
      parts.push(
        <strong key={key++}>
          <em>{token.slice(3, -3)}</em>
        </strong>,
      );
    } else if (token.startsWith("**")) {
      parts.push(<strong key={key++}>{renderInline(token.slice(2, -2))}</strong>);
    } else if (token.startsWith("~~")) {
      parts.push(<del key={key++}>{renderInline(token.slice(2, -2))}</del>);
    } else if (token.startsWith("[")) {
      const link = token.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
      if (link) {
        const safe = /^(https?:\/\/|mailto:|\/)/i.test(link[2].trim());
        parts.push(
          safe ? (
            <a key={key++} href={link[2].trim()} target="_blank" rel="noreferrer noopener">
              {renderInline(link[1])}
            </a>
          ) : (
            link[1]
          ),
        );
      } else {
        parts.push(token);
      }
    } else if (token.startsWith("*")) {
      parts.push(<em key={key++}>{renderInline(token.slice(1, -1))}</em>);
    } else {
      parts.push(<em key={key++}>{renderInline(token.slice(1, -1))}</em>);
    }
    last = m.index + token.length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts;
}
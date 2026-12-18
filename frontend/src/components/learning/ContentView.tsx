import type { Component } from "../../api/types";

function inlineCode(text: string) {
  return text.split(/(`[^`\n]+`)/).map((part, index) =>
    part.startsWith("`") && part.endsWith("`")
      ? <code key={index} className="lesson-inline-code">{part.slice(1, -1)}</code>
      : part,
  );
}

export function LearningContent({ body }: { body: string }) {
  const blocks = body.replace(/\r\n/g, "\n").split(/(^```[^\n]*\n[\s\S]*?^```[ \t]*(?:\n|$))/m).filter(Boolean);

  return (
    <div className="min-w-0 space-y-4 break-words text-[0.9375rem] leading-[1.85] text-ink/80">
      {blocks.map((block, index) => {
        if (block.startsWith("```")) {
          const lines = block.trimEnd().split("\n");
          return (
            <pre key={index} className="lesson-code">
              <code>{lines.slice(1, -1).join("\n")}</code>
            </pre>
          );
        }
        return block.trim().split(/\n\s*\n/).filter(Boolean).map((paragraph, paragraphIndex) => {
          const key = index + "-" + paragraphIndex;
          const lines = paragraph.split("\n");
          if (lines.length === 1 && /^#{1,6} /.test(paragraph)) {
            return <h3 key={key} className="font-semibold text-ink">{inlineCode(paragraph.replace(/^#{1,6} /, ""))}</h3>;
          }
          if (lines.every((line) => /^\s*[-*] /.test(line))) {
            return (
              <ul key={key} className="list-disc space-y-1 pl-5 marker:text-step">
                {lines.map((line, lineIndex) => <li key={lineIndex}>{inlineCode(line.replace(/^\s*[-*] /, ""))}</li>)}
              </ul>
            );
          }
          return <p key={key} className="whitespace-pre-line [overflow-wrap:anywhere]">{inlineCode(paragraph)}</p>;
        });
      })}
    </div>
  );
}

export type ContentViewProps = {
  component: Component;
  disabled: boolean;
  saving: boolean;
  onComplete: () => void;
};

export function ReadingAction({ component, disabled, saving, onComplete }: ContentViewProps) {
  return component.state === "completed"
    ? <p className="text-sm font-medium text-step"><span aria-hidden="true">✓ </span>已读完</p>
    : (
      <button type="button" data-testid="component-complete" className="btn-ghost text-sm" disabled={disabled} onClick={onComplete}>
        {saving ? "正在保存…" : "读完了，下一张"}
        {!saving && <span aria-hidden="true">→</span>}
      </button>
    );
}

import type { Answer, AttemptResult, Component, Question, QuestionResult } from "../../api/types";

type QuizViewProps = {
  component: Component;
  draft: Record<string, Answer>;
  result: AttemptResult | null;
  onChange: (answer: Answer) => void;
};

export default function QuizView({ component, draft, result, onChange }: QuizViewProps) {
  return (
    <ol className="divide-y divide-line">
      {component.questions?.map((question, index) => (
        <li key={question.questionId} className="py-5 first:pt-0 last:pb-0">
          <QuestionBlock
            question={question}
            index={index}
            answer={draft[question.questionId]}
            feedback={result?.results.find((item) => item.questionId === question.questionId)}
            readOnly={Boolean(result)}
            onChange={onChange}
          />
        </li>
      ))}
    </ol>
  );
}

function QuestionBlock({ question, index, answer, feedback, readOnly, onChange }: {
  question: Question;
  index: number;
  answer?: Answer;
  feedback?: QuestionResult;
  readOnly: boolean;
  onChange: (answer: Answer) => void;
}) {
  const current = answer ?? { questionId: question.questionId, selectedOptionIds: [], text: "" };
  const fillBlank = question.type === "fill_blank";
  const multi = question.type === "multiple_choice";

  function toggle(id: string) {
    const selected = current.selectedOptionIds;
    const selectedOptionIds = multi
      ? selected.includes(id) ? selected.filter((value) => value !== id) : [...selected, id]
      : [id];
    onChange({ ...current, selectedOptionIds });
  }

  return (
    <>
      <fieldset className="min-w-0" disabled={readOnly}>
        <legend className="mb-3 w-full break-words text-sm font-semibold leading-relaxed">
          <span className="mr-2 tabular-nums text-step">{index + 1}.</span>{question.prompt}
          <span className="ml-2 text-xs font-normal text-ink/65">{fillBlank ? "填空" : multi ? "多选" : "单选"}</span>
        </legend>
        {fillBlank ? (
          <input
            className="field max-w-sm disabled:opacity-75"
            aria-label={`第 ${index + 1} 题答案`}
            data-testid="quiz-blank"
            value={current.text}
            placeholder="输入答案"
            onChange={(event) => onChange({ ...current, text: event.target.value })}
          />
        ) : (
          <ul className="space-y-2">
            {question.options?.map((option) => {
              const checked = current.selectedOptionIds.includes(option.id);
              return (
                <li key={option.id}>
                  <label className="quiz-option" data-selected={checked} data-readonly={readOnly}>
                    <input
                      type={multi ? "checkbox" : "radio"}
                      name={question.questionId}
                      checked={checked}
                      data-testid="quiz-option"
                      onChange={() => toggle(option.id)}
                      className="mt-1 shrink-0 accent-step"
                    />
                    <span className="min-w-0 break-words"><span className="mr-1.5 font-medium text-step">{option.id}.</span>{option.text}</span>
                  </label>
                </li>
              );
            })}
          </ul>
        )}
      </fieldset>
      {feedback && (
        <div className={`mt-3 border-l-2 px-4 py-3 text-sm leading-relaxed ${feedback.correct ? "border-step/45 bg-step/[0.07]" : "border-seal/40 bg-seal/[0.065]"}`}>
          <p className={feedback.correct ? "font-semibold text-step" : "font-semibold text-seal"}>
            {feedback.correct ? "答对了" : `参考答案：${feedback.correctAnswer.join(" / ")}`}
          </p>
          {feedback.explanation && <p className="mt-1 break-words text-ink/75">{feedback.explanation}</p>}
        </div>
      )}
    </>
  );
}

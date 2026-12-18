import { LearningContent, ReadingAction } from "./ContentView";
import type { ContentViewProps } from "./ContentView";

export default function LessonView(props: ContentViewProps) {
  return (
    <div className="space-y-5">
      {props.component.body && <LearningContent body={props.component.body} />}
      <div className="reading-finish"><ReadingAction {...props} /></div>
    </div>
  );
}

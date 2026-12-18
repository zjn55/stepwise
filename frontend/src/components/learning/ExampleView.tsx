import { LearningContent, ReadingAction } from "./ContentView";
import type { ContentViewProps } from "./ContentView";

export default function ExampleView(props: ContentViewProps) {
  return (
    <div className="space-y-5">
      {props.component.body && (
        <div className="lesson-example">
          <LearningContent body={props.component.body} />
        </div>
      )}
      <div className="reading-finish"><ReadingAction {...props} /></div>
    </div>
  );
}

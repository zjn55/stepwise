/** 与 backend/app/schemas.py 一一对应。改字段先改文档，再改这里。 */

export type NodeKind = "category" | "skill";
export type UnitStatus = "not_started" | "in_progress" | "completed";
export type ComponentType = "lesson" | "example" | "quiz";
export type QuestionType = "single_choice" | "multiple_choice" | "fill_blank";

export interface SkillNode {
  id: string;
  kind: NodeKind;
  name: string;
  description: string;
  parentId: string | null;
  children: SkillNode[];
  prerequisites: string[];
  jobRelevance: string;
  priority: number;
}

export interface SkillTree {
  treeId: string;
  nodes: SkillNode[];
}

export interface CreateProjectIn {
  userInput?: string;
  fileIds?: string[];
  templateId?: string | null;
}

export interface PlanTemplate {
  id: string;
  title: string;
  category: string;
  description: string;
  recommendedWeeks: number;
  usageCount: number;
}

export interface FileOut {
  fileId: string;
  name: string;
  mimeType: string;
  size: number;
  status: "parsed";
  textLength: number;
  createdAt: string;
}

export interface Project {
  id: string;
  jobTitle: string;
  jobDescription: string;
  status: string;
  createdAt: string;
  generatedAt: string | null;
  skillTree: SkillTree | null;
  progressPercent: number;
  completed: boolean;
  lastAccessedAt: string | null;
  expiresAt: string | null;
}

export interface CourseProgress {
  totalUnits: number;
  completedUnits: number;
  currentUnitId: string | null;
  percent: number;
}

export interface UnitItem {
  unitId: string;
  title: string;
  order: number;
  learningObjectives: string[];
  scope: string[];
  estimatedMinutes: number;
  status: UnitStatus;
  bestScore: number | null;
}

export interface Course {
  id: string;
  projectId: string;
  skillId: string;
  skillName: string;
  courseVersion: number;
  status: string;
  createdAt: string;
  units: UnitItem[];
  progress: CourseProgress;
}

export interface Option {
  id: string;
  text: string;
}

export interface Question {
  questionId: string;
  type: QuestionType;
  difficulty: string;
  prompt: string;
  options: Option[];
  blankCount: number;
  knowledgePoints: string[];
}

export interface ResourceLink {
  title: string;
  url: string;
}

export interface Component {
  componentId: string;
  type: ComponentType;
  title: string;
  required: boolean;
  state: UnitStatus;
  body: string | null;
  /** lesson / example 必有；quiz 必为 null；旧缓存可能为 null */
  resource: ResourceLink | null;
  passScore: number | null;
  allowRetry: boolean | null;
  questions: Question[] | null;
}

export interface Lesson {
  courseId: string;
  unitId: string;
  unitTitle: string;
  lessonVersion: number;
  components: Component[];
  generatedAt: string;
}

export interface Answer {
  questionId: string;
  selectedOptionIds: string[];
  text: string;
}

export interface QuestionResult {
  questionId: string;
  correct: boolean;
  correctAnswer: string[];
  explanation: string;
}

export interface AttemptResult {
  unitId: string;
  score: number;
  passScore: number;
  passed: boolean;
  results: QuestionResult[];
  bestScore: number;
  unitStatus: UnitStatus;
}

export interface ComponentCompleteResult {
  componentId: string;
  state: UnitStatus;
  unitStatus: UnitStatus;
  currentComponentId: string | null;
}

export interface CompleteResult {
  unitId: string;
  unitStatus: UnitStatus;
  completedAt: string;
  nextUnitId: string | null;
  courseProgress: CourseProgress;
  skillCompleted: boolean;
  unlockedTitles: string[];
}

export interface Progress {
  courseId: string;
  courseVersion: number;
  currentUnitId: string | null;
  units: { unitId: string; status: UnitStatus; bestScore: number | null }[];
  percent: number;
}

export interface AuthUser {
  id: string;
  username: string;
  createdAt: string;
}

export interface AuthSession {
  token: string;
  user: AuthUser;
}

export interface MergeGuestResult {
  mergedProjects: number;
  mergedCourses: number;
}

export interface StudyEvent {
  id: string;
  kind: string;
  refId: string;
  title: string;
  detail: Record<string, unknown>;
  createdAt: string;
}

export interface LearningStats {
  projects: number;
  courses: number;
  skillsTotal: number;
  skillsCompleted: number;
  unitsTotal: number;
  unitsCompleted: number;
  estimatedMinutes: number;
  quizAttempts: number;
  averageQuizScore: number | null;
  reviewAttempts: number;
  averageReviewScore: number | null;
  activeDays: number;
  currentStreakDays: number;
  longestStreakDays: number;
  lastStudiedAt: string | null;
  recentEvents: StudyEvent[];
}

export interface Achievement {
  id: string;
  title: string;
  description: string;
  icon: string;
  unlocked: boolean;
  unlockedAt: string | null;
  progress: number;
  target: number;
}

export interface Achievements {
  unlockedCount: number;
  totalCount: number;
  items: Achievement[];
}

export interface ReviewQuestion {
  reviewItemId: string;
  questionId: string;
  courseId: string;
  unitId: string;
  unitTitle: string;
  type: QuestionType;
  difficulty: string;
  prompt: string;
  options: Option[];
  blankCount: number;
  knowledgePoints: string[];
}

export interface ReviewQuestionsResult {
  items: ReviewQuestion[];
  available: number;
}

export interface ReviewAnswer {
  reviewItemId: string;
  selectedOptionIds: string[];
  text: string;
}

export interface ReviewResult {
  reviewItemId: string;
  questionId: string;
  courseId: string;
  unitId: string;
  unitTitle: string;
  correct: boolean;
  correctAnswer: string[];
  explanation: string;
}

export interface ReviewAttemptResult {
  total: number;
  correct: number;
  score: number;
  results: ReviewResult[];
  reviewedAt: string;
  unlockedTitles: string[];
}

export interface ApiErrorBody {
  error: { code: string; message: string; details?: Record<string, unknown> | null };
}

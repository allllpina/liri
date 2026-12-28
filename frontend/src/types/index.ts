// src/types/index.ts

// --- Auth Types ---
export interface User {
  id: number;
  username: string;
  email: string;
}

export type Role = "owner" | "editor" | "viewer";

export interface Collaborator {
  user_id: number;
  role: string; // job title, not a permission
  hourly_rate: number | null; // null = hidden from this viewer
  permission?: "editor" | "viewer";
}

export interface LoginRequest {
  login: string; // Email або Username
  password: string;
}

export interface RegisterRequest {
  email: string;
  username: string;
  password: string;
}

export interface DeadlineField {
  type: "deadline_date";
  date: string; // ISO Date string
  is_expired: boolean;
}

export interface CheckboxField {
  type: "checkbox";
  checked: boolean;
  text: string;
}

export interface TextField {
  type: "text";
  text: string;
}

export interface DropdownField {
  type: "dropdown";
  elements: string[];
  index_of_selected: number;
}

// Об'єднуємо всі можливі варіанти в один тип
export type CustomField =
  DeadlineField | CheckboxField | TextField | DropdownField;

// --- Project Types ---
// Згідно з документацією, проекти повертають ID сторінок, а не об'єкти
export interface Project {
  id: string;
  owner_id: number;
  name: string;
  description: string;
  cost: number;
  page_ids: string[];
  collaborators: Collaborator[];
  my_role?: Role;
}

export interface Page {
  id: string;
  project_id: string;
  name: string;
  description: string;
  cost: number;
  board_ids: string[];
}

export interface Board {
  id: string;
  project_id: string;
  page_id: string;
  name: string;
  description: string;
  cost: number;
  task_ids: string[];
}

export interface Task {
  id: string;
  project_id: string;
  board_id: string;
  name: string;
  description: string;
  collaborators: Collaborator[];

  // Використовуємо літерали для суворої типізації згідно з документацією
  priority: "low" | "medium" | "high" | null;
  status: "complete" | "in_progress" | "not_done";

  tags: string[];

  // Ось тут наш складний масив
  custom_fields: CustomField[];

  time_to_complete: number | null;
  cost: number;
}

// --- FINANCE TYPES ---
export interface CostBreakdownUser {
  user_id: number;
  hourly_rate: number;
  hours_worked: number;
  total_pay: number;
}

export interface TaskCost {
  task_id: string;
  name: string;
  total_cost: number;
  cost_breakdown: CostBreakdownUser[];
}

export interface BoardCost {
  board_id: string;
  name: string;
  overall: number;
  per_task: TaskCost[];
}

export interface PageCost {
  page_id: string;
  name: string;
  overall: number;
  per_board: BoardCost[];
}

export interface ProjectCostEvaluation {
  project_id: string;
  project_name: string;
  overall: number;
  per_page: PageCost[];
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface TaskUpdate {
  name?: string;
  description?: string;
  priority?: Task["priority"];
  status?: Task["status"];
  tags?: string[];
  collaborators?: Collaborator[];
  custom_fields?: CustomField[];
  time_to_complete?: number | null;
}

// --- Background jobs ---
export type JobType = "hello" | "prioritize" | "document_to_project";
export type JobStatus = "queued" | "running" | "succeeded" | "failed";

export interface Job {
  id: string;
  type: JobType;
  status: JobStatus;
  project_id: string | null;
  progress: number; // 0-100
  result: Record<string, unknown> | null;
  error: string | null;
  tokens: { input: number; output: number };
  created_at: string;
  updated_at: string;
  finished_at: string | null;
}

// --- AI prioritization: the result of a "prioritize" job ---
// A proposal changes nothing by itself; the user applies what they accept.
export interface PriorityProposalItem {
  task_id: string;
  task_name: string; // as it was when the analysis started
  priority: NonNullable<Task["priority"]>;
  reason: string;
}

export interface PrioritizationProposal {
  kind: "prioritization";
  items: PriorityProposalItem[];
  skipped_task_ids: string[]; // tasks the AI gave no usable priority for
}

// --- The result of a "document_to_project" job (the plan comes next) ---
export interface Requirement {
  id: string;
  text: string;
  quote: string; // copied from the document, not written by the model
}

export interface PlannedTask {
  name: string;
  description: string;
  tags: string[];
  requirement_ids: string[];
}

export interface ProjectPlan {
  name: string;
  description: string;
  pages: {
    name: string;
    boards: { name: string; tasks: PlannedTask[] }[];
  }[];
}

export interface ProjectProposal {
  kind: "project_proposal";
  characters: number;
  estimated_tokens: number;
  preview: string;
  requirements: Requirement[];
  plan: ProjectPlan;
  uncovered_requirement_ids: string[];
}

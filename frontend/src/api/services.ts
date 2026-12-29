// src/api/services.ts
import { api, projectsApi } from "./axios";
import type {
  LoginRequest,
  RegisterRequest,
  User,
  Project,
  Collaborator,
  CustomField,
  Page,
  Board,
  Task,
  ProjectCostEvaluation,
  TokenResponse,
  TaskUpdate,
  JobType,
  Job,
  ProjectPlan,
} from "../types";
const url = import.meta.env.VITE_API_BASE_URL ?? "";

export const authService = {
  register: async (data: RegisterRequest) => {
    return api.post<TokenResponse>("/auth/register", data);
  },

  login: async (data: LoginRequest) => {
    return api.post<TokenResponse>("/auth/token", data);
  },

  logout: async () => {
    return api.post("/auth/logout");
  },

  // Отримання поточного юзера
  me: async () => {
    return api.get<User>("/auth/get_current_user");
  },

  getUserById: async (id: number) => {
    return api.get<User>(`/auth/get_user_by_id`, {
      params: { user_id: id },
    });
  },

  // Посилання для Google Login (для кнопки)
  googleLoginUrl: `${url}/auth/google/login`,
};

export const projectService = {
  getAll: async () => projectsApi.get<Project[]>("/projects"),

  getOne: async (id: string) => projectsApi.get<Project>(`/projects/${id}`),

  create: async (data: {
    name: string;
    description: string;
    collaborators: Collaborator[];
  }) => projectsApi.post<Project>("/projects", data),

  update: async (
    projectId: string,
    data: {
      name?: string;
      description?: string;
      collaborators?: Collaborator[];
    },
  ) => projectsApi.patch<Project>(`/projects/${projectId}`, data),

  delete: async (projectId: string) =>
    projectsApi.delete<{
      deleted_project: string;
      deleted_pages: number;
      deleted_boards: number;
      deleted_tasks: number;
    }>(`/projects/${projectId}`),

  getCostEvaluation: async (projectId: string) =>
    projectsApi.get<ProjectCostEvaluation>(
      `/projects/${projectId}/cost-report`,
    ),
};

export const pageService = {
  create: async (
    projectId: string,
    data: { name: string; description: string },
  ) => projectsApi.post<Page>(`/projects/${projectId}/pages`, data),

  getOne: async (id: string) => projectsApi.get<Page>(`/pages/${id}`),

  update: async (
    pageId: string,
    data: { name?: string; description?: string },
  ) => projectsApi.patch<Page>(`/pages/${pageId}`, data),

  delete: async (pageId: string) =>
    projectsApi.delete<{
      deleted_page: string;
      deleted_boards: number;
      deleted_tasks: number;
    }>(`/pages/${pageId}`),
};

export const boardService = {
  create: async (pageId: string, data: { name: string; description: string }) =>
    projectsApi.post<Board>(`/pages/${pageId}/boards`, data),

  getOne: async (id: string) => projectsApi.get<Board>(`/boards/${id}`),

  update: async (
    boardId: string,
    data: { name?: string; description?: string },
  ) => projectsApi.patch<Board>(`/boards/${boardId}`, data),

  delete: async (boardId: string) =>
    projectsApi.delete<{ deleted_board: string; deleted_tasks: number }>(
      `/boards/${boardId}`,
    ),
};

export const taskService = {
  create: async (
    boardId: string,
    data: {
      name: string;
      description: string;
      priority: "low" | "medium" | "high" | null;
      status: "complete" | "in_progress" | "not_done";
      tags: string[];
      collaborators: Collaborator[];
      custom_fields: CustomField[];
    },
  ) => projectsApi.post<Task>(`/boards/${boardId}/tasks`, data),

  getOne: async (id: string) => projectsApi.get<Task>(`/tasks/${id}`),

  update: async (taskId: string, data: TaskUpdate) =>
    projectsApi.patch<Task>(`/tasks/${taskId}`, data),

  delete: async (taskId: string) =>
    projectsApi.delete<{ deleted_task: string }>(`/tasks/${taskId}`),

  move: async (taskId: string, toBoardId: string) =>
    projectsApi.post<{ status: string }>(`/tasks/${taskId}/move`, {
      to_board_id: toBoardId,
    }),
};

export const jobService = {
  /** Queues a job: the answer says it exists, not that it is done (202). */
  create: async (data: { type: JobType; project_id?: string }) =>
    projectsApi.post<{ job_id: string; status: Job["status"] }>("/jobs", data),

  get: async (jobId: string) => projectsApi.get<Job>(`/jobs/${jobId}`),
};

export const documentService = {
  /** Uploads a document for a new project; the answer is a job to follow. */
  upload: async (file: File) => {
    const body = new FormData();
    body.append("file", file);
    // The client's default is JSON, which would make axios turn the form (and
    // lose the file) into JSON. With this header the browser adds the boundary.
    return projectsApi.post<{ job_id: string }>("/documents", body, {
      headers: { "Content-Type": "multipart/form-data" },
    });
  },

  /** Creates the project from the accepted plan; safe to repeat. */
  apply: async (jobId: string, plan: ProjectPlan) =>
    projectsApi.post<{ project_id: string }>(`/jobs/${jobId}/apply`, { plan }),
};

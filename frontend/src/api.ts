import type {
  AdminOverview,
  AdminUser,
  Application,
  ApplicationInput,
  CalendarEvent,
  Contact,
  ContactInput,
  CoverLetter,
  EmailAnalysis,
  FeedbackCategory,
  FeedbackItem,
  ImportResult,
  InterviewRound,
  ResumeVersion,
  RoundInput,
  Stats,
  Status,
  Tailoring,
  User,
} from "./types";

const BASE: string = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const TOKEN_KEY = "jt_token";

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* storage can be blocked; the user just has to log in again next time */
  }
}

let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

function formatDetail(detail: unknown): string | undefined {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d: { loc?: unknown[]; msg?: string }) => {
        const field = Array.isArray(d.loc) ? d.loc.slice(1).join(".") : "";
        return field ? `${field}: ${d.msg ?? "invalid"}` : (d.msg ?? "invalid");
      })
      .join("; ");
  }
  return undefined;
}

interface RequestOptions {
  method?: string;
  body?: unknown;
  auth?: boolean;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  const token = getToken();
  if (token && options.auth !== false) headers.Authorization = `Bearer ${token}`;

  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, {
      method: options.method ?? "GET",
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError("Cannot reach the server. Is the backend running?", 0);
  }

  if (res.status === 204) return undefined as T;
  const data = (await res.json().catch(() => null)) as { detail?: unknown } | null;
  if (!res.ok) {
    if (res.status === 401 && options.auth !== false) onUnauthorized?.();
    throw new ApiError(formatDetail(data?.detail) ?? res.statusText, res.status);
  }
  return data as T;
}

/** Download a file from the API (needs the login token, so a plain link would not work). */
export async function download(path: string, filename: string): Promise<void> {
  const token = getToken();
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  } catch {
    throw new ApiError("Cannot reach the server. Is the backend running?", 0);
  }
  if (!res.ok) {
    if (res.status === 401) onUnauthorized?.();
    throw new ApiError("Could not download the file", res.status);
  }
  const url = URL.createObjectURL(await res.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

interface TokenResponse {
  access_token: string;
  user: User;
}

export const api = {
  register: (name: string, email: string, password: string) =>
    request<TokenResponse>("/auth/register", { method: "POST", body: { name, email, password }, auth: false }),
  login: (email: string, password: string) =>
    request<TokenResponse>("/auth/login", { method: "POST", body: { email, password }, auth: false }),
  me: () => request<User>("/auth/me"),

  list: () => request<Application[]>("/applications"),
  create: (input: ApplicationInput) => request<Application>("/applications", { method: "POST", body: input }),
  update: (id: number, input: Partial<ApplicationInput>) =>
    request<Application>(`/applications/${id}`, { method: "PATCH", body: input }),
  remove: (id: number) => request<void>(`/applications/${id}`, { method: "DELETE" }),
  move: (id: number, status: Status, position: number) =>
    request<Application>(`/applications/${id}/move`, { method: "POST", body: { status, position } }),

  reminders: () => request<Application[]>("/reminders"),
  stats: () => request<Stats>("/stats"),

  adminOverview: () => request<AdminOverview>("/admin/overview"),
  adminUsers: () => request<AdminUser[]>("/admin/users"),
  adminFeedback: () => request<FeedbackItem[]>("/admin/feedback"),
  adminFeedbackHandled: (id: number, handled: boolean) =>
    request<{ id: number; handled: boolean }>(`/admin/feedback/${id}`, { method: "PATCH", body: { handled } }),
  sendFeedback: (category: FeedbackCategory, message: string, rating: number | null) =>
    request<{ ok: boolean }>("/feedback", { method: "POST", body: { category, message, rating } }),
  tips: (applicationId: number, resumeText: string) =>
    request<{ tips: string }>("/ai/resume-tips", {
      method: "POST",
      body: { application_id: applicationId, resume_text: resumeText },
    }),
  analyzeEmail: (emailText: string, sender: string) =>
    request<EmailAnalysis>("/ai/analyze-email", {
      method: "POST",
      body: { email_text: emailText, sender: sender.trim() || null },
    }),
  tailorResume: (applicationId: number, resumeText: string) =>
    request<Tailoring>("/ai/tailor-resume", {
      method: "POST",
      body: { application_id: applicationId, resume_text: resumeText },
    }),
  getTailored: (applicationId: number) => request<Tailoring>(`/ai/tailored/${applicationId}`),

  rounds: (appId: number) => request<InterviewRound[]>(`/applications/${appId}/rounds`),
  addRound: (appId: number, input: RoundInput) =>
    request<InterviewRound>(`/applications/${appId}/rounds`, { method: "POST", body: input }),
  updateRound: (appId: number, id: number, input: Partial<RoundInput>) =>
    request<InterviewRound>(`/applications/${appId}/rounds/${id}`, { method: "PATCH", body: input }),
  deleteRound: (appId: number, id: number) =>
    request<void>(`/applications/${appId}/rounds/${id}`, { method: "DELETE" }),

  contacts: (appId: number) => request<Contact[]>(`/applications/${appId}/contacts`),
  addContact: (appId: number, input: ContactInput) =>
    request<Contact>(`/applications/${appId}/contacts`, { method: "POST", body: input }),
  updateContact: (appId: number, id: number, input: Partial<ContactInput>) =>
    request<Contact>(`/applications/${appId}/contacts/${id}`, { method: "PATCH", body: input }),
  deleteContact: (appId: number, id: number) =>
    request<void>(`/applications/${appId}/contacts/${id}`, { method: "DELETE" }),

  resumes: () => request<ResumeVersion[]>("/resumes"),
  addResume: (name: string, content: string) =>
    request<ResumeVersion>("/resumes", { method: "POST", body: { name, content } }),
  updateResume: (id: number, input: { name?: string; content?: string }) =>
    request<ResumeVersion>(`/resumes/${id}`, { method: "PATCH", body: input }),
  deleteResume: (id: number) => request<void>(`/resumes/${id}`, { method: "DELETE" }),

  coverLetter: (applicationId: number, resumeText: string) =>
    request<CoverLetter>("/ai/cover-letter", {
      method: "POST",
      body: { application_id: applicationId, resume_text: resumeText },
    }),
  calendar: () => request<CalendarEvent[]>("/calendar"),
  importCsv: (csvText: string) => request<ImportResult>("/import/applications", { method: "POST", body: { csv_text: csvText } }),
  exportCsv: () => download("/export/applications.csv", "applications.csv"),
  exportIcs: () => download("/calendar.ics", "job-tracker.ics"),
  forgotPassword: (email: string) =>
    request<{ detail: string }>("/auth/forgot-password", { method: "POST", body: { email }, auth: false }),
  resetPassword: (token: string, password: string) =>
    request<{ detail: string }>("/auth/reset-password", { method: "POST", body: { token, password }, auth: false }),
};
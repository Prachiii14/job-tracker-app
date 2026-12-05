export const STATUSES = ["wishlist", "applied", "interview", "offer", "rejected"] as const;
export type Status = (typeof STATUSES)[number];

export const STATUS_LABELS: Record<Status, string> = {
  wishlist: "Wishlist",
  applied: "Applied",
  interview: "Interview",
  offer: "Offer",
  rejected: "Rejected",
};

export type ReminderState = "overdue" | "today" | "upcoming";

export interface User {
  id: number;
  name: string;
  email: string;
  is_admin: boolean;
}

export interface Application {
  id: number;
  company: string;
  role: string;
  status: Status;
  position: number;
  location: string | null;
  job_url: string | null;
  salary: string | null;
  job_description: string | null;
  notes: string | null;
  applied_date: string | null;
  reminder_date: string | null;
  reminder_note: string | null;
  reminder_state: ReminderState | null;
  created_at: string;
  updated_at: string;
}

export interface ApplicationInput {
  company: string;
  role: string;
  status?: Status;
  location: string | null;
  job_url: string | null;
  salary: string | null;
  job_description: string | null;
  notes: string | null;
  applied_date: string | null;
  reminder_date: string | null;
  reminder_note: string | null;
}

export interface Stats {
  total: number;
  active: number;
  by_status: Record<Status, number>;
  funnel: { applied: number; interview: number; offer: number };
  interview_rate: number | null;
  offer_rate: number | null;
  weekly_applications: { week_start: string; count: number }[];
}

export interface AdminOverview {
  total_users: number;
  new_users_7d: number;
  new_users_30d: number;
  active_today: number;
  active_7d: number;
  active_30d: number;
  total_applications: number;
  signups_per_week: { week_start: string; count: number }[];
  daily_activity: { date: string; active_users: number; logins: number }[];
  feature_usage: {
    login: number;
    application_created: number;
    application_moved: number;
    tips_used: number;
    email_analyzed: number;
    resume_tailored: number;
    cover_letter: number;
  };
}

export interface AdminUser {
  id: number;
  name: string;
  email: string;
  joined: string;
  last_active: string | null;
  applications: number;
  logins: number;
  is_admin: boolean;
}

export type EmailType = "application_received" | "assessment" | "interview" | "offer" | "rejection" | "other";

export const EMAIL_TYPE_LABELS: Record<EmailType, string> = {
  application_received: "Application received",
  assessment: "Assessment / test",
  interview: "Interview",
  offer: "Offer",
  rejection: "Rejection",
  other: "Other",
};

export type ScamLevel = "looks_ok" | "suspicious" | "likely_scam";

export interface ScamReason {
  code: string;
  text: string;
  weight: number;
}

export interface ScamAssessment {
  level: ScamLevel;
  score: number;
  reasons: ScamReason[];
  positives: string[];
  notes: string[];
  advice: string;
}

export interface EmailAnalysis {
  type: EmailType;
  company: string | null;
  role: string | null;
  deadline: string | null;
  deadline_note: string | null;
  summary: string;
  sender: string | null;
  sender_domain: string | null;
  domain_age_days: number | null;
  scam: ScamAssessment;
}

export interface TailorChange {
  original: string;
  suggested: string;
  reason: string;
}

export interface Tailoring {
  summary: string;
  changes: TailorChange[];
  missing_keywords: string[];
  emphasize: string[];
  dropped: number;
}

export type RoundOutcome = "pending" | "passed" | "failed";

export const ROUND_OUTCOME_LABELS: Record<RoundOutcome, string> = {
  pending: "Pending",
  passed: "Passed",
  failed: "Not selected",
};

export interface InterviewRound {
  id: number;
  application_id: number;
  round_type: string;
  scheduled_on: string | null;
  outcome: RoundOutcome;
  questions: string | null;
  learnings: string | null;
}

export type RoundInput = Omit<InterviewRound, "id" | "application_id">;

export interface Contact {
  id: number;
  application_id: number;
  name: string;
  title: string | null;
  email: string | null;
  phone: string | null;
  linkedin_url: string | null;
}

export type ContactInput = Omit<Contact, "id" | "application_id">;

export interface ResumeVersion {
  id: number;
  name: string;
  content: string;
  updated_at: string;
}

export interface CalendarEvent {
  date: string;
  kind: "reminder" | "round";
  title: string;
  detail: string;
  application_id: number;
}

export interface ImportResult {
  created: number;
  skipped: number;
  errors: { line: number; message: string }[];
}

export interface CoverLetter {
  letter: string;
  dropped: number;
}

export type FeedbackCategory = "idea" | "bug" | "praise" | "other";

export const FEEDBACK_LABELS: Record<FeedbackCategory, string> = {
  idea: "Idea / feature request",
  bug: "Something is broken",
  praise: "Something I like",
  other: "Other",
};

export interface FeedbackItem {
  id: number;
  category: FeedbackCategory;
  rating: number | null;
  message: string;
  handled: boolean;
  created_at: string;
  name: string | null;
  email: string | null;
}
// Mirrors the Pydantic models in backend/models.py.

export interface ClaimItem {
  is_primary?: boolean;
  excerpts?: Record<string, string>;
  claim: string;
  verdict: string;
  explanation: string;
  /** Source URLs supporting this claim (resolved server-side from S1, S2 ...). */
  sources: string[];
}

export interface SourceItem {
  title: string;
  url: string;
  description: string;
}

export interface DeepfakeData {
  is_deepfake: boolean;
  confidence: number;
  risk_level: "low" | "medium" | "high" | "unknown" | string;
  analysis: string;
  indicators: string[];
}

export interface ReverseImageMatch {
  title: string;
  url: string;
  source: string;
  date: string;
  thumbnail: string;
}

export interface ReverseImageData {
  enabled: boolean;
  frame_url?: string | null;
  matches: ReverseImageMatch[];
  earliest_date?: string | null;
  note: string;
}

export interface FactCheckResult {
  id?: string;
  overall_verdict: string;
  confidence_score: number;
  summary: string;
  transcript: string;
  visual_description?: string | null;
  claims: ClaimItem[];
  sources: SourceItem[];
  deepfake?: DeepfakeData | null;
  reverse_image?: ReverseImageData | null;
  video_url: string;
  created_at?: string;
}

export type JobState = "pending" | "processing" | "completed" | "failed";

export interface JobStatus {
  job_id: string;
  status: JobState;
  progress: number;
  progress_message: string;
  result?: FactCheckResult;
  error?: string;
}

export interface SubmitResponse {
  job_id: string;
  status: JobState;
  message: string;
}

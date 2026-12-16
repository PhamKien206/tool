export type Provider = 'agentrouter' | 'anthropic' | 'openai' | 'gemini' | 'openai_compatible';
/** Where the answer appears on the page. */
export type ResultDisplay = 'corner' | 'near';
export type Mode = 'fast' | 'accurate';
export type Lang = 'vi' | 'en';
export type Theme = 'dark' | 'light';
export type MimeType = 'image/jpeg' | 'image/webp' | 'image/png';

export type QuestionType =
  | 'multiple_choice'
  | 'multiple_select'
  | 'fill_in_the_blank'
  | 'true_false'
  | 'short_answer'
  | 'essay'
  | 'unknown';
export type Confidence = 'high' | 'medium' | 'low';

export interface QuizQuestion {
  question: string;
  choices: string[];
  questionType?: 'multiple_select' | 'fill_in_the_blank';
}

export type SolveInput =
  | { kind: 'image'; imageBase64: string; mimeType: MimeType }
  | { kind: 'text'; quiz: QuizQuestion };

export type SolveRequest = SolveInput & { mode: Mode; answerLanguage: Lang };

export interface SolveResult {
  questionType: QuestionType;
  answer: string;
  answerText?: string;
  explanation: string;
  confidence: Confidence;
  /** Set when the model's reply could not be parsed as JSON; holds the raw text. */
  rawText?: string;
}

export interface AIProvider {
  solve(req: SolveRequest, apiKey: string, model: string): Promise<SolveResult>;
  /** Resolves true on success, throws AIError describing the failure otherwise. */
  testConnection(apiKey: string): Promise<boolean>;
}

export type ErrorCode =
  | 'no_key'
  | 'invalid_key'
  | 'client_blocked'
  | 'quota'
  | 'rate_limit'
  | 'bad_image'
  | 'model_not_found'
  | 'no_model'
  | 'network'
  | 'timeout'
  | 'server'
  | 'refused'
  | 'cannot_inject'
  | 'capture_failed'
  | 'permission_denied'
  | 'bad_base_url'
  | 'unknown';

export interface ModelPair {
  fast: string;
  accurate: string;
}

export interface Settings {
  provider: Provider;
  apiKeys: Record<Provider, string>;
  baseUrl: string;
  models: Record<Provider, ModelPair>;
  answerLanguage: Lang;
  resultDisplay: ResultDisplay;
}

export interface Prefs {
  uiLang: Lang;
  theme: Theme;
  mode: Mode;
  enabled: boolean;
}

export interface Usage {
  day: string;
  today: number;
  total: number;
}

export interface HistoryItem {
  id: string;
  createdAt: number;
  mode: Mode;
  provider: Provider;
  model: string;
  result: SolveResult;
  thumbnail?: string;
}

export type StatusState = 'idle' | 'processing' | 'error';

export interface Status {
  state: StatusState;
  errorCode?: ErrorCode;
  errorDetail?: string;
  updatedAt: number;
}

export interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}

/* ---------- Messages ---------- */

export type ToBackground =
  | { type: 'QH_START'; tabId: number; source?: 'image' }
  | { type: 'QH_TOGGLE'; tabId?: number }
  | { type: 'QH_SOLVE_DOM'; quiz: QuizQuestion }
  | {
      type: 'QH_REGION_SELECTED';
      /** Rect in CSS pixels relative to the viewport (used to place the result card). */
      cssRect: Rect;
      /** Same rect multiplied by devicePixelRatio. */
      deviceRect: Rect;
      dpr: number;
      viewport: { width: number; height: number };
    }
  | { type: 'QH_SELECTION_CANCELLED' };

export type ToContent =
  | { type: 'QH_START_SELECTION'; lang: Lang }
  /** solveNow: answer the current question right away (shortcut / popup); otherwise wait for a click. */
  | { type: 'QH_START_DOM'; lang: Lang; solveNow: boolean }
  | { type: 'QH_SHOW_LOADING'; rect: Rect; lang: Lang; display: ResultDisplay }
  | { type: 'QH_SHOW_RESULT'; rect: Rect; lang: Lang; display: ResultDisplay; result: SolveResult }
  | { type: 'QH_SHOW_ERROR'; rect: Rect; lang: Lang; display: ResultDisplay; message: string };

export type DomSolveResponse =
  | { ok: true; result: SolveResult; model: string }
  | { ok: false; message?: string };

export interface StartResponse {
  ok: boolean;
  errorCode?: ErrorCode;
}

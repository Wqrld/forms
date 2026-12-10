export type FormStatus = "draft" | "published" | "closed";
/** Effective state of a form for respondents, computed by the backend (`Form.response_state`). */
export type ResponseState =
  | "draft"
  | "not_yet_open"
  | "open"
  | "closed_manual"
  | "closed_schedule"
  | "closed_full";
export type FormRole = "reader" | "editor" | "admin" | "owner";
export type ResponseReach = "public" | "authenticated" | "restricted";
export type LinkReach = "restricted" | "authenticated" | "public";

export type QuestionType =
  | "short_text"
  | "long_text"
  | "email"
  | "single_choice"
  | "multiple_choice"
  | "dropdown"
  | "linear_scale"
  | "date"
  | "number"
  | "rating"
  | "time"
  | "text_block";

/** Type-specific configuration and validation: validated by the backend per type. */
export type QuestionConfig = Record<string, unknown>;

export type Question = {
  id: string;
  position: number;
  type: QuestionType;
  /** Stable name used in pre-filled links and exports; null for text blocks. */
  key: string | null;
  title: string;
  description: string;
  required: boolean;
  config: QuestionConfig;
  validation: Record<string, unknown> | null;
};

export type QuestionInput = Partial<Omit<Question, "id" | "position">>;

/** Abilities of the current user, keys as computed by `Form.get_abilities` in the backend. */
export type FormAbilities = Record<string, boolean>;

export type FormListItem = {
  id: string;
  title: string;
  description: string;
  status: FormStatus;
  accepting_responses: boolean;
  /** Effective state, computed by the backend from the switch, the schedule and the limit. */
  response_state: ResponseState;
  opens_at: string | null;
  closes_at: string | null;
  max_responses: number | null;
  has_unpublished_changes: boolean;
  response_count: number;
  last_response_at: string | null;
  created_at: string;
  updated_at: string;
  deleted_at: string | null;
  is_favorite: boolean;
  user_role: FormRole | null;
  abilities: FormAbilities;
};

export type FormSettings = Record<string, unknown>;

export type Form = FormListItem & {
  slug: string;
  settings: FormSettings;
  response_reach: ResponseReach;
  link_reach: LinkReach;
  link_role: FormRole;
  /** Optimistic-concurrency token of the draft, sent back as `If-Match`. */
  draft_revision: number;
  /** Number of the published version, null while never published. */
  current_version: number | null;
  questions: Question[];
};

/** Fields of a form that `PATCH /forms/{id}/` accepts. `settings` is merged server-side. */
export type FormPatch = Partial<
  Pick<
    Form,
    | "title"
    | "description"
    | "response_reach"
    | "opens_at"
    | "closes_at"
    | "max_responses"
  >
> & { settings?: FormSettings };

export type Paginated<T> = {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
};

export type FormScope = "mine" | "shared" | "recent" | "favorites";

export type FormsFilters = {
  title?: string;
  ordering?: string;
};

/** Body of the question writes: the new draft revision of the form. */
export type WithDraftRevision<T = object> = T & { draft_revision: number };

/** Stored answer of a question; the shape depends on the question type (see `formatAnswer`). */
export type AnswerValue = unknown;

export type ResponseRow = {
  id: string;
  number: number;
  submitted_at: string;
  respondent_email: string | null;
  answers: Record<string, AnswerValue>;
  /** Values of the hidden fields (`?h.<key>=…`), by key. */
  hidden_values?: Record<string, string>;
};

/** A response with the version of the form it answered: `schema.questions` as answered. */
export type ResponseDetail = ResponseRow & {
  version: number;
  schema: { title?: string; questions: Question[] };
};

type SummaryBase = {
  id: string;
  type: QuestionType;
  title: string;
  count: number;
};

export type QuestionSummary =
  | (SummaryBase & {
      options: { id: string; label: string; count: number }[];
      other: string[];
    })
  | (SummaryBase & {
      average: number | null;
      distribution: Record<string, number>;
    })
  | (SummaryBase & {
      sum: number | null;
      average: number | null;
      min: number | null;
      max: number | null;
      /** A bin per distinct value (`from === to`) or equal-width ranges. */
      bins: { from: number; to: number; count: number }[];
    })
  | (SummaryBase & { times: { value: string; count: number }[] })
  | (SummaryBase & { answers: AnswerValue[] });

export type ResponsesSummary = {
  response_count: number;
  questions: QuestionSummary[];
};

/** A text answer of a question, from `responses/summary/{qid}/texts/`. */
export type QuestionText = {
  id: string;
  number: number;
  submitted_at: string;
  text: string;
};

export type ExportFormat = "csv" | "xlsx" | "ods";

/** Server-side filters of the responses list. */
export type ResponseFilters = {
  /** Searches the respondent email and the answers. */
  q?: string;
  /** ISO datetime: only the responses submitted at or after it. */
  submittedAfter?: string;
};

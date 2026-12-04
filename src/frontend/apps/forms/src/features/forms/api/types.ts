export type FormStatus = "draft" | "published" | "closed";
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
  | "text_block";

/** Type-specific configuration and validation: validated by the backend per type. */
export type QuestionConfig = Record<string, unknown>;

export type Question = {
  id: string;
  position: number;
  type: QuestionType;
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
  Pick<Form, "title" | "description" | "response_reach">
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

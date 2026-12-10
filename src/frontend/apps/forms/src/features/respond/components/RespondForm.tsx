import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  Button,
  useToastProvider,
  VariantType,
} from "@gouvfr-lasuite/ui-components";
import { APIError, errorToString } from "@/features/api/APIError";
import { PublicForm, PublicQuestion, ResponseConfirmation } from "../api/types";
import { useMutationSubmitResponse } from "../api/hooks";
import {
  Drafts,
  buildAnswers,
  keepCompatibleDrafts,
  firstErrorCode,
  parseAnswerErrors,
  validateRequired,
} from "../utils/answers";
import { parseHidden, parsePrefill } from "../utils/prefill";
import { QuestionField, controlId } from "./QuestionField";

const EMAIL_ID = "r_respondent_email";
const EMAIL_RE = /^[^\s@]+@[^\s@]+$/;

type Props = {
  slug: string;
  data: PublicForm;
  /** Reloads the published schema. */
  refetch: () => Promise<PublicForm | undefined>;
  onSubmitted: (confirmation: ResponseConfirmation) => void;
  /** Editor preview: same validation, but nothing is sent. */
  preview?: boolean;
  /** Prefill mode of the preview: "Get link" instead of Submit, with the answers given. */
  onGetLink?: (questions: PublicQuestion[], drafts: Drafts) => void;
};

const focusControl = (id: string) => {
  const el = document.getElementById(id);
  if (el) {
    el.scrollIntoView({ block: "center", behavior: "smooth" });
    el.focus({ preventScroll: true });
  }
};

export const RespondForm = ({
  slug,
  data,
  refetch,
  onSubmitted,
  preview = false,
  onGetLink,
}: Props) => {
  const { t, i18n } = useTranslation();
  const { toast } = useToastProvider();
  const submit = useMutationSubmitResponse(slug);
  // Pre-filled link (`?p.<key>=…`) and hidden fields (`?h.<key>=…`) of the page URL. This
  // component only mounts client-side, once the published form is loaded.
  const [params] = useState(() =>
    typeof window === "undefined" || preview
      ? new URLSearchParams()
      : new URLSearchParams(window.location.search),
  );
  const [drafts, setDrafts] = useState<Drafts>(() =>
    parsePrefill(params, data.schema.questions ?? []),
  );
  const hidden = parseHidden(params, data.schema.settings?.hidden_fields);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [email, setEmail] = useState("");
  const [emailError, setEmailError] = useState<string>();
  const [sendCopy, setSendCopy] = useState(false);
  const [hpTrap, setHpTrap] = useState("");
  const [outdated, setOutdated] = useState(false);
  const [formError, setFormError] = useState<string>();
  const formRef = useRef<HTMLFormElement>(null);

  // TODO(doc 10): pages and "show if" conditions; for now all questions are shown in order.
  const questions: PublicQuestion[] = data.schema.questions ?? [];
  const settings = data.schema.settings ?? {};
  const askEmail = settings.collect_email === "input";
  const askCopy = settings.send_respondent_copy === "opt_in";

  const showErrors = (
    next: Record<string, string>,
    nextEmailError?: string,
  ) => {
    setErrors(next);
    setEmailError(nextEmailError);
    // Document order: the email field comes first.
    if (nextEmailError) {
      focusControl(EMAIL_ID);
      return;
    }
    const first = questions.find((q) => next[q.id]);
    if (first) {
      focusControl(controlId(first));
    }
  };

  const errorCount = Object.keys(errors).length + (emailError ? 1 : 0);

  const onSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    if (onGetLink) {
      onGetLink(questions, drafts);
      return;
    }
    const clientErrors = validateRequired(questions, drafts);
    let clientEmailError: string | undefined;
    if (askEmail) {
      clientEmailError = !email.trim()
        ? "required"
        : !EMAIL_RE.test(email.trim())
          ? "invalid_email"
          : undefined;
    }
    if (Object.keys(clientErrors).length > 0 || clientEmailError) {
      showErrors(clientErrors, clientEmailError);
      return;
    }
    setErrors({});
    setEmailError(undefined);
    setOutdated(false);
    setFormError(undefined);

    if (preview) {
      onSubmitted({
        confirmation_message: data.schema.settings?.confirmation_message ?? "",
      });
      return;
    }

    submit.mutate(
      {
        version: data.version,
        answers: buildAnswers(questions, drafts, i18n.language),
        ...(askEmail && { respondent_email: email.trim() }),
        ...(askCopy && { send_copy: sendCopy }),
        hp_trap: hpTrap,
        ...(Object.keys(hidden).length > 0 && { hidden }),
      },
      {
        onSuccess: (confirmation) => onSubmitted(confirmation),
        onError: async (error) => {
          const code = error instanceof APIError ? error.code : 0;
          if (code === 400) {
            const { respondent_email: emailError, ...answerErrors } =
              parseAnswerErrors((error as APIError).data);
            if (Object.keys(answerErrors).length === 0 && !emailError) {
              // An error that belongs to no field: say something rather than nothing.
              setFormError(errorToString(error));
            }
            showErrors(answerErrors, emailError ? "invalid_email" : undefined);
          } else if (code === 401 || code === 403) {
            // Signed out or no longer allowed: reload the context, which shows the reason.
            await refetch();
          } else if (code === 409) {
            // `version_outdated`: the form was published again; otherwise the respondent is
            // blocked (e.g. `already_responded`) and the reloaded context unmounts this form.
            const outdated =
              firstErrorCode((error as APIError).data) === "version_outdated";
            const fresh = await refetch();
            if (outdated && fresh?.can_respond) {
              setDrafts((current) =>
                keepCompatibleDrafts(
                  questions,
                  fresh.schema.questions ?? [],
                  current,
                ),
              );
              setOutdated(true);
            }
          } else if (code === 429) {
            toast(t("respond.too_many_attempts"), VariantType.ERROR);
          } else {
            toast(errorToString(error), VariantType.ERROR);
          }
        },
      },
    );
  };

  return (
    <form
      ref={formRef}
      className="forms__respond-form"
      onSubmit={onSubmit}
      noValidate
    >
      {data.schema.settings?.collect_email === "verified" &&
        data.user_email && (
          <p className="forms__respond-who">
            {t("respond.email_verified", { email: data.user_email })}
          </p>
        )}
      {outdated && (
        <div className="forms__respond-alert" role="status">
          {t("respond.outdated")}
        </div>
      )}
      {formError && (
        <div
          className="forms__respond-alert forms__respond-alert--error"
          role="alert"
        >
          {formError}
        </div>
      )}
      {errorCount > 0 && (
        <div
          className="forms__respond-alert forms__respond-alert--error"
          role="alert"
        >
          {t("respond.errors_summary", { count: errorCount })}
        </div>
      )}

      {askEmail && (
        <div
          className={`forms__respond-question${emailError ? " forms__respond-question--error" : ""}`}
        >
          <label className="forms__respond-label" htmlFor={EMAIL_ID}>
            {t("respond.your_email")}
            <span className="forms__respond-req" aria-hidden="true">
              {" *"}
            </span>
          </label>
          <input
            className="forms__respond-input"
            id={EMAIL_ID}
            name="respondent_email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            aria-required
            aria-invalid={emailError ? true : undefined}
            aria-describedby={emailError ? `${EMAIL_ID}_error` : undefined}
          />
          {emailError && (
            <p className="forms__respond-error" id={`${EMAIL_ID}_error`}>
              <span className="material-icons" aria-hidden="true">
                error_outline
              </span>
              {t(`respond.errors.${emailError}`)}
            </p>
          )}
        </div>
      )}

      {questions.map((question) => (
        <QuestionField
          key={question.id}
          question={question}
          draft={drafts[question.id]}
          error={errors[question.id]}
          onChange={(draft) => {
            setDrafts((current) => ({ ...current, [question.id]: draft }));
            if (errors[question.id]) {
              setErrors((current) => {
                const rest = { ...current };
                delete rest[question.id];
                return rest;
              });
            }
          }}
        />
      ))}

      {/* Honeypot: off-screen (not display:none, bots skip nothing), humans never see it. */}
      {!preview && (
        <div className="forms__respond-hp" aria-hidden="true">
          <label>
            Leave this field empty
            <input
              type="text"
              name="hp_trap"
              tabIndex={-1}
              autoComplete="off"
              value={hpTrap}
              onChange={(e) => setHpTrap(e.target.value)}
            />
          </label>
        </div>
      )}

      <div className="forms__respond-submit">
        {settings.privacy_notice && (
          <p className="forms__respond-help">{settings.privacy_notice}</p>
        )}
        {askCopy && (
          <label className="forms__respond-choice">
            <input
              type="checkbox"
              checked={sendCopy}
              onChange={(e) => setSendCopy(e.target.checked)}
            />
            <span>{t("respond.send_copy")}</span>
          </label>
        )}
        <div>
          <Button type="submit" disabled={submit.isPending}>
            {onGetLink ? t("respond.preview.get_link") : t("respond.submit")}
          </Button>
        </div>
      </div>
    </form>
  );
};

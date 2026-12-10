import Link from "next/link";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button, Spinner } from "@gouvfr-lasuite/ui-components";
import { APIError } from "@/features/api/APIError";
import { authUrl } from "@/features/auth/authUrl";
import { formatDateTime } from "@/features/forms/utils/responseState";
import { usePublicForm } from "../api/hooks";
import { PublicForm, PublicQuestion, RespondReason } from "../api/types";
import { Drafts } from "../utils/answers";
import { RespondForm } from "./RespondForm";
import { RespondHeader, RespondShell } from "./RespondShell";

const Notice = ({
  icon,
  children,
}: {
  icon: string;
  children: React.ReactNode;
}) => (
  <div className="forms__respond-alert" role="status">
    <span className="material-icons" aria-hidden="true">
      {icon}
    </span>
    <div>{children}</div>
  </div>
);

const Blocked = ({ data }: { data: PublicForm }) => {
  const { t, i18n } = useTranslation();
  const reason = data.reason as RespondReason;
  if (reason === "login_required") {
    return (
      <Notice icon="lock">
        <p>{t("respond.reason.login_required")}</p>
        <Button
          // `_top`: sign-in pages refuse to render inside an iframe.
          onClick={() => window.open(authUrl().href, "_top")}
        >
          {t("respond.sign_in")}
        </Button>
      </Notice>
    );
  }
  if (reason === "not_yet_open") {
    return (
      <Notice icon="schedule">
        {t("respond.reason.not_yet_open", {
          date: data.opens_at
            ? formatDateTime(data.opens_at, i18n.language)
            : "",
        })}
      </Notice>
    );
  }
  if (reason === "closed") {
    // The message of the author, else one that says why (deadline, limit) when it is known.
    const why =
      data.closed_reason === "schedule" || data.closed_reason === "full"
        ? t(`respond.reason.closed_${data.closed_reason}`)
        : t("respond.reason.closed");
    return <Notice icon="lock">{data.closed_message || why}</Notice>;
  }
  return <Notice icon="lock">{t(`respond.reason.${reason}`)}</Notice>;
};

const PreviewBanner = ({
  backHref,
  prefill,
}: {
  backHref: string;
  prefill?: boolean;
}) => {
  const { t } = useTranslation();
  return (
    <div className="forms__respond-preview" role="status">
      <span className="material-icons" aria-hidden="true">
        visibility
      </span>
      <span className="forms__respond-preview__text">
        {prefill
          ? t("respond.preview.prefill_banner")
          : t("respond.preview.banner")}
      </span>
      <Link href={backHref} className="forms__respond-preview__back">
        {t("respond.preview.back")}
      </Link>
    </div>
  );
};

type RespondPageProps = {
  slug?: string | undefined;
  /** Editor preview: respond data built from the draft; nothing is fetched or submitted. */
  preview?: {
    data: PublicForm;
    backHref: string;
    /** Prefill mode: collects answers to build a pre-filled link instead of submitting. */
    onGetLink?: (questions: PublicQuestion[], drafts: Drafts) => void;
  };
};

export const RespondPage = ({ slug, preview }: RespondPageProps) => {
  const { t } = useTranslation();
  const live = usePublicForm(preview ? undefined : slug);
  const { error, isPending, refetch } = live;
  const data = preview ? preview.data : live.data;
  const [confirmation, setConfirmation] = useState<string | null>(null);
  // Bumped to remount the form (and drop its answers) for "Submit another response".
  const [round, setRound] = useState(0);

  if (!preview && (!slug || (isPending && !error))) {
    return (
      <RespondShell>
        <div className="forms__respond-center">
          <Spinner size="xl" />
        </div>
      </RespondShell>
    );
  }

  if (error || !data) {
    const notFound = error instanceof APIError && error.code === 404;
    return (
      <RespondShell>
        <RespondHeader
          title={notFound ? t("respond.not_found") : t("api.error.unexpected")}
        />
        {notFound && (
          <p className="forms__respond-help">{t("respond.not_found_help")}</p>
        )}
      </RespondShell>
    );
  }

  const { schema, can_respond: canRespond } = data;

  if (confirmation !== null) {
    return (
      <RespondShell>
        {preview && (
          <PreviewBanner
            backHref={preview.backHref}
            prefill={!!preview.onGetLink}
          />
        )}
        <header className="forms__respond-head forms__respond-head--done">
          <span className="forms__respond-done-icon" aria-hidden="true">
            <span className="material-icons">check</span>
          </span>
          <h1>{schema.title}</h1>
          <p role="status">{confirmation || t("respond.recorded")}</p>
          {schema.settings?.allow_submit_another !== false && (
            <div>
              <Button
                color="neutral"
                variant="secondary"
                onClick={() => {
                  setConfirmation(null);
                  setRound((n) => n + 1);
                }}
              >
                {t("respond.submit_another")}
              </Button>
            </div>
          )}
        </header>
      </RespondShell>
    );
  }

  return (
    <RespondShell>
      {preview && (
        <PreviewBanner
          backHref={preview.backHref}
          prefill={!!preview.onGetLink}
        />
      )}
      <RespondHeader
        title={schema.title}
        description={canRespond ? schema.description : undefined}
        showRequired={
          canRespond && (schema.questions ?? []).some((q) => q.required)
        }
      />
      {canRespond ? (
        <RespondForm
          key={round}
          slug={slug ?? ""}
          data={data}
          preview={!!preview}
          onGetLink={preview?.onGetLink}
          refetch={async () => (preview ? data : (await refetch()).data)}
          onSubmitted={(c) => setConfirmation(c.confirmation_message)}
        />
      ) : (
        <Blocked data={data} />
      )}
    </RespondShell>
  );
};

import { useRouter } from "next/router";
import { useTranslation } from "react-i18next";
import { Button, Spinner } from "@gouvfr-lasuite/ui-components";
import {
  RespondHeader,
  RespondShell,
} from "@/features/respond/components/RespondShell";
import { useMutationUnsubscribe, useUnsubscribeInfo } from "../api/hooks";

const Confirm = ({ token, title }: { token: string; title: string }) => {
  const { t } = useTranslation();
  const mutation = useMutationUnsubscribe(token);

  if (mutation.isSuccess) {
    return (
      <>
        <RespondHeader title={t("unsubscribe.done_title")} />
        <p className="forms__respond-help" role="status">
          {t("unsubscribe.done", { title })}
        </p>
      </>
    );
  }
  return (
    <>
      <RespondHeader title={t("unsubscribe.title", { title })} />
      <p className="forms__respond-help">{t("unsubscribe.help")}</p>
      {mutation.isError && (
        <div
          className="forms__respond-alert forms__respond-alert--error"
          role="alert"
        >
          {t("unsubscribe.invalid")}
        </div>
      )}
      <div>
        <Button disabled={mutation.isPending} onClick={() => mutation.mutate()}>
          {t("unsubscribe.button")}
        </Button>
      </div>
    </>
  );
};

/** Public page opened from the link of a notification email: the signed token is the credential. */
export const UnsubscribePage = () => {
  const { t } = useTranslation();
  const { query, isReady } = useRouter();
  const token = typeof query.t === "string" ? query.t : undefined;
  const info = useUnsubscribeInfo(token);

  return (
    <RespondShell>
      {!isReady || (token && info.isPending) ? (
        <div className="forms__respond-center">
          <Spinner size="xl" />
        </div>
      ) : info.data && token ? (
        <Confirm token={token} title={info.data.form_title} />
      ) : (
        <>
          <RespondHeader title={t("unsubscribe.invalid_title")} />
          <p className="forms__respond-help">{t("unsubscribe.invalid")}</p>
        </>
      )}
    </RespondShell>
  );
};

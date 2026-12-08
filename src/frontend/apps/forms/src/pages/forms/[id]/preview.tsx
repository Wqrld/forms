import { useRouter } from "next/router";
import { useEffect, useMemo, useState } from "react";
import { redirect } from "@/features/api/fetchApi";
import { useAuth } from "@/features/auth/Auth";
import { useForm } from "@/features/forms/api/hooks";
import { GlobalLayout } from "@/features/layouts/components/global/GlobalLayout";
import { PrefillLinkModal } from "@/features/respond/components/PrefillLinkModal";
import { RespondPage } from "@/features/respond/components/RespondPage";
import { PublicQuestion } from "@/features/respond/api/types";
import { Drafts } from "@/features/respond/utils/answers";
import { buildPrefillUrl } from "@/features/respond/utils/prefill";
import { draftToRespondForm } from "@/features/respond/utils/preview";
import { respondUrl } from "@/features/send/utils";
import { SpinnerPage } from "@/features/ui/components/spinner/SpinnerPage";

/**
 * Editor preview: the current draft rendered by the respond page itself, without recording
 * anything. With `?prefill=1` it collects answers and builds a pre-filled link instead of
 * submitting. Needs a signed-in editor; no app header, like the real respond page.
 */
export default function FormPreviewPage() {
  const { query } = useRouter();
  const { user } = useAuth();
  const id = typeof query.id === "string" ? query.id : undefined;
  const prefill = query.prefill === "1";
  const { data: form } = useForm(user ? id : undefined);
  const data = useMemo(() => (form ? draftToRespondForm(form) : null), [form]);
  const [link, setLink] = useState<{ url: string; empty: boolean } | null>(
    null,
  );

  useEffect(() => {
    if (user === null) {
      redirect("/401");
    }
  }, [user]);

  if (!user || !form || !data) {
    return <SpinnerPage />;
  }

  const onGetLink = (questions: PublicQuestion[], drafts: Drafts) => {
    const base = respondUrl(window.location.origin, form.slug);
    const url = buildPrefillUrl(base, questions, drafts);
    setLink({ url, empty: url === base });
  };

  return (
    <>
      <RespondPage
        preview={{
          data,
          backHref: `/forms/${form.id}/edit`,
          onGetLink: prefill ? onGetLink : undefined,
        }}
      />
      {link && (
        <PrefillLinkModal
          url={link.url}
          empty={link.empty}
          unpublishedChanges={form.has_unpublished_changes}
          onClose={() => setLink(null)}
        />
      )}
    </>
  );
}

FormPreviewPage.getLayout = (page: React.ReactElement) => (
  <GlobalLayout>{page}</GlobalLayout>
);

import { useRouter } from "next/router";
import { useEffect, useMemo } from "react";
import { redirect } from "@/features/api/fetchApi";
import { useAuth } from "@/features/auth/Auth";
import { useForm } from "@/features/forms/api/hooks";
import { GlobalLayout } from "@/features/layouts/components/global/GlobalLayout";
import { RespondPage } from "@/features/respond/components/RespondPage";
import { draftToRespondForm } from "@/features/respond/utils/preview";
import { SpinnerPage } from "@/features/ui/components/spinner/SpinnerPage";

/**
 * Editor preview: the current draft rendered by the respond page itself, without recording
 * anything. Needs a signed-in editor; no app header, like the real respond page.
 */
export default function FormPreviewPage() {
  const { query } = useRouter();
  const { user } = useAuth();
  const id = typeof query.id === "string" ? query.id : undefined;
  const { data: form } = useForm(user ? id : undefined);
  const data = useMemo(() => (form ? draftToRespondForm(form) : null), [form]);

  useEffect(() => {
    if (user === null) {
      redirect("/401");
    }
  }, [user]);

  if (!user || !form || !data) {
    return <SpinnerPage />;
  }
  return <RespondPage preview={{ data, backHref: `/forms/${form.id}/edit` }} />;
}

FormPreviewPage.getLayout = (page: React.ReactElement) => (
  <GlobalLayout>{page}</GlobalLayout>
);

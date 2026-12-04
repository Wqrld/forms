import { useRouter } from "next/router";
import { useForm } from "@/features/forms/api/hooks";
import { getFormLayout } from "@/features/layouts/components/form/FormLayout";
import { ResponsesPage } from "@/features/responses/components/ResponsesPage";

export default function FormResponsesPage() {
  const router = useRouter();
  const id = typeof router.query.id === "string" ? router.query.id : undefined;
  const { data: form } = useForm(id);
  return form ? <ResponsesPage form={form} /> : null;
}

FormResponsesPage.getLayout = getFormLayout;

import { useRouter } from "next/router";
import { Editor } from "@/features/editor/components/Editor";
import { useForm } from "@/features/forms/api/hooks";
import { getFormLayout } from "@/features/layouts/components/form/FormLayout";

export default function FormEditPage() {
  const { query } = useRouter();
  const id = typeof query.id === "string" ? query.id : undefined;
  const { data: form } = useForm(id);
  return form ? <Editor form={form} /> : null;
}

FormEditPage.getLayout = getFormLayout;

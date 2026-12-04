import { useRouter } from "next/router";
import { useForm } from "@/features/forms/api/hooks";
import { getFormLayout } from "@/features/layouts/components/form/FormLayout";
import { SettingsPage } from "@/features/settings/components/SettingsPage";

export default function FormSettingsPage() {
  const router = useRouter();
  const id = typeof router.query.id === "string" ? router.query.id : undefined;
  const { data: form } = useForm(id);
  return form ? <SettingsPage form={form} /> : null;
}

FormSettingsPage.getLayout = getFormLayout;

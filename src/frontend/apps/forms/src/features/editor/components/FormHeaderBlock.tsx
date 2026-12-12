import { useRouter } from "next/router";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useMutationUpdateForm } from "@/features/forms/api/hooks";
import { Form } from "@/features/forms/api/types";
import { useDebouncedField } from "../hooks/useDebouncedField";
import { useDraftConflictHandler } from "../hooks/useQuestionDrafts";
import { AutoTextarea } from "./AutoTextarea";

/** Title and description of the form, saved ~800ms after the last keystroke. */
export const FormHeaderBlock = ({
  form,
  readOnly,
}: {
  form: Form;
  readOnly: boolean;
}) => {
  const { t } = useTranslation();
  const router = useRouter();
  // `?new=1` comes from the "New form" button: select the default title to type over it.
  const [isNew] = useState(() => router.query.new === "1");
  useEffect(() => {
    if (router.query.new) {
      const query = { ...router.query };
      delete query.new;
      router.replace({ pathname: router.pathname, query }, undefined, {
        shallow: true,
      });
    }
  }, [router]);
  const update = useMutationUpdateForm();
  const onConflict = useDraftConflictHandler(form.id);

  const saver = (field: "title" | "description") => (value: string) => {
    // The backend refuses a blank title: never send one.
    if (field === "title" && value.trim() === "") {
      return;
    }
    update.mutateAsync({ id: form.id, [field]: value }).catch(onConflict);
  };

  const [title, setTitle, , resetTitle] = useDebouncedField(
    form.title,
    saver("title"),
  );
  const [description, setDescription] = useDebouncedField(
    form.description,
    saver("description"),
  );

  return (
    <header className="forms__editor__header">
      <AutoTextarea
        className="forms__editor__title"
        value={title}
        readOnly={readOnly}
        selectOnMount={isNew && !readOnly}
        placeholder={t("form.untitled")}
        aria-label={t("form.title_label")}
        maxLength={255}
        onBlur={() => {
          if (title.trim() === "") {
            resetTitle(form.title);
          }
        }}
        onChange={(event) => setTitle(event.target.value.replace(/\n/g, " "))}
      />
      <AutoTextarea
        className="forms__editor__description"
        value={description}
        readOnly={readOnly}
        placeholder={t("editor.form_description_placeholder")}
        aria-label={t("editor.form_description")}
        onChange={(event) => setDescription(event.target.value)}
      />
    </header>
  );
};

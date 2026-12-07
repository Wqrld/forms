import { Form } from "@/features/forms/api/types";
import { PublicForm, PublicSettings } from "../api/types";

/**
 * Respond-page data built from the current draft of a form, so the editor preview goes through
 * the very same rendering code as the published page. The version is a placeholder: a preview
 * never submits anything.
 */
export const draftToRespondForm = (form: Form): PublicForm => {
  const settings = form.settings as PublicSettings;
  return {
    version: form.current_version ?? 0,
    schema: {
      title: form.title,
      description: form.description || undefined,
      settings: {
        collect_email: settings.collect_email,
        send_respondent_copy: settings.send_respondent_copy,
        limit_one_response: settings.limit_one_response,
        confirmation_message: settings.confirmation_message,
        allow_submit_another: settings.allow_submit_another,
        privacy_notice: settings.privacy_notice,
      },
      questions: [...form.questions].sort((a, b) => a.position - b.position),
    },
    can_respond: true,
    reason: null,
  };
};

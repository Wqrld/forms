import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { useToastProvider, VariantType } from "@gouvfr-lasuite/ui-components";
import { useTranslation } from "react-i18next";
import { isDraftConflict } from "@/features/forms/api/formsApi";
import { formKeys, useMutationUpdateQuestion } from "@/features/forms/api/hooks";
import { Question, QuestionInput } from "@/features/forms/api/types";
import { isSavable } from "../utils/questions";
import { SAVE_DELAY_MS } from "./useDebouncedField";

type Drafts = Record<string, QuestionInput>;

/** Toast + reload when the draft was modified elsewhere (412). */
export const useDraftConflictHandler = (formId: string) => {
  const { t } = useTranslation();
  const { toast } = useToastProvider();
  const queryClient = useQueryClient();
  return useCallback(
    (error: unknown) => {
      if (isDraftConflict(error)) {
        toast(t("editor.conflict"), VariantType.WARNING);
        queryClient.invalidateQueries({ queryKey: formKeys.detail(formId) });
      }
    },
    [formId, queryClient, t, toast],
  );
};

/**
 * Local edits of the questions, saved per question ~800ms after the last change (or at once
 * with `immediate`). `merge(question)` returns the question with its local edits applied, so the
 * fields being edited are never clobbered by a cache refresh.
 */
export const useQuestionDrafts = (formId: string) => {
  const [drafts, setDrafts] = useState<Drafts>({});
  const draftsRef = useRef<Drafts>({});
  const timers = useRef<Record<string, ReturnType<typeof setTimeout>>>({});
  const update = useMutationUpdateQuestion();
  const onConflict = useDraftConflictHandler(formId);
  const mutate = update.mutateAsync;

  const setAll = useCallback((next: Drafts) => {
    draftsRef.current = next;
    setDrafts(next);
  }, []);

  const drop = useCallback(
    (id: string, sent: QuestionInput | null) => {
      const current = { ...draftsRef.current };
      const draft = current[id];
      if (draft) {
        const rest = Object.fromEntries(
          Object.entries(draft).filter(
            ([key, value]) =>
              !sent || sent[key as keyof QuestionInput] !== value,
          ),
        );
        if (Object.keys(rest).length) {
          current[id] = rest;
        } else {
          delete current[id];
        }
        setAll(current);
      }
    },
    [setAll],
  );

  const send = useCallback(
    (id: string) => {
      clearTimeout(timers.current[id]);
      const patch = draftsRef.current[id];
      if (!patch || !isSavable(patch as Partial<Question>)) {
        return;
      }
      mutate({ formId, questionId: id, ...patch })
        .then(() => drop(id, patch))
        .catch((error) => {
          drop(id, null);
          onConflict(error);
        });
    },
    [drop, formId, mutate, onConflict],
  );

  const edit = useCallback(
    (id: string, patch: QuestionInput, immediate = false) => {
      setAll({ ...draftsRef.current, [id]: { ...draftsRef.current[id], ...patch } });
      clearTimeout(timers.current[id]);
      if (immediate) {
        send(id);
      } else {
        timers.current[id] = setTimeout(() => send(id), SAVE_DELAY_MS);
      }
    },
    [send, setAll],
  );

  const merge = useCallback(
    (question: Question): Question => ({ ...question, ...drafts[question.id] }),
    [drafts],
  );

  // Send the pending edits when leaving the editor.
  const sendRef = useRef(send);
  sendRef.current = send;
  useEffect(() => {
    const pending = timers.current;
    return () => {
      Object.keys(draftsRef.current).forEach((id) => {
        clearTimeout(pending[id]);
        sendRef.current(id);
      });
    };
  }, []);

  return { edit, merge, hasPending: Object.keys(drafts).length > 0 };
};

import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { useToastProvider, VariantType } from "@gouvfr-lasuite/ui-components";
import { useTranslation } from "react-i18next";
import { APIError, errorToString } from "@/features/api/APIError";
import { isDraftConflict } from "@/features/forms/api/formsApi";
import {
  formKeys,
  useMutationUpdateQuestion,
} from "@/features/forms/api/hooks";
import { Question, QuestionInput } from "@/features/forms/api/types";
import { isSavable } from "../utils/questions";
import { registerFlusher } from "./flushRegistry";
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
  // Message of the last refused save of a question, shown on its block.
  const [errors, setErrors] = useState<Record<string, string>>({});
  // Error code (`key_taken`, `invalid_key`) of the last refused key of a question.
  const [keyErrors, setKeyErrors] = useState<Record<string, string>>({});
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
        return Promise.resolve();
      }
      return mutate({ formId, questionId: id, ...patch })
        .then(() => drop(id, patch))
        .catch((error) => {
          const code = error instanceof APIError ? error.code : 0;
          if (code === 412 || code === 404) {
            // Outdated or gone: the server version wins (the form is refetched on 412).
            drop(id, null);
            onConflict(error);
            return;
          }
          const keyCode =
            code === 400
              ? (
                  (error as APIError).data as {
                    errors?: { attr?: string; code?: string }[];
                  }
                )?.errors?.find((e) => e.attr === "key")?.code
              : undefined;
          if (keyCode) {
            // The field keeps the typed text; the rest of the patch is not blocked by it.
            setKeyErrors((current) => ({ ...current, [id]: keyCode }));
            drop(id, { key: patch.key });
            return;
          }
          // Refused (e.g. 400): keep the local draft, show why, retry on the next edit.
          setErrors((current) => ({ ...current, [id]: errorToString(error) }));
        });
    },
    [drop, formId, mutate, onConflict],
  );

  const edit = useCallback(
    (id: string, patch: QuestionInput, immediate = false) => {
      setAll({
        ...draftsRef.current,
        [id]: { ...draftsRef.current[id], ...patch },
      });
      setErrors((current) => {
        if (!(id in current)) {
          return current;
        }
        const rest = { ...current };
        delete rest[id];
        return rest;
      });
      if ("key" in patch) {
        setKeyErrors((current) => {
          const rest = { ...current };
          delete rest[id];
          return rest;
        });
      }
      clearTimeout(timers.current[id]);
      if (immediate) {
        send(id);
      } else {
        timers.current[id] = setTimeout(() => send(id), SAVE_DELAY_MS);
      }
    },
    [send, setAll],
  );

  /** Forget the pending edits of a question (it is being deleted). */
  const discard = useCallback(
    (id: string) => {
      clearTimeout(timers.current[id]);
      const current = { ...draftsRef.current };
      delete current[id];
      setAll(current);
      setErrors((previous) => {
        const rest = { ...previous };
        delete rest[id];
        return rest;
      });
    },
    [setAll],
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

  // Publish flushes the pending edits first.
  useEffect(
    () =>
      registerFlusher(() =>
        Promise.allSettled(
          Object.keys(draftsRef.current).map((id) => sendRef.current(id)),
        ),
      ),
    [],
  );

  return {
    edit,
    merge,
    discard,
    errors,
    keyErrors,
    hasPending: Object.keys(drafts).length > 0,
  };
};

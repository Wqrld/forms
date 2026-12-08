import { Button, useModals } from "@gouvfr-lasuite/ui-components";
import { DragEvent, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  useMutationCreateQuestion,
  useMutationDeleteQuestion,
  useMutationDuplicateQuestion,
  useMutationReorderQuestions,
} from "@/features/forms/api/hooks";
import { Form, Question, QuestionType } from "@/features/forms/api/types";
import {
  useDraftConflictHandler,
  useQuestionDrafts,
} from "../hooks/useQuestionDrafts";
import {
  configForTypeChange,
  defaultConfig,
  moveItem,
  questionNumbers,
} from "../utils/questions";
import { FormHeaderBlock } from "./FormHeaderBlock";
import { PropertiesPanel } from "./PropertiesPanel";
import { QuestionBlock } from "./QuestionBlock";
import { TypePicker } from "./TypePicker";

/** Docs-like editor: form header, one block per question, properties panel on the right. */
export const Editor = ({ form }: { form: Form }) => {
  const { t } = useTranslation();
  const modals = useModals();
  const readOnly = !form.abilities.update;
  const { edit, merge, discard, errors, keyErrors } = useQuestionDrafts(
    form.id,
  );
  const onConflict = useDraftConflictHandler(form.id);
  const create = useMutationCreateQuestion();
  const remove = useMutationDeleteQuestion();
  const duplicate = useMutationDuplicateQuestion();
  const reorder = useMutationReorderQuestions();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [dragId, setDragId] = useState<string | null>(null);
  const [overId, setOverId] = useState<string | null>(null);

  const questions = useMemo(
    () =>
      [...form.questions].sort((a, b) => a.position - b.position).map(merge),
    [form.questions, merge],
  );
  const numbers = useMemo(() => questionNumbers(questions), [questions]);
  const selected = questions.find((q) => q.id === selectedId) ?? null;

  const addQuestion = (type: QuestionType, position: number) =>
    create.mutate(
      {
        formId: form.id,
        type,
        position,
        title: "",
        config: defaultConfig(type, t("editor.option_n", { n: 1 })),
      },
      { onSuccess: (q) => setSelectedId(q.id), onError: onConflict },
    );

  const moveTo = (id: string, to: number) => {
    const ids = questions.map((q) => q.id);
    const next = moveItem(ids, ids.indexOf(id), to);
    if (next !== ids) {
      reorder.mutate({ formId: form.id, order: next }, { onError: onConflict });
    }
  };

  const doDelete = async (question: Question) => {
    if (form.response_count > 0) {
      const decision = await modals.deleteConfirmationModal({
        title: t("editor.delete.title"),
        children: t("editor.delete.description"),
      });
      if (decision !== "delete") {
        return;
      }
    }
    if (selectedId === question.id) {
      setSelectedId(null);
    }
    discard(question.id);
    remove.mutate(
      { formId: form.id, questionId: question.id },
      { onError: onConflict },
    );
  };

  const actionsFor = (question: Question, index: number) => ({
    onDuplicate: () =>
      duplicate.mutate(
        { formId: form.id, questionId: question.id },
        { onSuccess: (q) => setSelectedId(q.id), onError: onConflict },
      ),
    onDelete: () => doDelete(question),
    onMoveUp: index > 0 ? () => moveTo(question.id, index - 1) : undefined,
    onMoveDown:
      index < questions.length - 1
        ? () => moveTo(question.id, index + 1)
        : undefined,
  });

  const changeType = (question: Question, type: QuestionType) => {
    if (type === question.type) {
      return;
    }
    edit(
      question.id,
      {
        type,
        config: configForTypeChange(
          question.type,
          type,
          question.config,
          t("editor.option_n", { n: 1 }),
        ),
        validation: null,
        ...(type === "text_block" ? { required: false } : {}),
      },
      true,
    );
  };

  const dragProps = (question: Question, index: number) => ({
    isDragOver:
      dragId !== null && overId === question.id && dragId !== question.id,
    onDragStart: (event: DragEvent<HTMLElement>) => {
      setDragId(question.id);
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", question.id);
      const block = event.currentTarget.closest(".forms__block");
      if (block) {
        event.dataTransfer.setDragImage(block, 0, 0);
      }
    },
    onDragEnd: () => {
      setDragId(null);
      setOverId(null);
    },
    onDragOver: (event: DragEvent<HTMLElement>) => {
      if (dragId) {
        event.preventDefault();
        setOverId(question.id);
      }
    },
    onDrop: (event: DragEvent<HTMLElement>) => {
      event.preventDefault();
      if (dragId && dragId !== question.id) {
        moveTo(dragId, index);
      }
      setDragId(null);
      setOverId(null);
    },
  });

  return (
    <div className="forms__editor">
      <div
        className="forms__editor__canvas"
        onClick={() => setSelectedId(null)}
      >
        <div
          className="forms__editor__doc"
          onClick={(event) => event.stopPropagation()}
        >
          <FormHeaderBlock form={form} readOnly={readOnly} />
          <div className="forms__editor__blocks">
            {questions.map((question, index) => (
              <QuestionBlock
                key={question.id}
                question={question}
                number={numbers[question.id]}
                active={question.id === selectedId}
                readOnly={readOnly}
                saveError={errors[question.id]}
                actions={actionsFor(question, index)}
                drag={dragProps(question, index)}
                onSelect={() => setSelectedId(question.id)}
                onEdit={(patch) => edit(question.id, patch)}
                onAddAfter={(type) => addQuestion(type, index + 1)}
              />
            ))}
          </div>
          {!readOnly && (
            <div className="forms__editor__add">
              <TypePicker
                onPick={(type) => addQuestion(type, questions.length)}
              >
                {({ toggle }) => (
                  <Button
                    variant="secondary"
                    color="neutral"
                    icon={
                      <span className="material-icons" aria-hidden="true">
                        add
                      </span>
                    }
                    onClick={toggle}
                  >
                    {t("editor.add_question")}
                  </Button>
                )}
              </TypePicker>
              <span className="forms__editor__count">
                {t("editor.questions_count", {
                  count: Object.keys(numbers).length,
                })}
              </span>
            </div>
          )}
        </div>
      </div>
      <div className="forms__editor__side">
        <PropertiesPanel
          form={form}
          question={selected}
          number={selected ? numbers[selected.id] : undefined}
          readOnly={readOnly}
          keyError={selected ? keyErrors[selected.id] : undefined}
          actions={
            selected ? actionsFor(selected, questions.indexOf(selected)) : null
          }
          onEdit={(patch, immediate) =>
            selected && edit(selected.id, patch, immediate)
          }
          onChangeType={(type) => selected && changeType(selected, type)}
          onClose={() => setSelectedId(null)}
        />
      </div>
    </div>
  );
};

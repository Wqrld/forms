import {
  Button,
  useToastProvider,
  VariantType,
} from "@gouvfr-lasuite/ui-components";
import {
  DragEvent,
  Fragment,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useTranslation } from "react-i18next";
import {
  useMutationCreateQuestion,
  useMutationDeleteQuestion,
  useMutationDuplicateQuestion,
  useMutationReorderQuestions,
} from "@/features/forms/api/hooks";
import { Form, Question, QuestionType } from "@/features/forms/api/types";
import { usePersistedState } from "@/features/forms-explorer/hooks/usePersistedState";
import { useActiveQuestion } from "../hooks/useActiveQuestion";
import { buildOutline } from "../utils/outline";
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
import { OutlinePanel } from "./OutlinePanel";
import { FormHeaderBlock } from "./FormHeaderBlock";
import { InsertPoint } from "./InsertPoint";
import { PropertiesPanel } from "./PropertiesPanel";
import { QuestionBlock } from "./QuestionBlock";
import { TypePicker } from "./TypePicker";

const OUTLINE_KEY = "forms:editor-outline";
/** Below this width the outline is closed unless the author opened it. */
const OUTLINE_MIN_WIDTH = 1100;

const parseOutlineOpen = (raw: string | null) =>
  raw === null ? window.innerWidth >= OUTLINE_MIN_WIDTH : raw === "1";

/** Keyboard shortcuts leave these alone: they handle their own keys. */
const OWN_KEYS = '[role="dialog"], [role="menu"], [role="listbox"]';

const isTextField = (element: Element | null) =>
  !!element &&
  (element.matches("input, textarea, select") ||
    (element as HTMLElement).isContentEditable);

/** Docs-like editor: form header, one block per question, properties panel on the right. */
export const Editor = ({ form }: { form: Form }) => {
  const { t } = useTranslation();
  const { toast, dismissToast } = useToastProvider();
  const readOnly = !form.abilities.update;
  const { edit, merge, discard, errors, keyErrors } = useQuestionDrafts(
    form.id,
  );
  const onConflict = useDraftConflictHandler(form.id);
  const create = useMutationCreateQuestion();
  const remove = useMutationDeleteQuestion();
  const duplicate = useMutationDuplicateQuestion();
  const reorder = useMutationReorderQuestions();
  const [outlineOpen, setOutlineOpen] = usePersistedState<boolean>(
    OUTLINE_KEY,
    false,
    parseOutlineOpen,
    (open) => (open ? "1" : "0"),
  );
  const [selectedId, setSelectedIdState] = useState<string | null>(null);
  // Selected with the arrow keys: its title is not focused, so the arrows keep navigating.
  const [selectedByKeys, setSelectedByKeys] = useState(false);
  const setSelectedId = useCallback((id: string | null) => {
    setSelectedIdState(id);
    setSelectedByKeys(false);
  }, []);
  // Deleted questions stay hidden here for a few seconds, while the toast offers to undo.
  const [hidden, setHidden] = useState<ReadonlySet<string>>(new Set());
  const pendingDeletes = useRef(new Map<string, () => void>());
  const [focusId, setFocusId] = useState<string | null>(null);
  const clearFocus = useCallback(() => setFocusId(null), []);
  const [dragId, setDragId] = useState<string | null>(null);
  // Insertion slot under the pointer: 0 = before the first question, n = after the last.
  const [overSlot, setOverSlot] = useState<number | null>(null);

  const questions = useMemo(
    () =>
      [...form.questions]
        .filter((q) => !hidden.has(q.id))
        .sort((a, b) => a.position - b.position)
        .map(merge),
    [form.questions, merge, hidden],
  );
  const numbers = useMemo(() => questionNumbers(questions), [questions]);
  const outline = useMemo(
    () =>
      buildOutline(questions, numbers, {
        untitled: t("editor.untitled_question"),
        typeLabel: (type) => t(`editor.types.${type}`),
      }),
    [questions, numbers, t],
  );
  const activeId = useActiveQuestion(
    questions.map((q) => q.id),
    selectedId,
  );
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
      {
        onSuccess: (q) => {
          setSelectedId(q.id);
          setFocusId(q.id);
        },
        onError: onConflict,
      },
    );

  // Alt+Enter adds a question of the same type below the selected one, or at the end.
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (
        readOnly ||
        !event.altKey ||
        event.key !== "Enter" ||
        event.repeat ||
        create.isPending ||
        (event.target as Element).closest?.(OWN_KEYS)
      ) {
        return;
      }
      event.preventDefault();
      const type =
        selected && selected.type !== "text_block"
          ? selected.type
          : "short_text";
      addQuestion(
        type,
        selected ? questions.indexOf(selected) + 1 : questions.length,
      );
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  });

  // Escape leaves the field being edited (the question stays selected), then deselects it.
  // With a question selected and no field focused, Up/Down select the previous/next one.
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (
        !selectedId ||
        event.defaultPrevented ||
        event.altKey ||
        event.ctrlKey ||
        event.metaKey ||
        event.shiftKey ||
        (event.target as Element).closest?.(OWN_KEYS)
      ) {
        return;
      }
      const focused = document.activeElement;
      const block = document.querySelector(
        `[data-question-id="${selectedId}"]`,
      );
      if (event.key === "Escape") {
        event.preventDefault();
        if (focused instanceof HTMLElement && block?.contains(focused)) {
          focused.blur();
          setSelectedByKeys(true);
        } else {
          setSelectedId(null);
        }
        return;
      }
      if (
        (event.key !== "ArrowUp" && event.key !== "ArrowDown") ||
        isTextField(focused)
      ) {
        return;
      }
      const index = questions.findIndex((q) => q.id === selectedId);
      const next = questions[index + (event.key === "ArrowUp" ? -1 : 1)];
      event.preventDefault();
      if (next) {
        setSelectedIdState(next.id);
        setSelectedByKeys(true);
        document
          .querySelector(`[data-question-id="${next.id}"]`)
          ?.scrollIntoView({ block: "nearest" });
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  });

  // Leaving the editor carries out the deletions still waiting for their undo delay.
  useEffect(() => {
    const pending = pendingDeletes.current;
    return () => {
      pending.forEach((commit) => commit());
    };
  }, []);

  const moveTo = (id: string, to: number) => {
    const ids = questions.map((q) => q.id);
    const next = moveItem(ids, ids.indexOf(id), to);
    if (next !== ids) {
      reorder.mutate({ formId: form.id, order: next }, { onError: onConflict });
    }
  };

  const goTo = (id: string) => {
    setSelectedId(id);
    const block = document.querySelector(`[data-question-id="${id}"]`);
    if (block) {
      const reduced = window.matchMedia(
        "(prefers-reduced-motion: reduce)",
      ).matches;
      block.scrollIntoView({
        behavior: reduced ? "auto" : "smooth",
        block: "start",
      });
    }
  };

  const unhide = (id: string) =>
    setHidden((current) => {
      const next = new Set(current);
      next.delete(id);
      return next;
    });

  // The question disappears at once; the API call waits until the undo toast is gone, so an
  // undo keeps the same question (and the answers keyed by its id).
  const doDelete = (question: Question) => {
    const id = question.id;
    if (selectedId === id) {
      setSelectedId(null);
    }
    setHidden((current) => new Set(current).add(id));
    const commit = () => {
      if (!pendingDeletes.current.delete(id)) {
        return;
      }
      discard(id);
      remove.mutate(
        { formId: form.id, questionId: id },
        {
          onSettled: () => unhide(id),
          onError: onConflict,
        },
      );
    };
    pendingDeletes.current.set(id, commit);
    const toastId = toast(
      form.response_count > 0
        ? t("editor.delete.done_with_answers")
        : t("editor.delete.done"),
      VariantType.NEUTRAL,
      {
        actions: [
          {
            label: t("editor.delete.undo"),
            onClick: () => {
              pendingDeletes.current.delete(id);
              unhide(id);
              setSelectedId(id);
              dismissToast(toastId);
            },
          },
        ],
        onDelete: commit,
      },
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

  // Dropping in slot `slot` puts the dragged question before the one now at that index.
  const dropInSlot = (slot: number) => {
    const from = questions.findIndex((q) => q.id === dragId);
    if (from !== -1) {
      moveTo(questions[from].id, slot > from ? slot - 1 : slot);
    }
    setDragId(null);
    setOverSlot(null);
  };

  // A slot next to the dragged question would not move it: nothing to show.
  const showSlot = (slot: number) => {
    const from = questions.findIndex((q) => q.id === dragId);
    return (
      overSlot === slot && from !== -1 && slot !== from && slot !== from + 1
    );
  };

  // The gaps between blocks (and after the last) are drop targets too: releasing there used to
  // be ignored while the nearest block was still highlighted.
  const slotProps = (slot: number) => ({
    onDragOver: (event: DragEvent<HTMLElement>) => {
      if (dragId) {
        event.preventDefault();
        setOverSlot(slot);
      }
    },
    onDrop: (event: DragEvent<HTMLElement>) => {
      event.preventDefault();
      event.stopPropagation();
      dropInSlot(slot);
    },
  });

  const dragProps = (question: Question, index: number) => ({
    isDragOver: showSlot(index),
    isDragOverEnd: index === questions.length - 1 && showSlot(questions.length),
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
      setOverSlot(null);
    },
    // The upper half of a block means "before it", the lower half "after it".
    onDragOver: (event: DragEvent<HTMLElement>) => {
      if (dragId) {
        event.preventDefault();
        const rect = event.currentTarget.getBoundingClientRect();
        const after = event.clientY > rect.top + rect.height / 2;
        setOverSlot(index + (after ? 1 : 0));
      }
    },
    onDrop: (event: DragEvent<HTMLElement>) => {
      event.preventDefault();
      const rect = event.currentTarget.getBoundingClientRect();
      const after = event.clientY > rect.top + rect.height / 2;
      dropInSlot(index + (after ? 1 : 0));
    },
  });

  return (
    <div className="forms__editor">
      {outlineOpen ? (
        <div className="forms__editor__outline">
          <OutlinePanel
            formTitle={form.title}
            items={outline}
            activeId={activeId}
            onMove={readOnly ? undefined : moveTo}
            onSelect={goTo}
            onAdd={
              readOnly
                ? undefined
                : (type) => addQuestion(type, questions.length)
            }
            onHide={() => setOutlineOpen(false)}
          />
        </div>
      ) : (
        <button
          type="button"
          className="forms__editor__outline-open"
          aria-label={t("editor.outline.show")}
          title={t("editor.outline.show")}
          onClick={() => setOutlineOpen(true)}
        >
          <span className="material-icons" aria-hidden="true">
            format_list_bulleted
          </span>
        </button>
      )}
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
              <Fragment key={question.id}>
                {!readOnly && (
                  <div {...slotProps(index)}>
                    <InsertPoint onPick={(type) => addQuestion(type, index)} />
                  </div>
                )}
                <QuestionBlock
                  question={question}
                  number={numbers[question.id]}
                  active={question.id === selectedId}
                  focusTitle={question.id === focusId}
                  autoFocusTitle={!selectedByKeys}
                  onTitleFocused={clearFocus}
                  readOnly={readOnly}
                  saveError={errors[question.id]}
                  actions={actionsFor(question, index)}
                  drag={dragProps(question, index)}
                  onSelect={() => setSelectedId(question.id)}
                  onEdit={(patch, immediate) =>
                    edit(question.id, patch, immediate)
                  }
                  onAddAfter={(type) => addQuestion(type, index + 1)}
                />
              </Fragment>
            ))}
            {!readOnly && questions.length > 0 && (
              <div {...slotProps(questions.length)}>
                <InsertPoint
                  onPick={(type) => addQuestion(type, questions.length)}
                />
              </div>
            )}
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

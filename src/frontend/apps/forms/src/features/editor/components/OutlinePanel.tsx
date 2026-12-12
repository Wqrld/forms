import clsx from "clsx";
import { DragEvent, KeyboardEvent, useState } from "react";
import { useTranslation } from "react-i18next";
import { QuestionType } from "@/features/forms/api/types";
import { OutlineItem } from "../utils/outline";
import { TypePicker } from "./TypePicker";

type Props = {
  formTitle: string;
  items: OutlineItem[];
  activeId: string | null;
  /** Reordering by drag is offered only when set (editors, not viewers). */
  onMove?: (id: string, toIndex: number) => void;
  onSelect: (id: string) => void;
  /** Appends a question; not offered to viewers. */
  onAdd?: (type: QuestionType) => void;
  onHide: () => void;
};

/** Left panel of the editor: the form title and one row per block, like the Docs outline. */
export const OutlinePanel = ({
  formTitle,
  items,
  activeId,
  onMove,
  onSelect,
  onAdd,
  onHide,
}: Props) => {
  const { t } = useTranslation();
  const [dragId, setDragId] = useState<string | null>(null);
  const [overId, setOverId] = useState<string | null>(null);

  const endDrag = () => {
    setDragId(null);
    setOverId(null);
  };

  const dragProps = (item: OutlineItem, index: number) =>
    onMove
      ? {
          draggable: true,
          onDragStart: (event: DragEvent<HTMLElement>) => {
            setDragId(item.id);
            event.dataTransfer.effectAllowed = "move";
            event.dataTransfer.setData("text/plain", item.id);
          },
          onDragEnd: endDrag,
          onDragOver: (event: DragEvent<HTMLElement>) => {
            if (dragId) {
              event.preventDefault();
              setOverId(item.id);
            }
          },
          onDrop: (event: DragEvent<HTMLElement>) => {
            event.preventDefault();
            if (dragId && dragId !== item.id) {
              onMove(dragId, index);
            }
            endDrag();
          },
        }
      : {};

  // Alt+↑/↓ moves the focused row, the keyboard counterpart of the drag.
  const onKeyDown = (
    event: KeyboardEvent<HTMLElement>,
    item: OutlineItem,
    index: number,
  ) => {
    if (!onMove || !event.altKey) {
      return;
    }
    const to =
      event.key === "ArrowUp"
        ? index - 1
        : event.key === "ArrowDown"
          ? index + 1
          : -1;
    if (to >= 0 && to < items.length) {
      event.preventDefault();
      onMove(item.id, to);
    }
  };

  return (
    <nav className="forms__outline" aria-label={t("editor.outline.label")}>
      <div className="forms__outline__head">
        <h2 className="forms__outline__heading">{t("editor.outline.title")}</h2>
        <button
          type="button"
          className="forms__outline__toggle"
          aria-label={t("editor.outline.hide")}
          title={t("editor.outline.hide")}
          onClick={onHide}
        >
          <span className="material-icons" aria-hidden="true">
            first_page
          </span>
        </button>
      </div>
      <p className="forms__outline__form" title={formTitle}>
        {formTitle}
      </p>
      {items.length === 0 ? (
        <p className="forms__outline__empty">{t("editor.outline.empty")}</p>
      ) : (
        <ol className="forms__outline__list">
          {items.map((item, index) => (
            <li
              key={item.id}
              className={clsx("forms__outline__item", {
                "forms__outline__item--drop":
                  dragId !== null && overId === item.id && dragId !== item.id,
                "forms__outline__item--dragging": dragId === item.id,
              })}
              {...dragProps(item, index)}
            >
              <button
                type="button"
                className={clsx("forms__outline__link", {
                  "forms__outline__link--active": item.id === activeId,
                  "forms__outline__link--text": item.kind === "text_block",
                })}
                aria-current={item.id === activeId ? "location" : undefined}
                title={item.label}
                onClick={() => onSelect(item.id)}
                onKeyDown={(event) => onKeyDown(event, item, index)}
              >
                <span
                  className="forms__outline__num"
                  aria-hidden={item.number === undefined}
                >
                  {item.number ?? ""}
                </span>
                <span
                  className={clsx("forms__outline__label", {
                    "forms__outline__label--placeholder": item.placeholder,
                  })}
                >
                  {item.label}
                </span>
              </button>
            </li>
          ))}
        </ol>
      )}
      {onAdd && (
        <TypePicker onPick={onAdd}>
          {({ toggle }) => (
            <button
              type="button"
              className="forms__outline__add"
              onClick={toggle}
            >
              <span className="material-icons" aria-hidden="true">
                add
              </span>
              {t("editor.add_question")}
            </button>
          )}
        </TypePicker>
      )}
    </nav>
  );
};

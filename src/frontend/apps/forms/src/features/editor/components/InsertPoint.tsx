import clsx from "clsx";
import { useTranslation } from "react-i18next";
import { QuestionType } from "@/features/forms/api/types";
import { TypePicker } from "./TypePicker";

/** The gap above a block: hovering or focusing it offers to insert a question there. */
export const InsertPoint = ({
  onPick,
}: {
  onPick: (type: QuestionType) => void;
}) => {
  const { t } = useTranslation();
  return (
    <TypePicker onPick={onPick}>
      {({ toggle, isOpen }) => (
        <button
          type="button"
          className={clsx("forms__insert", { "forms__insert--open": isOpen })}
          aria-label={t("editor.insert_here")}
          title={t("editor.insert_here")}
          onClick={toggle}
        >
          <span
            className="forms__insert__plus material-icons"
            aria-hidden="true"
          >
            add
          </span>
        </button>
      )}
    </TypePicker>
  );
};

import { DropdownMenu } from "@gouvfr-lasuite/ui-components";
import { ReactNode, useState } from "react";
import { useTranslation } from "react-i18next";
import { QuestionType } from "@/features/forms/api/types";
import { QUESTION_TYPES } from "../utils/questions";

/** Menu of the question types; `children` is the trigger (a button). */
export const TypePicker = ({
  onPick,
  children,
}: {
  onPick: (type: QuestionType) => void;
  children: (props: { toggle: () => void; isOpen: boolean }) => ReactNode;
}) => {
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);
  return (
    <DropdownMenu
      isOpen={isOpen}
      onOpenChange={setIsOpen}
      options={QUESTION_TYPES.map(({ type, icon }) => ({
        label: t(`editor.types.${type}`),
        icon: (
          <span className="material-icons" aria-hidden="true">
            {icon}
          </span>
        ),
        callback: () => onPick(type),
      }))}
    >
      {children({ toggle: () => setIsOpen((open) => !open), isOpen })}
    </DropdownMenu>
  );
};

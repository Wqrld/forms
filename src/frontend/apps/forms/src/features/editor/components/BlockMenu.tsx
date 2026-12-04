import { Button, DropdownMenu } from "@gouvfr-lasuite/ui-components";
import { useState } from "react";
import { useTranslation } from "react-i18next";

export type BlockActions = {
  onDuplicate: () => void;
  onDelete: () => void;
  onMoveUp?: () => void;
  onMoveDown?: () => void;
};

const Icon = ({ name }: { name: string }) => (
  <span className="material-icons" aria-hidden="true">
    {name}
  </span>
);

/** The ⋯ menu of a block: duplicate, delete, move up / down (keyboard alternative to drag). */
export const BlockMenu = ({ actions }: { actions: BlockActions }) => {
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);
  return (
    <DropdownMenu
      isOpen={isOpen}
      onOpenChange={setIsOpen}
      options={[
        {
          label: t("editor.actions.move_up"),
          icon: <Icon name="arrow_upward" />,
          isDisabled: !actions.onMoveUp,
          callback: actions.onMoveUp,
        },
        {
          label: t("editor.actions.move_down"),
          icon: <Icon name="arrow_downward" />,
          isDisabled: !actions.onMoveDown,
          callback: actions.onMoveDown,
        },
        {
          label: t("editor.actions.duplicate"),
          icon: <Icon name="content_copy" />,
          callback: actions.onDuplicate,
        },
        { type: "separator" },
        {
          label: t("editor.actions.delete"),
          icon: <Icon name="delete" />,
          variant: "danger",
          callback: actions.onDelete,
        },
      ]}
    >
      <Button
        variant="tertiary"
        color="neutral"
        size="small"
        aria-label={t("editor.actions.menu")}
        icon={<Icon name="more_horiz" />}
        onClick={() => setIsOpen((open) => !open)}
      />
    </DropdownMenu>
  );
};

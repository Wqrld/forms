import { Button } from "@gouvfr-lasuite/ui-components";
import clsx from "clsx";
import { useTranslation } from "react-i18next";
import { ViewMode } from "../utils/view";

type Props = {
  viewMode: ViewMode;
  onViewModeChange: (mode: ViewMode) => void;
};

const VIEWS: { mode: ViewMode; icon: string }[] = [
  { mode: "list", icon: "view_list" },
  { mode: "grid", icon: "grid_view" },
];

/** List/grid switch. */
export const ExplorerToolbar = ({ viewMode, onViewModeChange }: Props) => {
  const { t } = useTranslation();
  return (
    <div className="forms__explorer__toolbar">
      <div
        className="forms__explorer__views"
        role="group"
        aria-label={t("explorer.view.label")}
      >
        {VIEWS.map(({ mode, icon }) => (
          <Button
            key={mode}
            variant="tertiary"
            color="neutral"
            size="small"
            className={clsx("forms__explorer__view-btn", {
              "forms__explorer__view-btn--active": viewMode === mode,
            })}
            aria-pressed={viewMode === mode}
            aria-label={t(`explorer.view.${mode}`)}
            title={t(`explorer.view.${mode}`)}
            icon={
              <span className="material-icons" aria-hidden="true">
                {icon}
              </span>
            }
            onClick={() => onViewModeChange(mode)}
          />
        ))}
      </div>
    </div>
  );
};

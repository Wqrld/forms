import { Button } from "@gouvfr-lasuite/ui-components";
import clsx from "clsx";
import { useTranslation } from "react-i18next";
import { ViewMode } from "../utils/view";

type Props = {
  viewMode: ViewMode;
  onViewModeChange: (mode: ViewMode) => void;
  infoOpen: boolean;
  onInfoToggle: () => void;
};

const VIEWS: { mode: ViewMode; icon: string }[] = [
  { mode: "list", icon: "view_list" },
  { mode: "grid", icon: "grid_view" },
];

/** List/grid switch and the toggle of the right information panel. */
export const ExplorerToolbar = ({
  viewMode,
  onViewModeChange,
  infoOpen,
  onInfoToggle,
}: Props) => {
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
      <Button
        variant="tertiary"
        color="neutral"
        size="small"
        className={clsx("forms__explorer__view-btn", {
          "forms__explorer__view-btn--active": infoOpen,
        })}
        aria-pressed={infoOpen}
        aria-label={t("explorer.info.toggle")}
        title={t("explorer.info.toggle")}
        icon={
          <span className="material-icons" aria-hidden="true">
            info
          </span>
        }
        onClick={onInfoToggle}
      />
    </div>
  );
};

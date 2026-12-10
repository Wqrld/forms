/** Content column + optional right panel, side by side (the panel overlays on narrow screens). */
export const ExplorerShell = ({
  children,
  panel,
}: {
  children: React.ReactNode;
  panel: React.ReactNode;
}) => (
  <div className="forms__explorer-shell">
    <div className="forms__explorer-shell__main">{children}</div>
    {panel}
  </div>
);

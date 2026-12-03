import { PropsWithChildren } from "react";

/**
 * Centered icon + message + action, used by the error pages.
 */
export const GenericDisclaimer = ({
  message,
  icon,
  children,
}: PropsWithChildren<{ message: string; icon: string }>) => {
  return (
    <div className="forms__generic-disclaimer">
      <div className="forms__generic-disclaimer__content">
        <span
          className="material-icons forms__generic-disclaimer__content__icon"
          aria-hidden="true"
        >
          {icon}
        </span>
        <p>{message}</p>
        {children}
      </div>
    </div>
  );
};

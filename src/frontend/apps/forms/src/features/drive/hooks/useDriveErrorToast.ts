import { useToastProvider, VariantType } from "@gouvfr-lasuite/ui-components";
import { useRouter } from "next/router";
import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { getDriveErrorKey } from "../utils";

/**
 * The backend sends the user back with `?drive_error=<code>` when connecting Drive failed:
 * show one error toast, then remove the parameter from the URL.
 */
export const useDriveErrorToast = () => {
  const { t } = useTranslation();
  const { toast } = useToastProvider();
  const router = useRouter();
  const handled = useRef(false);
  const raw = router.query.drive_error;
  const code = Array.isArray(raw) ? raw[0] : raw;

  useEffect(() => {
    if (!router.isReady || !code || handled.current) {
      return;
    }
    handled.current = true;
    toast(t(getDriveErrorKey(code)), VariantType.ERROR);
    const query = { ...router.query };
    delete query.drive_error;
    void router.replace({ pathname: router.pathname, query }, undefined, {
      shallow: true,
    });
  }, [router, code, t, toast]);
};

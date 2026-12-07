import { UnsubscribePage } from "@/features/notifications/components/UnsubscribePage";

/** Public page, no layout: the token is read client-side as the app is statically exported. */
export default function UnsubscribeRoute() {
  return <UnsubscribePage />;
}

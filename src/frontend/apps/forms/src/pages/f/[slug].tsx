import { useRouter } from "next/router";
import { RespondPage } from "@/features/respond/components/RespondPage";

/**
 * Public respond page: no layout (no app header, no login required), embeddable in an iframe.
 * The slug is read client-side as the app is statically exported.
 */
export default function RespondRoute() {
  const { query } = useRouter();
  const slug = typeof query.slug === "string" ? query.slug : undefined;
  return <RespondPage slug={slug} />;
}

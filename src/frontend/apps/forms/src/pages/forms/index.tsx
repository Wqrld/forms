import { FormsExplorer } from "@/features/forms-explorer/components/FormsExplorer";
import { getExplorerLayout } from "@/features/layouts/components/explorer/ExplorerLayout";

export default function MyFormsPage() {
  return <FormsExplorer />;
}

MyFormsPage.getLayout = getExplorerLayout;

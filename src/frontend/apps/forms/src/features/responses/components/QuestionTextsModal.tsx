import {
  Button,
  Input,
  Modal,
  ModalSize,
  Spinner,
} from "@gouvfr-lasuite/ui-components";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuestionTexts } from "@/features/forms/api/hooks";

const SEARCH_DEBOUNCE_MS = 300;

/**
 * Every text answer of one question (the summary only shows a sample), newest first, with a
 * search box; "Load more" fetches the following page.
 */
export const QuestionTextsModal = ({
  formId,
  question,
  onClose,
}: {
  formId: string;
  question: { id: string; title: string } | null;
  onClose: () => void;
}) => {
  const { t, i18n } = useTranslation();
  const [input, setInput] = useState("");
  const [search, setSearch] = useState("");

  useEffect(() => {
    const timer = setTimeout(() => setSearch(input.trim()), SEARCH_DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [input]);

  // Start from a blank search for each question.
  useEffect(() => {
    setInput("");
    setSearch("");
  }, [question?.id]);

  const {
    data,
    isLoading,
    isError,
    hasNextPage,
    fetchNextPage,
    isFetchingNextPage,
  } = useQuestionTexts(formId, question?.id ?? null, search);
  const texts = data?.pages.flatMap((page) => page.results) ?? [];
  const total = data?.pages[0]?.count ?? 0;
  const dateFormat = new Intl.DateTimeFormat(i18n.language, {
    dateStyle: "medium",
    timeStyle: "short",
  });

  let body: React.ReactNode;
  if (isLoading) {
    body = (
      <div className="forms__responses__loading">
        <Spinner />
      </div>
    );
  } else if (isError) {
    body = (
      <p className="forms__responses__error" role="alert">
        {t("api.error.unexpected")}
      </p>
    );
  } else if (texts.length === 0) {
    body = <p className="forms__texts__empty">{t("responses.texts.empty")}</p>;
  } else {
    body = (
      <>
        <p className="forms__texts__count" aria-live="polite">
          {t("responses.texts.count", { count: total })}
        </p>
        <ul className="forms__summary-texts">
          {texts.map((text) => (
            <li key={text.id} className="forms__summary-text">
              <span className="forms__texts__meta">
                {t("responses.texts.meta", {
                  number: text.number,
                  date: dateFormat.format(new Date(text.submitted_at)),
                })}
              </span>
              {text.text}
            </li>
          ))}
        </ul>
        {hasNextPage && (
          <div className="forms__texts__more">
            <Button
              variant="secondary"
              color="neutral"
              size="small"
              disabled={isFetchingNextPage}
              onClick={() => fetchNextPage()}
            >
              {t("responses.table.load_more")}
            </Button>
          </div>
        )}
      </>
    );
  }

  return (
    <Modal
      isOpen={!!question}
      onClose={onClose}
      size={ModalSize.LARGE}
      title={question?.title || t("responses.texts.title")}
    >
      <div className="forms__texts">
        <Input
          label={t("responses.texts.search")}
          value={input}
          onChange={(event) => setInput(event.target.value)}
          fullWidth
        />
        {body}
      </div>
    </Modal>
  );
};

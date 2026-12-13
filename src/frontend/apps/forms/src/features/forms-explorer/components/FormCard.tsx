import Link from "next/link";
import { useRouter } from "next/router";
import { useTranslation } from "react-i18next";
import { FormListItem } from "@/features/forms/api/types";

type Props = {
  form: FormListItem;
  /** Where a click on the title goes; null for forms that cannot be opened (trash). */
  href: string | null;
  badge: React.ReactNode;
  meta: React.ReactNode;
  menu: React.ReactNode;
};

/** Grid view item: a form thumbnail area, its title, status and last activity. */
export const FormCard = ({ form, href, badge, meta, menu }: Props) => {
  const { t } = useTranslation();
  const router = useRouter();
  const title = form.title || t("form.untitled");

  const onKeyDown = (event: React.KeyboardEvent) => {
    if (event.target === event.currentTarget && event.key === "Enter" && href) {
      router.push(href);
    }
  };

  return (
    <li
      className="forms__card"
      tabIndex={0}
      onClick={(event) => {
        if ((event.target as HTMLElement).closest("a")) {
          return;
        }
        if (href) {
          router.push(href);
        }
      }}
      onKeyDown={onKeyDown}
    >
      <div className="forms__card__thumb" aria-hidden="true">
        <span className="material-icons">list_alt</span>
        <span className="forms__card__thumb-count">
          {t("explorer.card.responses", { count: form.response_count })}
        </span>
      </div>
      <div className="forms__card__body">
        <div className="forms__card__head">
          {href ? (
            <Link href={href} className="forms__card__title">
              {title}
            </Link>
          ) : (
            <span className="forms__card__title">{title}</span>
          )}
          {form.is_favorite && (
            <span
              className="material-icons forms__card__fav"
              aria-label={t("explorer.actions.favorite")}
            >
              star
            </span>
          )}
          <span
            className="forms__card__menu"
            onClick={(event) => event.stopPropagation()}
            onDoubleClick={(event) => event.stopPropagation()}
          >
            {menu}
          </span>
        </div>
        <div className="forms__card__meta">
          {badge}
          <span>{meta}</span>
        </div>
      </div>
    </li>
  );
};

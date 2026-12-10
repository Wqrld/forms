import {
  Alert,
  Button,
  Modal,
  ModalSize,
  Radio,
  RadioGroup,
  VariantType,
} from "@gouvfr-lasuite/ui-components";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { DriveFileFormat } from "../api/types";

type Props = {
  formTitle: string;
  isPending: boolean;
  onCreate: (fileFormat: DriveFileFormat) => void;
  onClose: () => void;
};

/** Format choice before the spreadsheet is created in the default "Forms" folder. */
export const CreateSheetModal = ({
  formTitle,
  isPending,
  onCreate,
  onClose,
}: Props) => {
  const { t } = useTranslation();
  const [fileFormat, setFileFormat] = useState<DriveFileFormat>("xlsx");

  return (
    <Modal
      isOpen
      onClose={onClose}
      size={ModalSize.MEDIUM}
      aria-label={t("drive.create.title")}
      title={t("drive.create.title")}
      rightActions={
        <>
          <Button variant="tertiary" color="neutral" onClick={onClose}>
            {t("drive.cancel")}
          </Button>
          <Button disabled={isPending} onClick={() => onCreate(fileFormat)}>
            {t("drive.create.submit")}
          </Button>
        </>
      }
    >
      <div className="forms__drive-create">
        <div className="forms__drive-create__field">
          <span className="forms__drive-create__label">
            {t("drive.create.file_name")}
          </span>
          <span>
            {t("drive.file_name", { title: formTitle, format: fileFormat })}
          </span>
        </div>
        <div className="forms__drive-create__field">
          <span className="forms__drive-create__label">
            {t("drive.create.destination")}
          </span>
          <span>{t("drive.default_folder")}</span>
        </div>
        <fieldset className="forms__drive-create__field forms__drive-create__formats">
          <legend className="forms__drive-create__label">
            {t("drive.create.format")}
          </legend>
          <RadioGroup>
            {(["xlsx", "ods"] as const).map((value) => (
              <Radio
                key={value}
                name="drive-file-format"
                value={value}
                checked={fileFormat === value}
                onChange={() => setFileFormat(value)}
                label={t(`drive.create.formats.${value}`)}
                text={t(`drive.create.formats.${value}_hint`)}
              />
            ))}
          </RadioGroup>
        </fieldset>
        <Alert type={VariantType.INFO}>{t("drive.create.overwrite")}</Alert>
      </div>
    </Modal>
  );
};

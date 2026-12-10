export type NotificationMode = "off" | "each" | "daily_digest";

/** `GET|PUT /forms/{id}/notifications/me/`: `off` until the user chooses. */
export type NotificationSubscription = {
  mode: NotificationMode;
  include_answers: boolean;
};

/** `GET|POST /notifications/unsubscribe/?t=`. */
export type UnsubscribeInfo = { form_title: string; mode: string };

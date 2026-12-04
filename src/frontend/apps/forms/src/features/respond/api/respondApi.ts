import { fetchAPI } from "@/features/api/fetchApi";
import { PublicForm, ResponseConfirmation, ResponseSubmit } from "./types";

// The page is public: never redirect to the 401/403 pages.
const options = { redirectOn40x: false };

export const getPublicForm = async (slug: string): Promise<PublicForm> => {
  const response = await fetchAPI(`public/forms/${slug}/`, undefined, options);
  return response.json();
};

export const submitResponse = async (
  slug: string,
  body: ResponseSubmit,
): Promise<ResponseConfirmation> => {
  const response = await fetchAPI(
    `public/forms/${slug}/responses/`,
    { method: "POST", body: JSON.stringify(body) },
    options,
  );
  return response.json();
};

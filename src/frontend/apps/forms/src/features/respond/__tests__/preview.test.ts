import { Form, Question } from "@/features/forms/api/types";
import { draftToRespondForm } from "../utils/preview";

const question = (id: string, position: number): Question => ({
  id,
  position,
  type: "short_text",
  title: id,
  description: "",
  required: false,
  config: {},
  key: null,
  validation: null,
});

describe("draftToRespondForm", () => {
  const form = {
    title: "Survey",
    description: "",
    current_version: null,
    settings: { collect_email: "input", confirmation_message: "Thanks" },
    questions: [question("b", 2), question("a", 1)],
  } as unknown as Form;

  it("builds an answerable respond form from the draft, questions in order", () => {
    const data = draftToRespondForm(form);
    expect(data.can_respond).toBe(true);
    expect(data.reason).toBeNull();
    expect(data.schema.title).toBe("Survey");
    expect(data.schema.description).toBeUndefined();
    expect(data.schema.settings?.collect_email).toBe("input");
    expect(data.schema.settings?.confirmation_message).toBe("Thanks");
    expect(data.schema.questions?.map((q) => q.id)).toEqual(["a", "b"]);
  });

  it("does not mutate the draft", () => {
    draftToRespondForm(form);
    expect(form.questions.map((q) => q.id)).toEqual(["b", "a"]);
  });
});

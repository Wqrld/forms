import { hiddenColumns } from "../utils/hiddenColumns";

describe("hiddenColumns", () => {
  it("lists the current hidden fields, then keys only found in rows", () => {
    expect(
      hiddenColumns({ settings: { hidden_fields: ["source", "campaign"] } }, [
        { hidden_values: { source: "a", legacy: "x" } },
        { hidden_values: { another: "y" } },
        {},
      ]),
    ).toEqual(["source", "campaign", "another", "legacy"]);
  });

  it("copes with settings without hidden fields", () => {
    expect(hiddenColumns({ settings: {} }, [])).toEqual([]);
  });
});

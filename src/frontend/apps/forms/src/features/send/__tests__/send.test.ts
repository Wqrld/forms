import {
  buildEmbedSnippet,
  clampDimension,
  qrFilename,
  respondUrl,
} from "../utils";

describe("send helpers", () => {
  it("builds the respond url from the origin and slug", () => {
    expect(respondUrl("https://forms.example.org", "abc123")).toBe(
      "https://forms.example.org/f/abc123",
    );
  });

  it("clamps and rounds iframe dimensions", () => {
    expect(clampDimension("640", 1)).toBe(640);
    expect(clampDimension("12", 1)).toBe(100);
    expect(clampDimension(99999, 1)).toBe(5000);
    expect(clampDimension("abc", 900)).toBe(900);
    expect(clampDimension("", 900)).toBe(900);
  });

  it("builds an escaped iframe snippet", () => {
    const snippet = buildEmbedSnippet({
      url: "https://forms.example.org/f/abc",
      title: 'Survey "2026" <x>',
      width: 640,
      height: 900,
    });
    expect(snippet).toContain('src="https://forms.example.org/f/abc?embed=1"');
    expect(snippet).toContain('width="640" height="900"');
    expect(snippet).toContain('title="Survey &quot;2026&quot; &lt;x&gt;"');
    expect(snippet.startsWith("<iframe")).toBe(true);
    expect(snippet.endsWith("</iframe>")).toBe(true);
  });

  it("builds a slugified QR filename", () => {
    expect(qrFilename("Enquête de satisfaction 2026 !", "png")).toBe(
      "enquete-de-satisfaction-2026-qr.png",
    );
    expect(qrFilename("", "svg")).toBe("form-qr.svg");
    expect(qrFilename("???", "svg")).toBe("form-qr.svg");
  });
});

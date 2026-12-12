import { APIError, shouldToastError } from "../APIError";
import {
  fetchAPI,
  SESSION_STORAGE_REDIRECT_AFTER_LOGIN_URL,
} from "../fetchApi";

// jsdom has no fetch/Response: stub the subset fetchAPI relies on.
const mockFetch = (status: number, body = "") => {
  const fetchMock = jest.fn().mockResolvedValue({
    status,
    ok: status >= 200 && status < 300,
    text: async () => body,
  });
  global.fetch = fetchMock;
  return fetchMock;
};

describe("fetchAPI", () => {
  const location = window.location;

  beforeEach(() => {
    // jsdom does not implement navigation, record the target instead.
    Object.defineProperty(window, "location", {
      configurable: true,
      value: { href: "http://localhost/forms" },
    });
    process.env.NEXT_PUBLIC_API_ORIGIN = "http://localhost:8701";
    sessionStorage.clear();
    document.cookie = "csrftoken=token123";
  });

  afterAll(() => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: location,
    });
  });

  it("calls the versioned API with credentials, params and the CSRF token", async () => {
    const fetchMock = mockFetch(200, "{}");

    await fetchAPI("forms/", { method: "POST", params: { page: 2 } });

    const [url, init] = fetchMock.mock.calls[0];
    expect(url.toString()).toBe("http://localhost:8701/api/v1.0/forms/?page=2");
    expect(init).toMatchObject({
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": "token123",
      },
    });
    expect(init).not.toHaveProperty("params");
  });

  it("throws an APIError carrying the JSON error body", async () => {
    mockFetch(400, JSON.stringify({ title: ["This field is required."] }));

    const error = await fetchAPI("forms/").catch((e) => e);

    expect(error).toBeInstanceOf(APIError);
    expect(error.code).toBe(400);
    expect(error.data).toEqual({ title: ["This field is required."] });
  });

  it("redirects to /401 and remembers the attempted page", async () => {
    mockFetch(401);

    await expect(fetchAPI("users/me/")).rejects.toMatchObject({ code: 401 });

    expect(window.location.href).toBe("/401");
    expect(
      sessionStorage.getItem(SESSION_STORAGE_REDIRECT_AFTER_LOGIN_URL),
    ).toBe("http://localhost/forms");
  });

  it("redirects to /403 without remembering the page", async () => {
    mockFetch(403);

    await expect(fetchAPI("forms/")).rejects.toMatchObject({ code: 403 });

    expect(window.location.href).toBe("/403");
    expect(
      sessionStorage.getItem(SESSION_STORAGE_REDIRECT_AFTER_LOGIN_URL),
    ).toBeNull();
  });

  it("does not redirect when redirectOn40x is false", async () => {
    mockFetch(401);

    await expect(
      fetchAPI("users/me/", undefined, { redirectOn40x: false }),
    ).rejects.toMatchObject({ code: 401 });

    expect(window.location.href).toBe("http://localhost/forms");
  });
});

describe("shouldToastError", () => {
  it("stays silent for errors handled by a redirect", () => {
    expect(shouldToastError(new APIError(401))).toBe(false);
    expect(shouldToastError(new APIError(403))).toBe(false);
  });

  it("toasts other errors unless the query opts out", () => {
    expect(shouldToastError(new APIError(500))).toBe(true);
    expect(shouldToastError(new APIError(403), { showErrorOn403: true })).toBe(
      true,
    );
    expect(shouldToastError(new Error("boom"), { noGlobalError: true })).toBe(
      false,
    );
  });
});

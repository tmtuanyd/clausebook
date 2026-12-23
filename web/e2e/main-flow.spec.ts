import { expect, type Page, test } from "@playwright/test";

const isPhone = (page: Page) => (page.viewportSize()?.width ?? 0) < 1024;

/** The words that lie under the active highlight, read from the page's own text layer. */
async function highlightedText(page: Page): Promise<string> {
  return page.evaluate(() =>
    [...document.querySelectorAll("[data-highlight=active]")]
      .flatMap((mark) => {
        const box = mark.getBoundingClientRect();
        const middle = box.top + box.height / 2;
        return [...document.querySelectorAll(".textLayer span")].filter((span) => {
          const text = span.getBoundingClientRect();
          return (
            text.top < middle &&
            text.bottom > middle &&
            text.right > box.left &&
            text.left < box.right
          );
        });
      })
      .map((span) => span.textContent)
      .join(" ")
      .replace(/\s+/g, " "),
  );
}

test("a quote opens its passage in the source document", async ({ page }) => {
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(error.message));

  await page.goto("/?q=bluefly-exit");
  await expect(page.getByLabel("Your question")).toHaveValue(/Bluefly/);
  await page
    .getByRole("button", { name: /IBM fails to cure|material breach/ })
    .first()
    .click();

  await expect(page.getByText("Page 2 of 9")).toBeVisible();
  const mark = page.locator("[data-highlight=active]").first();
  await expect(mark).toBeInViewport();
  await expect
    .poll(() => highlightedText(page))
    .toMatch(
      // Both ends of the quote, so that a highlight in the wrong place is noticed.
      /^Customer or IBM may terminate this Agreement for material breach .* cure such breach,\s*$/,
    );
  await expect(page).toHaveURL(/c=3\.1/);

  if (isPhone(page)) {
    await page.getByRole("button", { name: "Next passage" }).click();
    await expect(page).toHaveURL(/c=4\.1/);
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toBeHidden();
  }
  expect(problems).toEqual([]);
});

const statement = {
  type: "statement",
  statement: {
    text: "Notice is one month.",
    citations: [],
    unsupported_figures: [],
    removed_quotes: 0,
  },
};

test("a running answer can be stopped, and keeps what was checked", async ({ page }) => {
  // The API is replaced inside the page, because a stubbed route cannot send a body in parts.
  await page.addInitScript(
    (events) => {
      const original = window.fetch;
      const calls = { asked: 0, aborted: 0 };
      Object.assign(window, { calls });
      window.fetch = (input, init) => {
        const url = input instanceof Request ? input.url : String(input);
        if (url.endsWith("/api/capabilities")) {
          return Promise.resolve(
            Response.json({ answers: true, model: "stub", questions_left: 5 }),
          );
        }
        if (!url.endsWith("/api/answers")) return original(input, init);
        calls.asked += 1;
        init?.signal?.addEventListener("abort", () => (calls.aborted += 1));
        const body = new ReadableStream({
          start(controller) {
            for (const event of events) {
              controller.enqueue(new TextEncoder().encode(`data: ${JSON.stringify(event)}\n\n`));
            }
            init?.signal?.addEventListener("abort", () =>
              controller.error(new DOMException("Aborted", "AbortError")),
            );
          },
        });
        return Promise.resolve(new Response(body));
      };
    },
    [
      { type: "passages", searched: ["bluefly-ibm"], passages: [] },
      statement,
      { type: "draft", text: "Not checked yet" },
    ],
  );

  await page.goto("/");
  await page.getByLabel("Your question").fill("How long is the notice?");
  await page.getByLabel("Your question").press("Enter");
  await expect(page.getByText("Not checked yet", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Stop" }).click();

  await expect(page.getByText("Stopped", { exact: true })).toBeVisible();
  await expect(page.getByText("Notice is one month.")).toBeVisible();
  await expect(page.getByText("Not checked yet", { exact: true })).toBeHidden();
  expect(await page.evaluate(() => (window as unknown as { calls: object }).calls)).toEqual({
    asked: 1,
    aborted: 1,
  });
});

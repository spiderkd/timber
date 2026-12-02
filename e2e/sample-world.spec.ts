import { expect, test, type Page } from "@playwright/test";

function trackPrivateRequestsAndErrors(page: Page) {
  const privateRequests: string[] = [];
  const pageErrors: string[] = [];

  page.on("request", (request) => {
    const pathname = new URL(request.url()).pathname;
    if (
      pathname.startsWith("/api/worlds") ||
      pathname.startsWith("/api/entries") ||
      pathname.startsWith("/api/attachments") ||
      pathname.startsWith("/api/insights")
    ) {
      privateRequests.push(`${request.method()} ${pathname}`);
    }
  });

  page.on("pageerror", (error) => {
    pageErrors.push(error.message);
  });

  return { privateRequests, pageErrors };
}

test.describe("Hearth & Timber — Sample World Interactive Demo", () => {
  test("1. Personal sample (/demo): Editor, links, search, formatting, local draft, export, and reload reset", async ({
    page,
  }) => {
    const { privateRequests, pageErrors } = trackPrivateRequestsAndErrors(page);

    await page.goto("/demo");
    await expect(
      page.getByText("Open sample · personal · 30 journal days"),
    ).toBeVisible();
    await expect(page.locator(".demo-entry-title")).toHaveText(
      "Keep the shelf, leave room on it",
    );
    await expect(page.getByRole("button", { name: "Try editing" })).toBeEnabled();

    // Hover a related link to show the floating preview tooltip
    await page.locator(".demo-related [data-entry-id]").first().hover();
    await expect(page.getByRole("tooltip")).toBeVisible();

    // Filter to Shelf notes and search for a specific page
    await page.getByRole("button", { name: "Shelf notes" }).click();
    const searchInput = page.getByLabel("Search sample entries");
    await searchInput.fill("Stormlight");

    const stormlightRow = page
      .locator(".entry-list .entry-row")
      .filter({ hasText: "The Stormlight Archive — room for many voices" });
    await expect(stormlightRow).toBeVisible();
    await stormlightRow.click();
    await expect(page.locator(".demo-entry-title")).toHaveText(
      "The Stormlight Archive — room for many voices",
    );
    await expect(page.locator(".breadcrumbs")).toContainText("personal / note");

    // Clear search and follow a backlink from the context rail
    await searchInput.fill("");
    const firstBacklink = page
      .locator(".context-rail section")
      .nth(1)
      .locator("button.backlink")
      .first();
    await expect(firstBacklink).toBeVisible();
    await firstBacklink.click();
    await expect(page.locator(".demo-entry-title")).not.toHaveText(
      "The Stormlight Archive — room for many voices",
    );

    // Enter edit mode, update title, type text, and use editor formatting toolbar
    await page.getByRole("button", { name: "Try editing" }).click();
    await page.getByLabel("Entry title").fill("Edited sample entry title");
    await expect(page.getByText("Local draft · resets on reload")).toBeVisible();

    const editor = page.locator(".ProseMirror");
    await editor.click();
    await page.keyboard.press("End");
    await page.keyboard.press("Enter");
    await page.getByRole("button", { name: "Bold" }).click();
    await page.keyboard.type("Bold demo note");
    await page.getByRole("button", { name: "Italic" }).click();
    await page.keyboard.type(" and italic");
    await expect(editor.locator("strong")).toContainText("Bold demo note");
    await page.getByRole("button", { name: "Finish local edit" }).click();

    // Create a fresh temporary sample entry and type into it
    await page.getByRole("button", { name: "Try a new entry" }).click();
    await expect(page.getByLabel("Entry title")).toHaveValue("My sample draft");
    await page.getByLabel("Entry title").fill("Demo New Entry");
    await editor.click();
    await page.getByRole("button", { name: "Bullet list" }).click();
    await page.keyboard.type("First temporary bullet");
    await expect(editor.locator("ul li")).toContainText(
      "First temporary bullet",
    );

    // Export the modified sample as JSON
    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: "Export sample" }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toBe("personal-sample.json");

    // Reloading restores the original published sample
    await page.reload();
    await expect(page.getByText("Published sample", { exact: true })).toBeVisible();
    await expect(page.locator(".demo-entry-title")).toHaveText(
      "Keep the shelf, leave room on it",
    );
    await expect(
      page.locator(".entry-list .entry-row", { hasText: "Demo New Entry" }),
    ).toHaveCount(0);

    expect(privateRequests).toEqual([]);
    expect(pageErrors).toEqual([]);
  });

  test("2. Personal sample (/demo) tools: Today, Idea Atlas, Research, and Pattern Mirror", async ({
    page,
  }) => {
    const { privateRequests, pageErrors } = trackPrivateRequestsAndErrors(page);

    await page.goto("/demo");
    await expect(page.getByRole("button", { name: "Try editing" })).toBeEnabled();
    const sampleNav = page.getByRole("navigation", { name: "Sample notebook" });

    // Today: open calendar and click Day 15 to jump straight to that journal
    await sampleNav.getByRole("button", { name: "Today" }).click();
    await expect(page.locator(".demo-calendar button")).toHaveCount(30);
    await page
      .locator(".demo-calendar button")
      .filter({ has: page.locator("span", { hasText: /^Day 15$/ }) })
      .click();
    await expect(page.locator(".demo-date")).toContainText("Day 15");

    // Idea Atlas: replay a precomputed semantic question, follow a cited passage, then run a custom query
    await sampleNav.getByRole("button", { name: "Idea Atlas" }).click();
    await page
      .getByRole("button", {
        name: "Which stories offer comfort and a feeling of belonging?",
      })
      .click();
    await expect(
      page.getByRole("heading", { name: "Precomputed semantic passages" }),
    ).toBeVisible();
    const firstSemanticResult = page.locator(".demo-result").first();
    await expect(firstSemanticResult).toContainText("cosine distance");
    const semanticTitle = (
      await firstSemanticResult.locator("button").textContent()
    )?.trim();
    await firstSemanticResult.locator("button").click();
    await expect(page.locator(".demo-entry-title")).toHaveText(semanticTitle!);

    await sampleNav.getByRole("button", { name: "Idea Atlas" }).click();
    await page.getByLabel("Search the sample").fill("belonging");
    await page.getByRole("button", { name: "Find evidence" }).click();
    await expect(
      page.getByRole("heading", { name: "Text matches in this tab" }),
    ).toBeVisible();
    await expect(page.locator(".demo-result").first()).toContainText(
      "Text match",
    );

    // Research: switch research note, download markdown, and click a related journal
    await sampleNav.getByRole("button", { name: "Research" }).click();
    await page.getByLabel("Choose a research note").selectOption({
      label: "Why does magical-school worldbuilding feel inviting?",
    });
    await expect(page.locator(".demo-research h2")).toHaveText(
      "Why does magical-school worldbuilding feel inviting?",
    );
    const researchDownloadPromise = page.waitForEvent("download");
    await page
      .getByRole("button", { name: "Download this research note" })
      .click();
    const researchDownload = await researchDownloadPromise;
    expect(researchDownload.suggestedFilename()).toBe("personal-research.md");
    await page.locator(".demo-research button.backlink").first().click();
    await expect(page.locator(".demo-entry-title")).toBeVisible();

    // Pattern Mirror: expand recurring-word evidence, open a cited entry, and launch reflection draft
    await sampleNav.getByRole("button", { name: "Pattern Mirror" }).click();
    await expect(
      page.getByRole("heading", {
        name: "What keeps finding its way onto your shelf?",
      }),
    ).toBeVisible();
    await page
      .locator(".demo-mirror-theme details summary")
      .first()
      .click();
    const evidenceEntryBtn = page
      .locator(".demo-mirror-theme details blockquote button")
      .first();
    await expect(evidenceEntryBtn).toBeVisible();
    await evidenceEntryBtn.click();
    await expect(page.locator(".demo-entry-title")).toBeVisible();

    await sampleNav.getByRole("button", { name: "Pattern Mirror" }).click();
    await page
      .getByRole("button", { name: "Try the reflection in a local draft" })
      .click();
    await expect(page.getByLabel("Entry title")).toHaveValue("My sample draft");

    expect(privateRequests).toEqual([]);
    expect(pageErrors).toEqual([]);
  });

  test("3. Iron & Ember (/demo/iron-ember): Continuity, Explore, Embeddings, Story Plan, and day-scoped Relations", async ({
    page,
  }) => {
    const { privateRequests, pageErrors } = trackPrivateRequestsAndErrors(page);

    await page.goto("/demo/iron-ember");
    await expect(
      page.getByText("Open sample · Iron & Ember · 30 of 30 journal days"),
    ).toBeVisible();
    await expect(page.locator(".demo-entry-title")).toHaveText(
      "The Heir of Iron and Ember",
    );
    await expect(page.getByRole("button", { name: "Try editing" })).toBeEnabled();

    // Editor continuity & inline wiki-link click inside the story prose
    await page.locator(".demo-continuity summary").click();
    await expect(page.locator(".demo-continuity ul li").first()).toBeVisible();
    await page
      .locator(".ProseMirror a[href^='entry:']")
      .filter({ hasText: "Lady Elara Ashbourne" })
      .click();
    await expect(page.locator(".demo-entry-title")).toHaveText(
      "Lady Elara Ashbourne",
    );
    await expect(page.locator(".breadcrumbs")).toContainText(
      "Iron & Ember / character",
    );

    const sampleNav = page.getByRole("navigation", { name: "Sample notebook" });

    // Explore: browse world notes grid, open Veyrath, return and open a Day from the timeline
    await sampleNav.getByRole("button", { name: "Explore" }).click();
    await expect(
      page.getByRole("heading", {
        name: "A world held together by its people.",
      }),
    ).toBeVisible();
    await page
      .locator(".demo-shelf-grid article button", { hasText: "Veyrath" })
      .first()
      .click();
    await expect(page.locator(".demo-entry-title")).toHaveText("Veyrath");

    await sampleNav.getByRole("button", { name: "Explore" }).click();
    await page
      .getByRole("button", {
        name: /Day 10 — The Masquerade of Golden Fangs/i,
      })
      .click();
    await expect(page.locator(".demo-entry-title")).toHaveText(
      "The Masquerade of Golden Fangs",
    );

    // Embeddings: inspect published pgvector stats and launch a vector search directly from it
    await sampleNav.getByRole("button", { name: "Embeddings" }).click();
    await expect(page.locator(".demo-insight-stats")).toContainText("54");
    await expect(page.locator(".demo-insight-stats")).toContainText("88");
    await expect(page.locator(".demo-embedding-details")).toContainText(
      "openai / text-embedding-3-small",
    );
    await page
      .getByRole("button", {
        name: "What evidence suggests Veyrath can choose rather than obey?",
      })
      .click();
    await expect(
      page.getByRole("heading", { name: "Precomputed semantic passages" }),
    ).toBeVisible();
    await expect(page.locator(".demo-result")).toHaveCount(6);

    // Story Plan: inspect the 30-day arc and open a late chapter
    await sampleNav.getByRole("button", { name: "Story Plan" }).click();
    await expect(
      page.getByRole("heading", { name: "The first volume is complete." }),
    ).toBeVisible();
    await expect(page.locator(".demo-plan-row")).toHaveCount(30);
    await page
      .locator(".demo-plan-row button", {
        hasText: "Day 21 — When the Dragon Banners Burned",
      })
      .click();
    await expect(page.locator(".demo-entry-title")).toHaveText(
      "When the Dragon Banners Burned",
    );

    // Relations: scrub story days (Day 1 -> Day 5 -> Day 30), filter by Veyrath, expand changes, and jump to evidence
    await sampleNav.getByRole("button", { name: "Relations" }).click();
    await page.getByLabel("Story through day").selectOption("1");
    await expect(
      page.getByText("3 relationships established through Day 1."),
    ).toBeVisible();

    await page.getByLabel("Story through day").selectOption("5");
    await expect(
      page.getByText("7 relationships established through Day 5."),
    ).toBeVisible();

    await page.getByLabel("Story through day").selectOption("30");
    await expect(
      page.getByText("12 relationships established through Day 30."),
    ).toBeVisible();

    await page
      .getByLabel("Filter relations by character")
      .selectOption({ label: "Veyrath" });
    await expect(
      page.getByText("2 relationships established through Day 30."),
    ).toBeVisible();

    await page.locator(".demo-relations details summary").first().click();
    const evidenceButton = page
      .locator(".demo-relations details blockquote button")
      .first();
    await expect(evidenceButton).toBeVisible();
    await evidenceButton.click();
    await expect(page.locator(".demo-entry-title")).toBeVisible();
    await expect(page.locator(".breadcrumbs")).toContainText(
      "Iron & Ember / journal",
    );

    expect(privateRequests).toEqual([]);
    expect(pageErrors).toEqual([]);
  });
});

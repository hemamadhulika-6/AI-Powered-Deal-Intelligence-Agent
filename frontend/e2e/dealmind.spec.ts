import { test, expect } from "@playwright/test";

test.describe("DealMind AI End-to-End Journey", () => {
  test("login, dashboard, create customer & deal, upload transcript, chat citations, learning, briefing, outcome update, dark mode, viewer restriction", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    const serverErrors: string[] = [];
    const shotDir = process.env.SCREENSHOT_DIR;
    const snap = async (name: string) => {
      if (shotDir) {
        await page.screenshot({ path: `${shotDir}/${name}.png`, fullPage: true });
      }
    };

    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => consoleErrors.push(err.message));
    page.on("response", (res) => {
      if (res.status() >= 500) serverErrors.push(`${res.status()} ${res.url()}`);
    });

    // 1. Login as Admin
    await page.goto("/login");
    await expect(page.getByRole("heading", { name: "DealMind AI" })).toBeVisible();
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("heading", { name: "Deal Intelligence Dashboard" })).toBeVisible({ timeout: 15_000 });

    // Verify seeded KPIs render
    await expect(page.getByText("ABC Technologies").first()).toBeVisible();
    await expect(page.getByText("Local deterministic")).toBeVisible();
    await expect(page.getByText("Demo data")).toBeVisible();
    await snap("01_dashboard");

    // 2. Create Customer
    await page.goto("/customers");
    await page.getByRole("button", { name: "New Customer" }).click();
    const custName = `Playwright Corp ${Date.now()}`;
    await page.locator("form input").first().fill(custName);
    await page.getByRole("button", { name: "Save" }).click();
    await expect(page.getByText(custName)).toBeVisible();

    // 3. Create Deal
    await page.goto("/deals");
    await page.getByRole("button", { name: "New Deal" }).click();
    await page.getByPlaceholder("Enterprise Expansion").fill("Playwright AI Deal");
    await page.getByRole("button", { name: "Create Deal" }).click();
    await expect(page.getByText("Playwright AI Deal")).toBeVisible();

    // 4. Upload transcript & verify extraction
    await page.goto("/upload");
    await page.getByLabel("Transcript file input").setInputFiles({
      name: `pw_transcript_${Date.now()}.txt`,
      mimeType: "text/plain",
      buffer: Buffer.from("Customer: Your price is too expensive for our budget.\nRep: Let me explain the long-term value."),
    });
    await page.getByRole("button", { name: "Upload & Extract" }).click();
    await expect(page.getByText("Extraction Review")).toBeVisible();

    // 5. Ask ABC Technologies question in Chat and verify citations
    await page.goto("/chat");
    await page.getByRole("button", { name: "What were the customer's previous objections?" }).click();
    await expect(page.getByText("Confirmed Facts (From Stored Deal History)")).toBeVisible();
    await expect(page.getByText("2026-09-01 · meeting_1.txt").first()).toBeVisible();
    await snap("02_chat_citations");

    // 6. View Objection Learning with sample sizes
    await page.goto("/learning");
    await expect(page.getByText("Win Rate by Strategy")).toBeVisible();
    await expect(page.getByText("long-term value").first()).toBeVisible();
    await snap("03_learning");

    // 7. Generate Pre-Call Briefing (13 sections)
    await page.goto("/briefing");
    await expect(page.getByText("1. Deal Snapshot")).toBeVisible();
    await expect(page.getByText("13. Possible Customer Questions")).toBeVisible();
    await snap("04_briefing");

    // Check Stakeholders visual map
    await page.goto("/stakeholders");
    await expect(page.getByText("Relationship & Approval Map")).toBeVisible();
    await snap("05_stakeholders");

    // 8. Change outcome on Playwright AI Deal -> Won and verify dashboard updates
    await page.goto("/deals");
    await page.getByRole("link", { name: "Playwright AI Deal" }).click();
    await page.getByRole("button", { name: "Update Outcome" }).click();
    await page.locator("form select").selectOption("won");
    await page.getByRole("button", { name: "Save Outcome" }).click();
    await expect(page.getByText("Status: won")).toBeVisible();

    // 9. Toggle Dark Mode + Responsive check
    await page.getByLabel("Toggle dark mode").click();
    await expect(page.locator("html")).toHaveClass(/dark/);
    await snap("06_dark_mode");
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.getByLabel("Open menu")).toBeVisible();
    await page.setViewportSize({ width: 1280, height: 800 });

    // 10. Sign out and verify Viewer role restriction
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
    await page.getByRole("button", { name: /viewer@dealmind\.demo/i }).click();
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("heading", { name: "Deal Intelligence Dashboard" })).toBeVisible();
    await page.goto("/customers");
    await expect(page.getByRole("button", { name: "New Customer" })).toHaveCount(0);

    expect(serverErrors).toEqual([]);
    expect(consoleErrors).toEqual([]);
  });
});

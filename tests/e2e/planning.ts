// How every browser test starts a plan (card t-1224). "Plan the route" no longer starts one: it opens the dialog that
// asks what to plan for, and "Start planning" in that dialog starts it. `from` is the part of the page the button
// belongs to (the route card has one of its own), `goal` picks another goal than the one the trip holds, and
// `timeoutMs` is how long a slow planner may take to offer the button and the dialog.
import { expect, type Locator, type Page } from "@playwright/test";

export async function planTheRoute(
  page: Page,
  options: { from?: Locator; goal?: string; timeoutMs?: number } = {},
): Promise<void> {
  const timeout = options.timeoutMs;
  await (options.from ?? page)
    .getByRole("button", { name: "Plan the route" })
    .click(timeout ? { timeout } : {});
  const dialog = page.getByRole("dialog", { name: "Plan the route" });
  await expect(dialog).toBeVisible(timeout ? { timeout } : {});
  if (options.goal) await dialog.getByRole("radio", { name: options.goal }).click();
  await dialog.getByRole("button", { name: "Start planning" }).click();
  await expect(dialog).toBeHidden();
}

"""Keys > Test my providers shows who answers, working ones first."""

from playwright.sync_api import Page, expect


def test_working_providers_come_first_with_reasons(page: Page, admin_base_url: str):
    def model(ref: str, status: str, reason: str) -> dict[str, str]:
        return {"ref": ref, "status": status, "reason": reason}

    results = [
        {
            "provider": "open_router",
            "models": [model("open_router/v/a", "refused", "rate limit")],
        },
        {
            "provider": "xkiro",
            "models": [
                model("xkiro/v/b", "broken", "not found"),
                model("xkiro/v/c", "ok", "answered in 1.2s"),
            ],
        },
        {"provider": "opencode_go", "models": list[dict[str, str]]()},
    ]
    page.route(
        "**/admin/api/providers/probe",
        lambda route: route.fulfill(json={"providers": results}),
    )
    page.goto(f"{admin_base_url}/admin/keys")
    page.get_by_role("button", name="Test my providers").click()
    rows = page.locator("#providerTestResults tr")
    expect(rows).to_have_count(4)
    expect(rows.nth(1)).to_contain_text("xKiro")
    expect(rows.nth(1)).to_contain_text("Working")
    expect(rows.nth(1)).to_contain_text("v/c: answered in 1.2s")
    expect(rows.nth(2)).to_contain_text("Busy")
    expect(rows.nth(3)).to_contain_text("costs money")
    expect(page.locator("#providerTestStatus")).to_contain_text("1 of 3 providers")
    page.locator("#closeProviderTest").click()
    expect(page.locator("#providerTestDialog")).to_be_hidden()

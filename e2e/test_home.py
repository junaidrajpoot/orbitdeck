"""The dashboard shows what is set up and leads to the page that changes it."""

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from orbitdeck.harnesses import antigravity_app


def test_dashboard_steps_lead_to_the_page_that_does_them(
    page: Page, admin_base_url: str
):
    page.goto(f"{admin_base_url}/admin")
    steps = page.locator(".home-step")
    expect(steps.nth(1)).to_contain_text("e2e-default")
    page.get_by_role("button", name="Choose models: Models").click()
    expect(page.locator("#pageTitle")).to_have_text("Lineup")
    page.get_by_role("button", name="Dashboard", exact=True).click()
    page.get_by_role("button", name="Connect: Antigravity").click()
    page.locator("#openAntigravity").click()
    page.locator("#confirmAntigravity").click()
    expect(page.locator("#antigravityStatus")).to_have_text("Connected")
    page.get_by_role("button", name="Dashboard", exact=True).click()
    expect(steps.nth(2)).to_have_class("home-step done")


def test_appearance_choice_survives_a_reload(page: Page, admin_base_url: str):
    page.emulate_media(color_scheme="light")
    page.goto(f"{admin_base_url}/admin")
    body = page.locator("body")
    expect(body).to_have_css("background-color", "rgb(241, 241, 244)")
    page.get_by_role("button", name="Dark", exact=True).click()
    expect(body).to_have_css("background-color", "rgb(19, 19, 22)")
    page.reload()
    expect(body).to_have_css("background-color", "rgb(19, 19, 22)")
    page.get_by_role("button", name="Auto", exact=True).click()
    expect(body).to_have_css("background-color", "rgb(241, 241, 244)")


def test_switch_between_orbitdeck_and_built_in_models(
    page: Page, admin_base_url: str, monkeypatch: pytest.MonkeyPatch
):
    restarts: list[bool] = []

    def restart() -> list[str]:
        restarts.append(True)
        return ["Antigravity"]

    app = antigravity_app.RunningApp(1, Path("/Applications/Antigravity.app"), "A")
    monkeypatch.setattr(antigravity_app, "running_apps", lambda: (app,))
    monkeypatch.setattr(antigravity_app, "can_restart", lambda: True)
    monkeypatch.setattr(antigravity_app, "restart", restart)
    page.goto(f"{admin_base_url}/admin")
    ours = page.locator("#useOrbitDeck")
    built_in = page.locator("#useBuiltIn")
    expect(built_in).to_have_attribute("aria-pressed", "true")

    ours.click()
    page.locator("#sourceRestart").uncheck()
    page.locator("#confirmSource").click()
    expect(ours).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#sourceMessage")).to_contain_text("Quit and reopen")
    assert restarts == []

    built_in.click()
    expect(page.locator("#sourceRestart")).to_be_checked()
    page.locator("#confirmSource").click()
    expect(built_in).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#sourceMessage")).to_contain_text("restarted")
    assert restarts == [True]


def test_switch_reports_an_app_that_did_not_close(
    page: Page, admin_base_url: str, monkeypatch: pytest.MonkeyPatch
):
    def restart() -> list[str]:
        raise antigravity_app.RestartError

    app = antigravity_app.RunningApp(1, Path("/Applications/Antigravity.app"), "A")
    monkeypatch.setattr(antigravity_app, "running_apps", lambda: (app,))
    monkeypatch.setattr(antigravity_app, "can_restart", lambda: True)
    monkeypatch.setattr(antigravity_app, "restart", restart)
    page.goto(f"{admin_base_url}/admin")
    page.locator("#useOrbitDeck").click()
    page.locator("#confirmSource").click()
    expect(page.locator("#sourceMessage")).to_contain_text("did not close")
    expect(page.locator("#useOrbitDeck")).to_have_attribute("aria-pressed", "true")


def test_meter_explains_the_total_and_follows_use(page: Page, admin_base_url: str):
    def row(provider: str, **values: object) -> dict[str, object]:
        return {
            "id": provider,
            "name": provider.title(),
            "limit": "A limit",
            "basis": "published",
            "ready": True,
            "used": 0,
            "allowance": None,
            "nonstop": None,
        } | values

    report: dict[str, object] = {
        "month": "2027-01",
        "used": 0,
        "used_of_allowance": 0,
        "allowance": 150_000_000,
        "allowance_all": 289_000_000,
        "nonstop": 0,
        "nonstop_all": 15_033_600_000,
        "checked_on": "2026-12-31",
        "tokens_per_request": 4000,
        "days": [{"date": "2027-01-01", "tokens": 0}],
        "providers": [
            row("xkiro", allowance=150_000_000),
            row("orcarouter"),
            row("nvidia", ready=False, nonstop=6_912_000_000),
        ],
    }
    page.route("**/admin/api/usage", lambda route: route.fulfill(json=report))
    page.goto(f"{admin_base_url}/admin")
    expect(page.locator("#meterOf")).to_have_text("of 150M from your keys")
    expect(page.locator("#meterHint")).to_contain_text("after each answer")
    expect(page.locator("#meterHint")).to_contain_text("published: Orcarouter.")
    expect(page.locator("#poolTotal")).to_have_text("Up to 15.3B")
    expect(page.locator("#poolLegend li").first).to_contain_text("Nvidia")
    expect(page.locator("#poolLegend li").nth(1)).to_contain_text("Key added")
    expect(page.locator("#poolNote")).to_contain_text("289M of this is a stated")
    report |= {"used": 3_000_000, "used_of_allowance": 3_000_000}
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator("#meterUsed")).to_have_text("3M")
    expect(page.locator("#meterHint")).not_to_contain_text("after each answer")

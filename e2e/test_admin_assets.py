"""Rendered contracts for Admin asset generation consistency."""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Error, Page, Request, expect

from e2e.form_support import assert_autofill_opt_out
from e2e.layout import visible_bounds
from e2e.provider_support import api_key_input, open_provider
from orbitdeck.core.version import package_version


@pytest.mark.parametrize("width", [1280, 390])
def test_save_bar_never_covers_the_end_of_a_page(
    page: Page, admin_base_url: str, width: int
):
    page.set_viewport_size({"width": width, "height": 720})
    page.goto(f"{admin_base_url}/admin/backups")
    expect(page.locator("#messageArea")).to_have_text("")
    page.locator("#field-REASONING_POLICY").select_option("high")
    bar = page.locator(".action-bar")
    expect(bar).to_be_visible()
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_function("""() => !document.querySelector('.action-bar')
      .getAnimations({subtree: true}).some(animation => animation.playState === 'running')""")
    last = visible_bounds(page.locator("#modelConfigSections > :last-child"))
    assert last["y"] + last["height"] <= visible_bounds(bar)["y"]
    page.get_by_role("button", name="Dashboard", exact=True).click()
    expect(bar).to_be_hidden()


def test_settings_text_fields_opt_out_of_autofill(page: Page, admin_base_url: str):
    page.goto(f"{admin_base_url}/admin/keys")
    expect(page.locator("#messageArea")).to_have_text("")
    for title in ("Keys", "Backups", "Lineup", "Settings"):
        page.get_by_role("button", name=title, exact=True).click()
        assert_autofill_opt_out(page)
    page.get_by_role("button", name="Keys", exact=True).click()
    open_provider(page, "nvidia_nim")
    assert_autofill_opt_out(page)
    key = api_key_input(page, "NVIDIA_NIM_API_KEY")
    expect(key).to_have_value("")
    expect(key).to_have_attribute("type", "password")
    expect(key).to_have_attribute("autocapitalize", "none")
    expect(key).to_have_attribute("spellcheck", "false")
    expect(key).to_have_attribute("autocorrect", "off")
    expect(page.locator('.field input[type="password"]')).to_have_count(1)
    key.fill("manually-entered-api-key")
    expect(key).to_have_value("manually-entered-api-key")
    expect(page.locator("#saveProvider")).to_be_enabled()


def test_selected_admin_tab_survives_refresh_and_browser_navigation(
    page: Page, admin_base_url: str
):
    page.goto(f"{admin_base_url}/admin/keys")
    for title, path in (
        ("Backups", "/admin/backups"),
        ("Lineup", "/admin/lineup"),
        ("Settings", "/admin/settings"),
        ("Dashboard", "/admin"),
        ("Keys", "/admin/keys"),
    ):
        page.get_by_role("button", name=title, exact=True).click()
        expect(page).to_have_url(f"{admin_base_url}{path}")
        page.reload()
        expect(page.locator("#pageTitle")).to_have_text(title)
        expect(page.get_by_role("button", name=title, exact=True)).to_have_attribute(
            "aria-current", "page"
        )
    page.go_back()
    expect(page.locator("#pageTitle")).to_have_text("Dashboard")
    page.go_forward()
    expect(page.locator("#pageTitle")).to_have_text("Keys")


def test_admin_storage_denial_keeps_admin_usable(page: Page, admin_base_url: str):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script("""Object.defineProperty(window, 'sessionStorage', {
      get() { throw new DOMException('Storage is denied', 'SecurityError'); }
    });""")
    page.goto(f"{admin_base_url}/admin/keys")
    expect(page.locator('[data-provider="nvidia_nim"]')).to_be_visible()
    page.get_by_role("button", name="Lineup", exact=True).click()
    expect(page.locator("#openAntigravity")).to_be_enabled()
    assert errors == []


def test_admin_loads_current_release_assets_before_rendering_dynamic_content(
    page: Page,
    admin_base_url: str,
) -> None:
    requested_paths: list[str] = []
    page_errors: list[str] = []

    def record_request(request: Request) -> None:
        requested_paths.append(urlsplit(request.url).path)

    def record_page_error(error: Error) -> None:
        page_errors.append(str(error))

    page.on("request", record_request)
    page.on("pageerror", record_page_error)
    page.goto(f"{admin_base_url}/admin/keys")

    expect(page.locator('[data-provider="nvidia_nim"]')).to_be_visible()
    expect(page.locator(".version")).to_have_text(f"Version {package_version()}")
    logo_link = page.get_by_role("link", name="Subscribe to AI Fieldwork on YouTube")
    expect(logo_link).to_be_visible()
    expect(logo_link).to_have_attribute(
        "href", "https://www.youtube.com/@aifieldwork?sub_confirmation=1"
    )
    expect(logo_link).to_have_attribute("target", "_blank")

    versioned_root = f"/admin/assets/{package_version()}"
    assert f"{versioned_root}/app-icon.svg" in requested_paths
    assert f"{versioned_root}/admin.css" in requested_paths
    assert f"{versioned_root}/model_combobox.js" in requested_paths
    assert f"{versioned_root}/form_controls.js" in requested_paths
    assert f"{versioned_root}/admin.js" in requested_paths
    assert "/admin/assets/admin.css" not in requested_paths
    assert "/admin/assets/model_combobox.js" not in requested_paths
    assert "/admin/assets/admin.js" not in requested_paths
    assert not any("/chat_sessions." in path for path in requested_paths)
    assert not any("/code_sessions." in path for path in requested_paths)
    assert page_errors == []

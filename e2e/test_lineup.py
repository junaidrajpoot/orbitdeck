"""The menu lists Default, the names, then the providers' own models."""

import json

from playwright.sync_api import Page, Route, expect

from tests.wire_payload import decode_object


def _open(page: Page, admin_base_url: str) -> None:
    page.goto(f"{admin_base_url}/admin/lineup")
    expect(page.locator(".lineup-row")).to_have_count(16)


def test_menu_order_and_company_icons(page: Page, admin_base_url: str):
    _open(page, admin_base_url)
    entries = page.locator("#pickerList .picker-row")
    expect(entries.nth(0)).to_have_text("Default")
    expect(entries.nth(1)).to_have_text("Gemini Hydrogen")
    expect(entries.nth(8)).to_have_text("Claude Opus 5.6")
    expect(entries.nth(14)).to_have_text("GPT-6.3 Astra")
    expect(entries.nth(17)).to_contain_text("(OpenRouter)")
    icons = page.locator("#pickerList img")
    for index, company in ((1, "Google"), (8, "Anthropic"), (14, "OpenAI")):
        expect(icons.nth(index)).to_have_attribute("alt", company)
    broken: int = page.evaluate(
        "[...document.querySelectorAll('#pickerList img')]"
        ".filter(icon => icon.complete && !icon.naturalWidth).length"
    )
    assert broken == 0
    page.locator("#field-ANTIGRAVITY_ALL_MODELS").uncheck()
    expect(entries).to_have_count(17)


def test_a_model_is_chosen_behind_a_name_and_saved(page: Page, admin_base_url: str):
    _open(page, admin_base_url)
    row = page.locator('[data-lineup-name="claude-opus-5-6"]')
    expect(row).to_contain_text("Answered by Default")
    model = page.get_by_role("combobox", name="Model behind Claude Opus 5.6")
    model.click()
    page.get_by_role("option", name="open_router/vendor/model-b").click()
    expect(model).to_have_value("open_router/vendor/model-b")
    expect(row).to_contain_text("vendor/model-b on OpenRouter")
    page.get_by_role("checkbox", name="Show GPT-6 Astra in Antigravity").uncheck()
    expect(page.locator('[data-picker-name="gpt-6-astra"]')).to_have_count(0)
    with page.expect_response("**/admin/api/config/apply") as saved:
        page.locator("#applyButton").click()
    assert saved.value.json()["applied"] is True
    payload = saved.value.request.post_data_json
    assert isinstance(payload, dict)
    assert json.loads(payload["values"]["LINEUP"]) == {
        "claude-opus-5-6": "open_router/vendor/model-b",
        "gpt-6-astra": "off",
    }

    page.reload()
    expect(model).to_have_value("open_router/vendor/model-b")
    model.click()
    page.get_by_role("option", name="Uses Default", exact=True).click()
    expect(model).to_have_value("")
    expect(row).to_contain_text("Answered by Default")


def test_a_long_list_is_cut_to_what_antigravity_shows(page: Page, admin_base_url: str):
    def many(route: Route) -> None:
        body = decode_object(route.fetch().text())
        body["provider_models"] = [
            {
                "ref": f"open_router/v/m{index}",
                "label": f"M{index} (OpenRouter)",
                "provider": "open_router",
                "turn": index,
            }
            for index in range(60)
        ]
        route.fulfill(body=json.dumps(body), content_type="application/json")

    page.route("**/admin/api/lineup", many)
    _open(page, admin_base_url)
    entries = page.locator("#pickerList .picker-row")
    expect(entries).to_have_count(32)
    note = page.locator("#providerModelsNote")
    expect(note).to_contain_text("so the best 15 are listed")
    page.get_by_role("checkbox", name="Show GPT-6 Astra in Antigravity").uncheck()
    expect(entries).to_have_count(32)
    expect(note).to_contain_text("so the best 16 are listed")

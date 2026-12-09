"""E2E: Swagger UI на /docs — Try it out для GET /cats/{id}/availability (додаткове завдання варіанта 7)."""
import json
from datetime import date

from playwright.sync_api import Page, expect

OPERATION = "#operations-default-cat_availability_cats__cat_id__availability_get"


def test_docs_page_lists_availability_endpoint(page: Page, base_url):
    page.goto(f"{base_url}/docs")
    expect(page).to_have_title("Котокафе «Мур» - Swagger UI")
    expect(page.locator(OPERATION)).to_be_visible()


def test_try_it_out_returns_cat_availability(page: Page, base_url):
    page.goto(f"{base_url}/docs")
    operation = page.locator(OPERATION)
    operation.locator(".opblock-summary").click()                     # розгорнути операцію
    operation.get_by_role("button", name="Try it out").click()

    operation.locator("tr[data-param-name='cat_id'] input").fill("1")
    # момент — сьогодні о 15:00, щоб тест проходив і тоді, коли кафе зачинене
    operation.locator("tr[data-param-name='at'] input").fill(f"{date.today()}T15:00:00")
    operation.get_by_role("button", name="Execute").click()

    live = operation.locator(".live-responses-table")
    expect(live.locator("tr.response .response-col_status")).to_have_text("200")
    body = live.locator("tr.response .response-col_description .microlight").first
    expect(body).to_contain_text("Мурка")
    assert json.loads(body.inner_text()) == {
        "cat_id": 1, "name": "Мурка", "available": True, "reason": None,
    }


def test_try_it_out_shows_validation_error(page: Page, base_url):
    page.goto(f"{base_url}/docs")
    operation = page.locator(OPERATION)
    operation.locator(".opblock-summary").click()
    operation.get_by_role("button", name="Try it out").click()
    operation.locator("tr[data-param-name='cat_id'] input").fill("1")
    operation.locator("tr[data-param-name='child_age'] input").fill("18")   # дорослий — поза 0..17
    operation.get_by_role("button", name="Execute").click()

    live = operation.locator(".live-responses-table")
    expect(live.locator("tr.response .response-col_status")).to_have_text("422")

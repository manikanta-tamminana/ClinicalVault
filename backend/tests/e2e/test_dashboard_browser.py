"""Real-browser tests for the same-origin dashboard and local API."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from clinicalvault.cli import create_demo
from clinicalvault.ingestion.pipeline import ingest
from playwright.sync_api import Page, expect, sync_playwright


@pytest.fixture
def page():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        browser_page = browser.new_page()
        try:
            yield browser_page
        finally:
            browser.close()


@pytest.fixture(scope="module")
def live_server(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("clinicalvault-browser")
    data_dir = root / "fixture"
    create_demo(data_dir)
    database = root / "browser.sqlite3"
    ingest(data_dir, database, b"synthetic-browser-key-32-bytes-long")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
    environment["CLINICALVAULT_DB"] = str(database)
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "clinicalvault.api.app:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError("Local API process exited before browser test startup.")
            try:
                with urllib.request.urlopen(url + "/health", timeout=1) as response:
                    if response.status == 200:
                        break
            except (OSError, urllib.error.URLError):
                time.sleep(0.15)
        else:
            raise RuntimeError("Local API did not become healthy within 15 seconds.")
        yield url
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def test_real_query_keyboard_mobile_dark_and_console(page: Page, live_server: str) -> None:
    console_errors: list[str] = []
    page.on("pageerror", lambda error: console_errors.append(str(error)))
    page.on(
        "console",
        lambda message: console_errors.append(message.text) if message.type == "error" else None,
    )
    page.goto(live_server, wait_until="networkidle")
    expect(page.get_by_role("heading", name="Research with the right guardrails.")).to_be_visible()
    expect(page.get_by_text("synthetic data")).to_be_visible()
    button = page.get_by_role("button", name="Run cohort query")
    for _ in range(6):
        page.keyboard.press("Tab")
        if page.locator(":focus").get_attribute("id") == "run-query":
            break
    expect(button).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#result")).to_contain_text("11")

    screenshot_dir = Path(__file__).resolve().parents[3] / "docs" / "screenshots"
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(screenshot_dir / "dashboard-desktop.png"), full_page=True)
    page.emulate_media(color_scheme="dark", reduced_motion="reduce")
    assert (
        page.locator("#run-query").evaluate(
            "element => getComputedStyle(element).transitionDuration"
        )
        == "0s"
    )
    assert (
        page.locator("body").evaluate("element => getComputedStyle(element).backgroundColor")
        == "rgb(17, 25, 20)"
    )
    page.screenshot(path=str(screenshot_dir / "dashboard-dark.png"), full_page=True)

    page.set_viewport_size({"width": 390, "height": 844})
    page.emulate_media(color_scheme="light", reduced_motion="reduce")
    page.reload(wait_until="networkidle")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.get_by_role("button", name="Run cohort query").click()
    expect(page.locator("#result")).to_contain_text("11")
    page.screenshot(path=str(screenshot_dir / "dashboard-mobile.png"), full_page=True)
    assert not console_errors


def test_suppressed_response_has_no_count(page: Page, live_server: str) -> None:
    page.route(
        "**/api/v1/research/canonical",
        lambda route: route.fulfill(
            status=200,
            json={
                "status": "SUPPRESSED",
                "message": "Result withheld by the minimum cohort-size policy.",
            },
        ),
    )
    page.goto(live_server)
    page.get_by_role("button", name="Run cohort query").click()
    result = page.locator("#result")
    expect(result).to_contain_text("withheld")
    assert "11" not in result.inner_text()


def test_catalog_backed_builder_runs_real_aggregate(page: Page, live_server: str) -> None:
    page.goto(live_server, wait_until="networkidle")
    expect(page.locator("#run-builder-query")).to_be_enabled()
    page.locator("#diagnosis-filter").select_option("44054006")
    page.locator("#drug-filter").select_option("860975")
    page.locator("#lab-filter").select_option("4548-4")
    page.locator("#lab-unit").select_option("%")
    page.locator("#lab-threshold").fill("5.7")
    page.get_by_role("button", name="Run aggregate query").click()
    expect(page.locator("#builder-result")).to_contain_text("11")

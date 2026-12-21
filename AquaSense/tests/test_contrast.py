"""Set AQUASENSE_CONTRAST_PORT to an isolated local Streamlit port for Chrome checks."""
import os
from pathlib import Path
import re

import pytest
from streamlit.testing.v1 import AppTest


def luminance(color):
    if color.startswith("#"):
        channels = bytes.fromhex(color[1:])
    else:
        assert color.startswith("rgb("), f"Expected opaque RGB, got {color}"
        channels = list(map(int, re.findall(r"\d+", color)))
    values = [v / 255 for v in channels]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values]
    return sum(a * b for a, b in zip(linear, (0.2126, 0.7152, 0.0722), strict=True))


def contrast(foreground, background):
    low, high = sorted(map(luminance, (foreground, background)))
    return (high + 0.05) / (low + 0.05)


def test_status_badge_contrast():
    app = Path(__file__).resolve().parents[1] / "streamlit_app.py"
    page = AppTest.from_file(str(app), default_timeout=60).run()
    assert not page.exception
    css = "\n".join(block.value for block in page.markdown)
    for status in ("good", "moderate", "critical", "not-rated"):
        rule = css.split(f".status-badge-{status} {{", 1)[1].split("}", 1)[0]
        background, foreground = re.findall(r"color:\s*(#[\da-fA-F]{6});", rule)
        assert contrast(foreground, background) >= 4.5, status


@pytest.mark.skipif(not os.getenv("AQUASENSE_CONTRAST_PORT"), reason="requires local app and Chrome")
def test_rendered_manual_controls():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        page.set_default_timeout(60000)
        page.goto(f"http://127.0.0.1:{int(os.environ['AQUASENSE_CONTRAST_PORT'])}")
        generate = page.locator(".st-key-homeGenerate button")
        generate.wait_for()
        colors = generate.evaluate("""e => [getComputedStyle(e.querySelector('p')).color,
                                             getComputedStyle(e).backgroundColor]""")
        assert contrast(*colors) >= 4.5, "Generate Report"
        page.locator(".st-key-homeStart button").click()
        page.locator(".st-key-btn_select_user button").click()
        button = page.get_by_role("button", name="Process and Save Reading")
        button.wait_for()

        def check_label(state):
            page.wait_for_timeout(300)  # allow CSS color transitions to finish
            colors = button.evaluate("""e => [getComputedStyle(e.querySelector('p')).color,
                                                getComputedStyle(e).backgroundColor]""")
            assert contrast(*colors) >= 4.5, (state, colors)

        check_label("normal")
        button.hover()
        check_label("hover")
        page.mouse.move(0, 0)
        page.keyboard.press("Tab")
        button.focus()
        assert button.evaluate("e => e.matches(':focus-visible')")
        check_label("focus")
        button.hover()
        page.mouse.down()
        assert button.evaluate("e => e.matches(':active')")
        check_label("active")
        page.mouse.move(0, 0)
        page.mouse.up()
        # Exercise the disabled style without changing application behaviour.
        button.evaluate("e => e.disabled = true")
        check_label("disabled")

        for selector in ("[data-testid=stTextInputRootElement]", "[data-testid=stNumberInputContainer]",
                         "[data-testid=stSelectbox] [role=group]", "[data-testid=stCheckbox] label > span + div",
                         "[data-testid=stRadioOption] > span + div > div:first-child"):
            controls = page.locator(selector)
            assert controls.count(), selector
            for control in controls.all():
                border, width, surface = control.evaluate("""e => [getComputedStyle(e).borderTopColor,
                    parseFloat(getComputedStyle(e).borderTopWidth),
                    getComputedStyle(e.closest('[data-testid=stSidebar]') || document.body).backgroundColor]""")
                assert width and contrast(border, surface) >= 3, (selector, border, surface)
        browser.close()

"""Optional real-browser checks. Run with python manage.py test browser_checks."""

import re

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from playwright.sync_api import expect, sync_playwright

from mail.management.commands.seed_demo import create_demo


@override_settings(DEBUG=True)
class BrowserChecks(StaticLiveServerTestCase):
    def setUp(self):
        self.address, self.password = create_demo()
        engine = sync_playwright().start()
        self.addCleanup(engine.stop)
        browser = engine.chromium.launch()
        self.addCleanup(browser.close)
        self.page = browser.new_page(viewport={"width": 1440, "height": 900})
        self.page.set_default_timeout(8000)
        self.errors = []
        self.page.on("pageerror", self.errors.append)

    def sign_in(self):
        page = self.page
        page.goto(self.live_server_url)
        page.locator("#id_username").fill(self.address)
        page.locator("#id_password").fill(self.password)
        page.get_by_role("button", name="Sign in").click()
        expect(page.get_by_role("heading", name="Inbox")).to_be_visible()

    def assert_no_overflow(self):
        self.page.wait_for_load_state("load")
        width = self.page.evaluate("document.documentElement.scrollWidth")
        viewport = self.page.viewport_size["width"]
        if width > viewport:
            elements = self.page.evaluate("""
                () => {
                  const overflow = [];
                  for (const node of document.querySelectorAll("body *")) {
                    const rect = node.getBoundingClientRect();
                    if (rect.right > window.innerWidth + 1) {
                      overflow.push([node.tagName, node.className, rect.right]);
                    }
                  }
                  return overflow.slice(0, 10);
                }
            """)
            self.fail(f"Page width {width} exceeds {viewport}. Overflowing elements {elements}")
        self.assertEqual(self.errors, [])

    def test_desktop_autosave_and_delivery(self):
        self.sign_in()
        page = self.page
        page.get_by_role("link", name="Compose", exact=True).click()
        expect(page.locator("#copy-toggle")).to_be_visible()
        page.locator("#id_to").fill(self.address)
        page.locator("#id_subject").fill("Browser round trip")
        page.locator("#id_body").fill("An autosaved note.")
        expect(page.locator("#save-status")).to_have_text("Draft saved")
        expect(page).to_have_url(re.compile(r"/drafts/[\w-]+/$"))
        page.reload()
        expect(page.locator("#id_body")).to_have_value("An autosaved note.")
        page.locator("#files").set_input_files({
            "name": "hello.txt", "mimeType": "text/plain", "buffer": b"hello",
        })
        page.get_by_role("button", name="Send", exact=True).click()
        page.locator(".mail-row .subject", has_text="Browser round trip").click()
        expect(page.locator(".letter")).to_have_text("An autosaved note.")
        expect(page.locator(".file")).to_contain_text("hello.txt")
        page.locator(".reader-tools").get_by_role("button", name="Star", exact=True).click()
        expect(page.locator(".reader-tools .starred")).to_be_visible()
        self.assert_no_overflow()

    def test_mobile_reply_and_navigation(self):
        page = self.page
        page.set_viewport_size({"width": 375, "height": 780})
        self.sign_in()
        self.assert_no_overflow()
        page.get_by_text("Friday design review", exact=True).click()
        expect(page.locator(".reader")).to_be_visible()
        self.assert_no_overflow()
        page.get_by_role("link", name="Reply", exact=True).click()
        expect(page.locator("#id_to")).to_have_value(re.compile("^arjun@"))
        self.assert_no_overflow()
        page.locator("#id_body").fill("See you on Friday.")
        page.get_by_role("button", name="Send", exact=True).click()
        page.locator(".mobile-menu").click()
        page.get_by_role("link", name="Sent", exact=True).click()
        expect(page.get_by_text("Re: Friday design review", exact=True)).to_be_visible()
        self.assert_no_overflow()

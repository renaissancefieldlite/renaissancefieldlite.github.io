from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "enterprise.html").read_text()
JAVASCRIPT = (ROOT / "landing.js").read_text()
CSS = (ROOT / "landing.css").read_text()


def test_existing_site_form_collects_one_manual_followup_inquiry() -> None:
    for name in ("name", "business_name", "email", "phone", "preferred_reply", "message"):
        assert f'name="{name}"' in HTML
    assert 'name="phone" type="tel"' in HTML
    assert 'name="contact_consent" type="hidden" value="yes"' in HTML
    assert 'name="_gotcha"' in HTML
    assert "sends your message to our RFL inbox" in HTML
    assert "No marketing list" in HTML
    assert "one confirmation" not in HTML.lower()
    assert "Sales workspace" not in HTML
    assert "data-enterprise-booking" not in HTML


def test_form_targets_only_the_rfl_worker_after_release() -> None:
    assert 'data-inquiry-endpoint="https://rfl-site-inquiry.uncle-sams-treasures-storefront.workers.dev/v1/inquiries"' in HTML
    assert '<button type="submit">Send private inquiry</button>' in HTML
    assert 'candidate.hostname === "rfl-site-inquiry.uncle-sams-treasures-storefront.workers.dev"' in JAVASCRIPT
    assert 'candidate.pathname === "/v1/inquiries"' in JAVASCRIPT
    assert 'candidate.protocol === "https:"' in JAVASCRIPT
    assert "fetch(endpoint" in JAVASCRIPT
    assert "body: JSON.stringify(payload)" in JAVASCRIPT
    assert 'response.status !== 202' in JAVASCRIPT
    assert 'receipt.status !== "accepted_for_delivery"' in JAVASCRIPT
    assert "Your inquiry was not confirmed as sent" in JAVASCRIPT
    assert "FormSubmit" not in HTML + JAVASCRIPT
    assert "formspree" not in (HTML + JAVASCRIPT).lower()
    assert "Sales workspace" not in JAVASCRIPT


def test_contact_layout_and_manual_direct_link_remain() -> None:
    assert HTML.count('href="#message-us"') == 2
    assert 'href="mailto:info@renaissancefieldlite.com?subject=Enterprise%20AI%20inquiry"' in HTML
    assert "Email us directly at info@renaissancefieldlite.com" in HTML
    for selector in (
        ".enterprise-inquiry", ".enterprise-inquiry-form", ".enterprise-inquiry-grid",
        ".enterprise-inquiry-submit", ".enterprise-inquiry-honeypot",
    ):
        assert selector in CSS
    assert "@media (max-width: 760px)" in CSS

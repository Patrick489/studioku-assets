from playwright.sync_api import sync_playwright
URL = "https://3dmodelhub.io/download/kits/sunward-modern-town/Sunward_Modern_Town_Complete_v02.zip"
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_context(accept_downloads=True).new_page()
    page.goto("https://3dmodelhub.io/kits/sunward-modern-town/", wait_until="networkidle")
    page.wait_for_timeout(8000)
    page.screenshot(path="page.png")
    with page.expect_download(timeout=900000) as d:
        page.evaluate("u => { const a = document.createElement('a'); a.href = u; a.download = ''; document.body.appendChild(a); a.click(); }", URL)
    d.value.save_as("kit.zip")
    b.close()

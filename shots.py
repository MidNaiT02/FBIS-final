from playwright.sync_api import sync_playwright
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 760, "height": 800}, device_scale_factor=2)
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("file:///mnt/user-data/outputs/qazaq_republic_prototype.html")
    # 1: order entry
    pg.select_option("#pr", label="Hoodie Zip (Hoodie)"); pg.select_option("#va", index=3); pg.fill("#cu", "Customer 0457")
    pg.click("#go"); pg.wait_for_timeout(200); pg.screenshot(path="fig/shot1.png", full_page=True)
    # 2: stock tab
    pg.click("nav button[data-t=s]"); pg.select_option("#sp", label="Hoodie Zip (Hoodie)"); pg.wait_for_timeout(200); pg.screenshot(path="fig/shot2.png", full_page=True)
    # 3: status and returns
    pg.click("nav button[data-t=t]"); pg.click("#ot tr:nth-child(2) button"); pg.wait_for_timeout(100)
    pg.select_option("#r2", "size"); pg.click("button[data-r='2']"); pg.wait_for_timeout(200); pg.screenshot(path="fig/shot3.png", full_page=True)
    b.close()
print("errors:", errs)

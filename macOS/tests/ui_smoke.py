"""Optional Chromium smoke test: pip install playwright && playwright install chromium."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from core import empty
import json
import shutil

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True, executable_path=shutil.which("chromium"))
    page=browser.new_page()
    errors=[]
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script("""window.testData = """+json.dumps(empty())+""";
       window.pywebview={api:{load:async()=>testData,connection:async()=>({connected:false}),save:async(data)=>{testData=JSON.parse(JSON.stringify(data));return testData}}};
       window.addEventListener('load',()=>window.dispatchEvent(new Event('pywebviewready')));""")
    page.goto((Path(__file__).resolve().parents[1]/"web/index.html").as_uri())
    page.get_by_role("button",name="Biking",exact=True).click()
    page.get_by_role("button",name="Log ride").click()
    page.locator('[name=title]').fill("Morning ride")
    page.locator('[name=miles]').fill("12")
    page.locator('[name=minutes]').fill("50")
    page.get_by_role("button",name="Save",exact=True).click()
    page.get_by_text("Morning ride",exact=True).wait_for()
    assert page.get_by_text("14.4 mph",exact=False).count()
    page.get_by_role("button",name="Strength",exact=True).click()
    page.get_by_role("button",name="Log strength session").click()
    page.locator('[name=exerciseName]').fill("Squat")
    page.locator('[name=weight]').fill("30")
    page.get_by_role("button",name="Save",exact=True).click()
    page.get_by_role("button",name="Recovery",exact=True).click()
    page.locator('path[data-id="Quads"]').first.click()
    assert "Strength" in page.locator("#notice").inner_text()
    page.get_by_role("button",name="Calendar",exact=True).click()
    page.get_by_role("button",name="Add plan",exact=True).click()
    page.locator('[name=title]').fill("Rest day")
    page.locator('[name=kind]').select_option("rest")
    page.get_by_role("button",name="Save",exact=True).click()
    assert page.get_by_text("Rest day",exact=True).count()
    page.get_by_role("button",name="Overview",exact=True).click()
    assert page.get_by_text("Morning ride",exact=True).count()
    assert not errors, errors
    browser.close()
    print("UI smoke passed")

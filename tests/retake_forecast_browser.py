"""Run against a local checkout: python -m http.server 8765.
In another terminal: python tests/retake_forecast_browser.py (requires Playwright and Chromium).
Optionally set CHROMIUM_EXECUTABLE to an installed Chromium binary.
"""
import json
from playwright.sync_api import sync_playwright, expect
def course(code, grade, credit=3):
    return dict(code=code,name=code,grade=grade,credit=str(credit),isCustom=True)
def visit(browser, years=None):
    p=browser.new_page()
    p.on("dialog", lambda d:d.accept())
    errors = []
    p.on("pageerror", lambda err: errors.append(str(err)))
    p.test_errors = errors
    state=dict(currentDeck="deck1",deckCount=2,version="2.1",decks={"deck1":{"name":"Test 1","years":years or {"1":{"1":[course("QA101","C")]}}},"deck2":{"name":"Test 2","years":{"1":{"1":[course("QA201","C+")]}}}})
    # Route external analytics only; app and its data come from the real local checkout.
    p.route("**/googletagmanager.com/**",lambda route:route.abort())
    p.add_init_script("if (!localStorage.getItem('graduationCalculatorData')) localStorage.setItem('graduationCalculatorData',"+json.dumps(json.dumps(state))+");")
    p.goto("http://127.0.0.1:8765/",wait_until="load",timeout=40000)
    expect(p.locator(".taken-course").first).to_be_visible(timeout=15000)
    return p
def popup(p):
    p.click("#gpa-goal-btn")
    p.locator("#target-gpa-input").fill("3")
    p.locator("#total-remaining-credits").fill("3")
    p.click("#retake-courses-btn")
def check(b):
    p=visit(b)
    popup(p)
    rows=p.locator(".retake-course-row")
    expect(rows).to_have_count(1)  # the alternative deck is not included
    row=rows.first
    grade=row.locator("select")
    expect(grade.locator("option[value='A+']")).to_have_count(0)
    expect(grade.locator("option[value='A']")).to_have_count(1)
    grade.select_option("D")
    expect(row.locator(".retake-effect")).to_have_text("0.0")
    p.click("#retake-save-btn")
    expect(p.locator("#reflected-gpa-result")).to_have_text("2.00")
    expect(p.locator("#required-gpa-result")).to_have_text("4.00")
    grade.select_option("A")
    p.click("#retake-save-btn")
    expect(p.locator("#reflected-gpa-result")).to_have_text("4.00")
    expect(p.locator("#required-gpa-result")).to_have_text("2.00")
    p.click("#retake-courses-close-btn")
    p.locator("#target-gpa-input").fill("3.5")
    expect(p.locator("#reflected-gpa-result")).to_have_text("4.00")
    expect(p.locator("#required-gpa-result")).to_have_text("3.00")
    p.click("#retake-courses-btn")
    expect(grade).to_have_value("A")
    expect(p.locator("#overall-gpa")).to_have_text("2.00")
    expect(p.locator(".taken-course").first).to_have_attribute("data-grade","C")
    assert not p.test_errors, p.test_errors
    p.close()

def check_repeat(b):
    p=visit(b,{"1":{"1":[course("SJ261","C+")],"2":[course("ARDE235","C")]}})
    popup(p)
    expect(p.locator(".retake-course-row")).to_have_count(1)
    grade=p.locator(".retake-grade-select")
    expect(grade.locator("option[value='A']")).to_have_count(0)
    expect(grade.locator("option[value='B+']")).to_have_count(1)
    grade.select_option("D")
    p.click("#retake-save-btn")
    expect(p.locator("#reflected-gpa-result")).to_have_text("2.50")
    grade.select_option("B+")
    p.click("#retake-save-btn")
    expect(p.locator("#reflected-gpa-result")).to_have_text("3.50")
    expect(p.locator("#overall-gpa")).to_have_text("2.50")
    expect(p.locator(".taken-course")).to_have_count(2)
    assert not p.test_errors, p.test_errors
    p.close()

def check_weighted_plan(b):
    p=visit(b,{"1":{"1":[course("QA101","C"),course("QA102","B"),course("QA103","P")]}})
    popup(p)
    p.locator(".retake-grade-select").select_option("A")
    p.click("#retake-save-btn")
    expect(p.locator("#reflected-gpa-result")).to_have_text("3.50")
    p.click("#retake-courses-close-btn")
    p.locator("#target-gpa-input").fill("3.5")
    p.locator("#total-remaining-credits").fill("6")
    p.click("#toggle-semester-plan")
    p.locator(".semester-credits").first.fill("3")
    p.locator(".semester-gpa").first.fill("3")
    expect(p.locator("#reflected-gpa-result")).to_have_text("3.33")
    expect(p.locator("#required-gpa-result")).to_have_text("4.00")
    assert not p.test_errors, p.test_errors
    p.close()

def check_stale_target_and_abandon(b):
    p = visit(b)
    p.evaluate("""() => localStorage.setItem('retakeChanges', JSON.stringify({
        deck: 'deck1',
        changes: [{ key: JSON.stringify(['course', 'QA101']), targetGrade: 'A+' }]
    }))""")
    popup(p)
    expect(p.locator(".retake-grade-select")).to_have_value("C")
    expect(p.locator("#reflected-gpa-result")).to_have_text("2.00")
    p.locator(".retake-grade-select").select_option("abandon")
    p.click("#retake-save-btn")
    expect(p.locator("#reflected-gpa-result")).to_have_text("0.00")
    expect(p.locator("#required-gpa-result")).to_have_text("3.00")
    expect(p.locator("#overall-gpa")).to_have_text("2.00")
    assert not p.test_errors, p.test_errors
    p.close()

if __name__=="__main__":
    import os
    with sync_playwright() as playwright:
        executable=os.environ.get("CHROMIUM_EXECUTABLE")
        browser=playwright.chromium.launch(executable_path=executable)
        for test in (check, check_repeat, check_weighted_plan, check_stale_target_and_abandon):
            test(browser)
            print(f"{test.__name__}: PASS")

"""End-to-end smoke test through the real UI (API + Vite dev server must be running).

    python scripts/e2e_smoke.py [--base http://127.0.0.1:5173] [--chrome /usr/bin/google-chrome] [--shots /tmp/shots]

Registers a fresh user, completes onboarding, then exercises the main flows and
saves a screenshot of every page. Fails on any uncaught page error.
"""

import argparse
import io
import re
import os
import uuid

from playwright.sync_api import expect, sync_playwright

p = argparse.ArgumentParser()
p.add_argument("--base", default="http://127.0.0.1:5173")
p.add_argument("--chrome", default=None)
p.add_argument("--shots", default="/tmp/shots")
p.add_argument("--dark", action="store_true")
args = p.parse_args()
os.makedirs(args.shots, exist_ok=True)

errors: list[str] = []


def shot(page, name):
    page.wait_for_timeout(600)
    page.screenshot(path=f"{args.shots}/{name}.png", full_page=True)


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=args.chrome, args=["--no-sandbox"])
    ctx = browser.new_context(viewport={"width": 1366, "height": 900}, color_scheme="dark" if args.dark else "light")
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
    page.set_default_timeout(15000)

    # --- register + onboarding ---
    page.goto(f"{args.base}/register")
    page.get_by_label("Name").fill("Ayushman")
    page.get_by_label("Email").fill(f"e2e{uuid.uuid4().hex[:8]}@example.com")
    page.get_by_label("Password").fill("secret123")
    shot(page, "01_register")
    page.get_by_role("button", name="Create account").click()
    expect(page.get_by_text("Let's build your plan")).to_be_visible()

    page.get_by_label("Current weight (kg)").fill("82")
    page.get_by_label("Target weight (kg)").fill("74")
    page.get_by_label("Height (cm)").fill("175")
    page.get_by_label("Waist (cm)").fill("92")
    page.get_by_role("button", name="Male", exact=True).click()
    shot(page, "02_onboarding_body")
    page.get_by_role("button", name="Continue").click()
    page.get_by_label("Fat loss (keep muscle)").check()
    page.get_by_role("button", name="Continue").click()
    page.get_by_role("button", name="Dumbbells").click()
    page.get_by_role("button", name="Continue").click()
    combo = page.get_by_label("Foods you commonly have (pick at least 3)")
    for food in ["Rolled oats", "Egg (whole)", "Dal (cooked", "White rice (cooked)", "Chicken breast (cooked", "Banana", "Roti", "Curd", "Mixed vegetables", "Guava"]:
        combo.fill(food)
        page.get_by_role("option", name=re.compile(re.escape(food))).first.click()
    shot(page, "03_onboarding_food")
    page.get_by_role("button", name="Continue").click()
    page.get_by_role("button", name="Create my plan").click()
    expect(page.get_by_text("Your fitness profile")).to_be_visible()
    shot(page, "04_profile_summary")
    page.get_by_role("button", name="Go to my dashboard").click()

    # --- diary: manual log ---
    page.goto(f"{args.base}/diary")
    page.get_by_role("button", name="Add food").first.click()
    page.get_by_label("Search food").fill("oats")
    page.get_by_role("option", name=re.compile("Rolled oats")).click()
    page.get_by_label("Quantity").fill("50")
    page.get_by_role("button", name="Add", exact=True).click()
    page.get_by_role("button", name="Save 1 item(s)").click()
    expect(page.get_by_text("Rolled oats (dry)")).to_be_visible()

    # --- diary: photo + known quantity (mock AI) ---
    page.get_by_role("button", name="Add food").first.click()
    page.get_by_role("tab", name="Photo").click()
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (120, 90), (230, 180, 90)).save(buf, format="JPEG")
    page.locator("input[type=file]").set_input_files({"name": "thali.jpg", "mimeType": "image/jpeg", "buffer": buf.getvalue()})
    page.get_by_role("button", name="Analyse photo").click()
    expect(page.get_by_text("Photo estimate:")).to_be_visible()
    shot(page, "05_photo_review")
    page.get_by_role("button", name="Save 3 item(s)").click()
    page.wait_for_timeout(500)
    shot(page, "06_diary")

    # --- dashboard ---
    page.goto(f"{args.base}/")
    expect(page.get_by_text("Today's nutrition")).to_be_visible()
    page.get_by_role("button", name="+250 ml").click()
    shot(page, "07_dashboard")

    # --- meal plans ---
    page.goto(f"{args.base}/meal-plans")
    page.get_by_role("button", name="Regenerate").click()
    expect(page.get_by_text("Rule-based planner")).to_be_visible()
    shot(page, "08_meal_plan")
    page.get_by_role("button", name="Replace meal").first.click()
    expect(page.get_by_role("button", name="Use").first).to_be_visible()
    shot(page, "09_meal_alternatives")
    page.get_by_role("button", name="Use").first.click()
    page.get_by_role("button", name="I ate this").first.click()

    # --- budget ---
    page.goto(f"{args.base}/budget")
    expect(page.get_by_text("Weekly budget")).to_be_visible()
    shot(page, "10_budget")

    # --- workouts: start from plan, log, see history ---
    page.goto(f"{args.base}/workouts")
    expect(page.get_by_text("Fat loss, keep muscle")).to_be_visible()
    shot(page, "11_workout_plan")
    page.get_by_role("button", name="Start workout").first.click()
    for i, inp in enumerate(page.get_by_label("kg").all()[:3]):
        inp.fill(str(20 + i * 2.5))
    shot(page, "12_log_workout")
    page.get_by_role("button", name="Finish & save").click()
    expect(page.get_by_text("Strength progression")).to_be_visible()
    shot(page, "13_workout_history")

    # --- cardio ---
    page.goto(f"{args.base}/cardio")
    page.get_by_role("button", name="Running").click()
    page.get_by_label("Distance (km)").fill("5")
    page.get_by_role("button", name="Save activity").click()
    expect(page.get_by_role("cell", name="Running")).to_be_visible()
    shot(page, "14_cardio")

    # --- coach ---
    page.goto(f"{args.base}/coach")
    page.get_by_text("How much protein have I consumed today?").click()
    expect(page.get_by_text("Checked:")).to_be_visible()
    page.get_by_label("Message").fill("What should I eat for dinner to meet my protein target?")
    page.get_by_label("Send").click()
    page.wait_for_timeout(1200)
    shot(page, "15_coach")

    for path, name, marker in [
        ("/body", "16_body", "Log measurements"), ("/reports", "17_reports", "Workout consistency"),
        ("/lessons", "18_lessons", "Exercise library"), ("/reminders", "19_reminders", "Workout time"), ("/settings", "20_settings", "Goal & training"),
    ]:
        page.goto(f"{args.base}{path}")
        expect(page.get_by_text(marker).first).to_be_visible()
        shot(page, name)

    # mobile layout
    m = ctx.new_page()
    m.set_viewport_size({"width": 390, "height": 844})
    m.goto(f"{args.base}/")
    expect(m.get_by_text("Today's nutrition")).to_be_visible()
    shot(m, "21_mobile_dashboard")
    browser.close()

real = [e for e in errors if "Download the React DevTools" not in e]
print("\n".join(real) if real else "NO PAGE ERRORS")
print(f"screenshots in {args.shots}")
raise SystemExit(1 if any(e.startswith("pageerror") for e in real) else 0)

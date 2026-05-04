"""
Naukri auto-apply.
- Session crash detection on EVERY driver call (not just top of loop)
- Human pause when bot is stuck — waits for Enter, then continues
- Never revisits applied/external jobs
- Human-like typing and clicking to avoid detection
"""
import time
import random
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import (
    TimeoutException, InvalidSessionIdException, WebDriverException
)
from datetime import datetime
from utils.storage import mark_applied, mark_skipped, is_applied, load_data, normalize_link
from utils.logger import log
from utils.skills_tracker import track_question, track_job_description
from core.browser import human_type, human_click, human_delay, short_delay, long_delay
import config.settings as cfg

# ── Answer map ────────────────────────────────────────────────────────────────
_PROFILE = {
    "current ctc":          cfg.CURRENT_CTC,
    "current salary":       cfg.CURRENT_CTC,
    "current package":      cfg.CURRENT_CTC,
    "present ctc":          cfg.CURRENT_CTC,
    "last ctc":             cfg.CURRENT_CTC,
    "expected ctc":         cfg.EXPECTED_CTC,
    "expected salary":      cfg.EXPECTED_CTC,
    "expected package":     cfg.EXPECTED_CTC,
    "desired ctc":          cfg.EXPECTED_CTC,
    "total experience":     cfg.TOTAL_EXPERIENCE,
    "years of experience":  cfg.TOTAL_EXPERIENCE,
    "how many years":       cfg.TOTAL_EXPERIENCE,
    "relevant experience":  cfg.TOTAL_EXPERIENCE,
    "work experience":      cfg.TOTAL_EXPERIENCE,
    "notice period":        cfg.NOTICE_PERIOD,
    "last working day":     cfg.NOTICE_PERIOD,
    "when can you join":    cfg.NOTICE_PERIOD,
    "joining date":         cfg.NOTICE_PERIOD,
    "preferred location":   cfg.PREFERRED_LOCATION,
    "current location":     cfg.PREFERRED_LOCATION,
    "experience":           cfg.TOTAL_EXPERIENCE,
    "notice":               cfg.NOTICE_PERIOD,
    "location":             cfg.PREFERRED_LOCATION,
    "ctc":                  cfg.CURRENT_CTC,
}
_KEYS = sorted(_PROFILE.keys(), key=len, reverse=True)


def _get_answer(q: str) -> str:
    q = (q or "").lower()
    for k in _KEYS:
        if k in q:
            return _PROFILE[k]

    # ── Smart fallbacks for common question patterns ──────────────────────────

    # "Will you be fine for X lpa?" / "Are you ok with X?" → Yes
    if any(w in q for w in ("will you be fine", "are you ok", "are you comfortable",
                             "would you be", "are you open", "are you willing",
                             "do you agree", "can you join", "are you available")):
        return "Yes"

    # "What is your last working day?" / "When can you join?" → notice period
    if any(w in q for w in ("last working day", "last day", "when can you join",
                             "joining date", "when will you join", "start date",
                             "date of joining")):
        return cfg.NOTICE_PERIOD

    # Salary / CTC / package questions
    if any(w in q for w in ("lpa", "salary", "ctc", "package", "compensation",
                             "remuneration", "pay")):
        # "current" → current CTC, "expected/offered" → expected CTC
        if any(w in q for w in ("current", "present", "existing", "last")):
            return cfg.CURRENT_CTC
        if any(w in q for w in ("expected", "desired", "offered", "fine for",
                                 "ok with", "comfortable with")):
            return cfg.EXPECTED_CTC
        return cfg.CURRENT_CTC

    # Experience questions
    if any(w in q for w in ("year", "exp", "how long", "how much experience",
                             "total exp", "relevant exp")):
        return cfg.TOTAL_EXPERIENCE

    # Notice / availability
    if any(w in q for w in ("notice", "join", "available", "start", "immediate")):
        return cfg.NOTICE_PERIOD

    # Location
    if any(w in q for w in ("locat", "city", "remote", "relocat", "work from")):
        return cfg.PREFERRED_LOCATION

    # Yes/No fallback for questions ending with "?"
    if q.strip().endswith("?"):
        return "Yes"

    # Last resort
    return cfg.TOTAL_EXPERIENCE


def _yes_no(q: str) -> str:
    q = (q or "").lower()
    # Always Yes
    if any(w in q for w in ("relocat", "willing", "residing", "comfortable",
                             "f2f", "face to face", "interview", "wfo", "onsite",
                             "open to", "work from office", "fine for", "ok with",
                             "will you be", "are you ok", "are you fine",
                             "are you comfortable", "would you be", "are you open",
                             "do you agree", "can you")):
        return "yes"
    if any(w in q for w in ("immediate", "joiner", "join immediately")):
        return "yes" if cfg.IMMEDIATE_JOINER.lower() == "yes" else "no"
    return "yes"

# ── Session guard — wraps every driver call ───────────────────────────────────
class SessionDead(Exception):
    pass


def _d(driver, fn, *args, **kwargs):
    """Call a driver function, raise SessionDead if session is gone."""
    try:
        return fn(*args, **kwargs)
    except (InvalidSessionIdException, WebDriverException) as e:
        msg = str(e)
        if any(x in msg for x in ("invalid session id", "target frame detached",
                                   "disconnected", "no such window")):
            raise SessionDead(msg)
        raise


def _alive(driver) -> bool:
    try:
        _ = driver.current_url
        return True
    except Exception:
        return False


# ── Helpers ───────────────────────────────────────────────────────────────────
def _visible(el) -> bool:
    try:
        return el.is_displayed()
    except Exception:
        return False


def _click(driver, el):
    """Human-like click with mouse movement."""
    try:
        actions = ActionChains(driver)
        actions.move_to_element_with_offset(el,
            random.randint(-4, 4), random.randint(-3, 3))
        actions.pause(random.uniform(0.1, 0.35))
        actions.click()
        actions.perform()
    except Exception:
        try:
            el.click()
        except Exception:
            try:
                driver.execute_script("arguments[0].click();", el)
            except Exception:
                pass


def _close_extra_tabs(driver):
    """Close all tabs except the first one. Robust against session issues."""
    try:
        handles = driver.window_handles
        if len(handles) <= 1:
            return
        main = handles[0]
        for h in handles[1:]:
            try:
                driver.switch_to.window(h)
                driver.close()
            except Exception:
                pass
        try:
            driver.switch_to.window(main)
        except Exception:
            pass
    except Exception:
        pass


def _safe_get(driver, url: str) -> bool:
    """
    Navigate to URL. Returns False if session is dead.
    Closes any extra tabs BEFORE navigating to prevent session crashes.
    """
    try:
        _close_extra_tabs(driver)
        driver.get(url)
        return True
    except (InvalidSessionIdException, WebDriverException) as e:
        msg = str(e)
        if any(x in msg for x in ("invalid session id", "target frame detached",
                                   "disconnected", "no such window", "session deleted")):
            raise SessionDead(msg)
        raise
    except Exception as e:
        msg = str(e)
        if any(x in msg for x in ("invalid session id", "target frame detached",
                                   "disconnected", "no such window", "session deleted")):
            raise SessionDead(msg)
        raise


def _company(driver) -> str:
    for sel in ("a.comp-name", ".comp-name", "[class*='companyName']",
                "[class*='company-name']", ".jd-header-comp-name"):
        try:
            t = driver.find_element(By.CSS_SELECTOR, sel).text.strip()
            if t:
                return t
        except Exception:
            pass
    return "Unknown"


def _extract_jd(driver, company: str, url: str):
    """Extract job description text and track skills from it."""
    try:
        jd_selectors = [
            ".job-desc",
            "[class*='job-desc']",
            "[class*='jobDesc']",
            ".jd-desc",
            "[class*='jd-desc']",
            ".description",
            "[class*='description']",
            "section.styles_job-desc-container__txpYf",
            "[class*='job-desc-container']",
        ]
        jd_text = ""
        for sel in jd_selectors:
            try:
                el = driver.find_element(By.CSS_SELECTOR, sel)
                text = el.text.strip()
                if len(text) > 100:
                    jd_text = text
                    break
            except Exception:
                pass

        # Fallback: get keyskills section
        if not jd_text:
            try:
                ks = driver.find_element(By.CSS_SELECTOR,
                    "[class*='key-skill'], [class*='keySkill'], .styles_key-skill__GIPn_")
                jd_text = ks.text.strip()
            except Exception:
                pass

        if jd_text:
            track_job_description(company, url, jd_text)
    except Exception:
        pass


# ── External detection — checks apply button ONLY ─────────────────────────────
def _is_external(driver) -> bool:
    try:
        # If a normal Apply button exists → NOT external
        for sel in ("button.apply-button", "button[class*='apply-button']",
                    "button[class*='applyButton']", "#apply-button"):
            btns = driver.find_elements(By.CSS_SELECTOR, sel)
            for b in btns:
                try:
                    t = (b.text or "").strip().lower()
                    if t in ("apply", "apply now", "easy apply") and b.is_displayed():
                        return False
                except Exception:
                    pass
        # Check for explicit "Apply on Company Site" button
        ext = driver.find_elements(By.XPATH,
            "//button[contains(translate(normalize-space(.),"
            "'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),"
            "'apply on company site')]"
            "|//a[contains(translate(normalize-space(.),"
            "'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),"
            "'apply on company site')]")
        return any(e.is_displayed() for e in ext)
    except Exception:
        return False


# ── Find apply button ─────────────────────────────────────────────────────────
def _find_apply_btn(driver):
    for sel in ("button.apply-button", "button[class*='apply-button']",
                "button[class*='applyButton']"):
        try:
            btn = WebDriverWait(driver, 3).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, sel)))
            if "company site" not in (btn.text or "").lower():
                return btn
        except Exception:
            pass
    try:
        return WebDriverWait(driver, 2).until(EC.element_to_be_clickable((By.XPATH,
            "//button[contains(translate(normalize-space(.),"
            "'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'apply')"
            " and not(contains(translate(normalize-space(.),"
            "'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'company site'))]")))
    except Exception:
        return None


# ── Chatbot helpers ───────────────────────────────────────────────────────────
_SKIP_WORDS = {"back", "cancel", "close", "skip", "save", "saved", ""}


def _get_chatbot(driver):
    for sel in (".chatbot_Drawer", "[class*='chatbot_Drawer']"):
        for el in driver.find_elements(By.CSS_SELECTOR, sel):
            if _visible(el):
                return el
    return None


def _get_last_question(cb) -> str:
    try:
        for item in reversed(cb.find_elements(By.CSS_SELECTOR, "li.botItem")):
            try:
                t = item.find_element(By.CSS_SELECTOR, ".botMsg span").text.strip()
                if t and len(t) > 4:
                    return t
            except Exception:
                pass
    except Exception:
        pass
    return ""


def _find_chips(cb) -> list:
    for sel in ("ul.chipList li", "[class*='chipList'] li", "li.chipItem",
                "[class*='chipItem']",
                "ul.list li:not(.botItem):not(.botLogo):not(.userItem)"):
        try:
            found = [c for c in cb.find_elements(By.CSS_SELECTOR, sel)
                     if _visible(c) and c.text.strip().lower() not in _SKIP_WORDS]
            if found:
                return found
        except Exception:
            pass
    return []


def _type_div(driver, el, text: str):
    """Type into contenteditable div — human-like character by character."""
    # Clear first
    driver.execute_script(
        "arguments[0].innerHTML='';"
        "arguments[0].dispatchEvent(new Event('input',{bubbles:true}));",
        el)
    time.sleep(0.2)
    # Type character by character
    for char in str(text):
        driver.execute_script(
            "arguments[0].innerHTML += arguments[1];"
            "arguments[0].dispatchEvent(new Event('input',{bubbles:true}));",
            el, char)
        time.sleep(random.uniform(0.04, 0.15))


def _human_type(element, text: str):
    """Type like a human — random delays between keystrokes."""
    element.click()
    time.sleep(random.uniform(0.1, 0.3))
    for char in str(text):
        element.send_keys(char)
        time.sleep(random.uniform(0.05, 0.18))


def _send(cb, driver) -> bool:
    try:
        _click(driver, cb.find_element(By.CSS_SELECTOR, "div.sendMsg"))
        time.sleep(1.2)
        return True
    except Exception:
        return False


# ── One chatbot step ──────────────────────────────────────────────────────────
def _chatbot_step(driver) -> bool:
    cb = _get_chatbot(driver)
    if not cb:
        return False

    question = _get_last_question(cb)
    if not question:
        return False

    # Skip Naukri's "No worries" / error acknowledgement messages — not real questions
    skip_phrases = ("no worries", "thank you", "great", "noted", "got it",
                    "please wait", "kindly answer", "successfully")
    if any(p in question.lower() for p in skip_phrases):
        # Just click Send/Save to acknowledge and move on
        if _send(cb, driver):
            log(f"   ⏩ Skipped ack message")
            return True
        return False

    log(f"   💬 Q: '{question[:80]}'")
    track_question(question)

    q = question.lower()
    chips = _find_chips(cb)

    if chips:
        log(f"   🔘 Options: {[c.text.strip() for c in chips[:5]]}")
        # Notice / slot / joining
        if any(w in q for w in ("notice","join","available","immediate","slot","shift")):
            nv = cfg.NOTICE_PERIOD.lower().replace(" days","").replace(" day","")
            for c in chips:
                ct = c.text.strip().lower()
                if nv in ct or ct in nv:
                    _click(driver, c); log(f"   ✅ '{c.text.strip()}'"); time.sleep(0.8); return True
            # Try "immediate" chip
            for c in chips:
                if "immediate" in c.text.lower():
                    _click(driver, c); log(f"   ✅ '{c.text.strip()}'"); time.sleep(0.8); return True
            _click(driver, chips[0]); log(f"   ✅ '{chips[0].text.strip()}'"); time.sleep(0.8); return True
        # City / location
        if any(w in q for w in ("city","locat","residing","relocat","select the city","work from")):
            for c in chips:
                if cfg.PREFERRED_LOCATION.lower() in c.text.lower():
                    _click(driver, c); log(f"   ✅ '{c.text.strip()}'"); time.sleep(0.8); return True
            _click(driver, chips[0]); log(f"   ✅ '{chips[0].text.strip()}'"); time.sleep(0.8); return True
        # Yes/No
        texts = [c.text.strip().lower() for c in chips]
        if any(t in texts for t in ("yes","no")):
            pref = _yes_no(question)
            for c in chips:
                if c.text.strip().lower() == pref:
                    _click(driver, c); log(f"   ✅ '{c.text.strip()}'"); time.sleep(0.8); return True
        # Generic match
        ans = _get_answer(question)
        for c in chips:
            if ans.lower() in c.text.lower():
                _click(driver, c); log(f"   ✅ '{c.text.strip()}'"); time.sleep(0.8); return True
        # First chip fallback
        _click(driver, chips[0]); log(f"   ✅ '{chips[0].text.strip()}'"); time.sleep(0.8); return True

    # ── Real <input> text field ───────────────────────────────────────────────
    try:
        for inp_sel in (
            "input[type='text']", "input[type='number']",
            "input:not([type='hidden']):not([type='file']):not([type='submit'])"
        ):
            inputs = [i for i in cb.find_elements(By.CSS_SELECTOR, inp_sel)
                      if _visible(i) and i.is_enabled()]
            if inputs:
                inp = inputs[0]
                ans = _get_answer(question)
                # Clear properly then type like a human
                inp.click()
                time.sleep(0.2)
                inp.send_keys(Keys.CONTROL + "a")
                time.sleep(0.1)
                inp.send_keys(Keys.DELETE)
                time.sleep(0.1)
                inp.clear()
                _human_type(inp, ans)
                log(f"   ✏️  input: '{ans}'")
                time.sleep(0.3)
                if not _send(cb, driver):
                    for b in cb.find_elements(By.XPATH, ".//button | .//div[@class='sendMsg']"):
                        if b.text.strip().lower() in ("save", "send", "submit") and _visible(b):
                            _click(driver, b)
                            time.sleep(1.2)
                            break
                return True
    except Exception:
        pass

    # ── contenteditable div ───────────────────────────────────────────────────
    try:
        inp = cb.find_element(By.CSS_SELECTOR, "div.textArea[contenteditable='true']")
        if _visible(inp):
            ans = _get_answer(question)
            _type_div(driver, inp, ans)
            log(f"   ✏️  div: '{ans}'")
            if not _send(cb, driver):
                inp.send_keys(Keys.RETURN)
                time.sleep(1.2)
            return True
    except Exception:
        pass

    return False


# ── Classic form fill ─────────────────────────────────────────────────────────
def _fill_form(driver):
    try:
        for el in driver.find_elements(By.XPATH, "//input|//textarea|//select"):
            try:
                if not _visible(el) or not el.is_enabled():
                    continue
                tag = el.tag_name.lower()
                if tag == "input":
                    itype = (el.get_attribute("type") or "").lower()
                    if itype in ("checkbox","radio","hidden","file","button","submit","reset"):
                        continue
                label = (el.get_attribute("aria-label") or
                         el.get_attribute("placeholder") or
                         el.get_attribute("name") or "")
                if not label:
                    eid = el.get_attribute("id") or ""
                    if eid:
                        try:
                            label = driver.find_element(By.XPATH, f"//label[@for='{eid}']").text
                        except Exception:
                            pass
                ans = _get_answer(label)
                if not ans:
                    continue
                if tag == "select":
                    from selenium.webdriver.support.ui import Select
                    s = Select(el)
                    for opt in s.options:
                        if ans.lower() in opt.text.lower():
                            s.select_by_visible_text(opt.text); break
                    else:
                        if len(s.options) > 1: s.select_by_index(1)
                else:
                    if not (el.get_attribute("value") or "").strip():
                        el.clear(); el.send_keys(ans)
            except Exception:
                pass
    except Exception:
        pass


# ── Action button ─────────────────────────────────────────────────────────────
_PRI = ("submit","apply now","apply","save and continue","save","next","continue","proceed","finish")
_SKIP_BTN = {"back","cancel","close","previous","skip"}


def _click_action(driver) -> bool:
    # Only look inside modal/dialog containers — NOT the whole page
    # This prevents clicking the job "Save" button instead of the apply flow button
    for sel in ("[role='dialog'] button", "[class*='modal'] button",
                "[class*='overlay'] button", "[class*='applyModal'] button"):
        try:
            for p in _PRI:
                for b in driver.find_elements(By.CSS_SELECTOR, sel):
                    t = (b.text or "").strip().lower()
                    if p in t and "company site" not in t and _visible(b) and b.is_enabled():
                        _click(driver, b); log(f"   ▶ '{b.text.strip()}'"); return True
        except Exception:
            pass
    # Fallback: page buttons — but SKIP the job-level Save button
    # (job Save button has class 'styles_save-job-button' on Naukri)
    try:
        for b in driver.find_elements(By.XPATH, "//button|//input[@type='submit']"):
            cls = (b.get_attribute("class") or "").lower()
            if "save-job" in cls or "savejob" in cls:
                continue   # skip the job bookmark button
            t = (b.text or b.get_attribute("value") or "").strip().lower()
            if any(p in t for p in _PRI) and "company site" not in t and t not in _SKIP_BTN:
                if _visible(b) and b.is_enabled():
                    _click(driver, b); log(f"   ▶ '{t}'"); return True
    except Exception:
        pass
    return False


# ── Success / already applied ─────────────────────────────────────────────────
def _success(driver) -> bool:
    kw = ("application submitted", "successfully applied", "applied successfully",
          "you have applied", "application has been submitted", "thank you for applying",
          "your application has been", "successfully submitted",
          "applied to")   # covers "Applied to React Developer"
    try:
        # Check URL — Naukri redirects to /myapply/saveApply on success
        url = driver.current_url.lower()
        if "myapply/saveapply" in url or "applyconfirmation" in url:
            return True
        # Check page title
        title = driver.title.lower()
        if "apply confirmation" in title or "applied" in title:
            return True
        # Check body text
        body = driver.find_element(By.TAG_NAME, "body").text.lower()
        return any(k in body for k in kw)
    except Exception:
        return False


def _already(driver) -> bool:
    try:
        body = driver.find_element(By.TAG_NAME, "body").text.lower()
        return any(k in body for k in ("already applied","you have already applied","applied on"))
    except Exception:
        return False


# ── Human takeover ────────────────────────────────────────────────────────────
def _human_pause(question: str, company: str, driver) -> bool:
    """
    Bot goes completely silent and WATCHES the chatbot.
    When you click Save/Send (new message appears in chat),
    bot automatically resumes — no Enter needed.
    Waits up to 5 minutes.
    """
    print("\n" + "="*65)
    print("🤚  BOT PAUSED — ANSWER THIS YOURSELF")
    print(f"   Company : {company}")
    print(f"   Question: {question[:120]}")
    print("="*65)
    print("👉  Type your answer and click Save in the browser.")
    print("    Bot will auto-resume when you click Save.")
    print("="*65 + "\n")
    log(f"   ⏸️  Watching for your answer: '{question[:60]}'")

    # Snapshot current chat state
    try:
        cb = _get_chatbot(driver)
        before_items = _get_chat_items(cb) if cb else []
        before_count = len(before_items)
        before_last  = before_items[-1] if before_items else ""
    except Exception:
        before_count = 0
        before_last  = ""

    # Poll every 2 seconds for up to 5 minutes (150 checks)
    for _ in range(150):
        time.sleep(2)
        try:
            # Check success first
            if _success(driver):
                log("   ✅ Success detected after human answer")
                return True
            if _already(driver):
                log("   ℹ️  Already applied")
                return True

            # Check if new message appeared (you clicked Save)
            cb = _get_chatbot(driver)
            if cb:
                cur_items = _get_chat_items(cb)
                cur_count = len(cur_items)
                cur_last  = cur_items[-1] if cur_items else ""

                if cur_count > before_count or cur_last != before_last:
                    log(f"   ▶ Detected your answer — resuming bot")
                    time.sleep(1)
                    return None  # None = continue flow, not done yet

            else:
                # Chatbot closed — application likely submitted
                if _success(driver):
                    return True
                return None

        except Exception:
            pass

    log("   ⏰ 5 min timeout — moving to next job")
    return False


def _get_chat_items(cb) -> list:
    """Get all message texts from chatbot (bot + user messages)."""
    items = []
    try:
        for el in cb.find_elements(By.CSS_SELECTOR,
                                   "li.botItem, li.userItem, li.chatbot_ListItem"):
            t = el.text.strip()
            if t:
                items.append(t)
    except Exception:
        pass
    return items


# ── Full application flow ─────────────────────────────────────────────────────
def _run_flow(driver, company: str) -> bool:
    """
    Rules:
    - No recruiter questions → bot applies automatically
    - Recruiter asks questions → bot answers what it can automatically
    - Bot can't answer a question → pause for human, wait for Enter
    - After Enter → check if done, if not continue (don't skip next questions)
    - Each job is independent — stuck tracking resets per job
    """
    last_q        = ""
    stuck_count   = 0

    for step in range(1, 30):
        time.sleep(1.5)

        # Always check success first — catches myapply/saveApply URL too
        if _success(driver):
            log(f"   ✅ Applied (step {step})")
            return True
        if _already(driver):
            log(f"   ℹ️  Already applied")
            return True

        cb = _get_chatbot(driver)

        if cb:
            cur_q = _get_last_question(cb)

            if not cur_q:
                # Chatbot open but no question yet — wait
                continue

            # New question → reset stuck counter
            if cur_q != last_q:
                stuck_count = 0
                last_q = cur_q

            # Bot tries to answer automatically
            answered = _chatbot_step(driver)
            if answered:
                # Bot answered — wait for next question
                time.sleep(1)
                continue

            # Bot couldn't answer → increment stuck
            stuck_count += 1

            # After 1 failed attempt → hand to human
            if stuck_count >= 1:
                result = _human_pause(cur_q, company, driver)
                if result is True:
                    return True
                if result is False:
                    return False
                # None → human answered one question, reset and continue
                stuck_count = 0
                last_q = ""
                continue

        else:
            # No chatbot — try classic form fill + action button
            _fill_form(driver)
            if not _click_action(driver):
                if _success(driver) or _already(driver):
                    return True
                log(f"   ⚠️  No action at step {step}")
                break

    return _success(driver) or _already(driver)


# ── Main entry point ──────────────────────────────────────────────────────────
def apply_jobs(driver, links: list, max_apply: int = None):
    max_apply = max_apply or cfg.MAX_APPLY
    count = 0

    for link in links:
        if count >= max_apply:
            break

        # Check session before every job
        if not _alive(driver):
            log("💀 Session dead — stopping.")
            break

        if is_applied(link):
            continue

        log(f"🔍 [{count+1}/{max_apply}] {link}")
        try:
            _safe_get(driver, link)

            try:
                WebDriverWait(driver, 6).until(
                    EC.presence_of_element_located(
                        (By.CSS_SELECTOR, "button.apply-button, .comp-name, h1")))
            except TimeoutException:
                pass

            company = _company(driver)
            log(f"   🏢 {company}")

            # ── Extract job description for skills report ──────────────
            _extract_jd(driver, company, link)

            if _is_external(driver):
                mark_skipped(link, company, reason="external")
                log("   ⏭️  External — skipped")
                continue

            btn = _find_apply_btn(driver)
            if not btn:
                mark_skipped(link, company, reason="no_apply_button")
                log("   ❌ No apply button")
                continue

            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
            time.sleep(0.4)
            _click(driver, btn)
            log("   Clicked Apply")
            time.sleep(1.5)

            applied = _run_flow(driver, company)
            _close_extra_tabs(driver)

            if applied:
                mark_applied(link, company)
                log(f"   ✅ Applied: {company}")
                count += 1
            else:
                if not is_applied(link):
                    mark_skipped(link, company, reason="flow_failed")
                    log(f"   ❌ Flow failed: {company}")

        except SessionDead:
            log("💀 Session crashed — stopping immediately.")
            break
        except (InvalidSessionIdException, WebDriverException) as e:
            msg = str(e)
            if any(x in msg for x in ("invalid session id", "target frame detached",
                                       "disconnected", "no such window",
                                       "no such session", "session deleted")):
                log("💀 Session crashed — stopping immediately.")
                break
            log(f"❌ WD error: {msg[:100]}")
            _close_extra_tabs(driver)
        except Exception as e:
            msg = str(e)
            # Catch session errors that bubble up as generic exceptions
            if any(x in msg for x in ("invalid session id", "target frame detached",
                                       "disconnected", "no such window",
                                       "no such session", "session deleted")):
                log("💀 Session crashed (generic) — stopping immediately.")
                break
            log(f"❌ Error: {msg[:120]}")
            _close_extra_tabs(driver)

        # Human-like random pause between jobs (avoids rate limiting)
        time.sleep(random.uniform(2, 5))
        # Occasional longer pause every 5-7 jobs — looks human
        if count > 0 and count % random.randint(5, 7) == 0:
            pause = random.uniform(20, 45)
            log(f"   ☕ Taking a {pause:.0f}s break...")
            time.sleep(pause)

    log(f"🏁 Applied to {count} jobs.")


def today_applications():
    today = datetime.now().strftime("%Y-%m-%d")
    jobs = [j for j in load_data() if j.get("date") == today]
    if not jobs:
        print("No applications today.")
        return []
    for j in jobs:
        print(f"{j['time']} — {j['company']} — {j.get('status','applied')}")
    return jobs

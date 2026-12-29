import re, time, pytest
from playwright.sync_api import expect
from tests.browser.test_judges import EDITING, editor, judges_host  # noqa
pytestmark = pytest.mark.browser

def go(browser, host, mode, delay=None):
    row = EDITING["judges"]; context, page = row.open(browser, host); asked=[]; st={"held":None}; errs=[]
    def rel():
        a, st["held"] = st["held"], None
        for s,m in a or []: s.send(m)
    def stay(d):
        asked.append((d.type, round(time.monotonic()-t0,2)))
        if d.type=="confirm" and st["held"] is not None: rel()
        d.dismiss()
    def relay(sock):
        srv=sock.connect_to_server(); sock.on_message(srv.send)
        srv.on_message(lambda m: sock.send(m) if st["held"] is None else st["held"].append((sock,m)))
    page.on("dialog",stay); page.on("console",lambda m: errs.append(m.text[:90]) if "nvalid" in m.text else None)
    t0=time.monotonic(); out="ok"
    try:
        page.route_web_socket(re.compile("_event"), relay); page.reload()
        f=row.field(page); expect(f).to_have_value(re.compile(r"\S")); save=page.get_by_role("button",name="Save",exact=True)
        page.wait_for_timeout(500)
        if mode=="write":
            st["held"]=[]; f.press("End"); f.press_sequentially("!")
            page.wait_for_timeout(400)
            with page.expect_event("dialog"): row.link(page).click()
            try: save.click(timeout=8000)
            except Exception as e: out="CLICK "+type(e).__name__+str(e)[-300:]
            else:
                try: expect(editor(page)).to_contain_text("Version 2",timeout=4000)
                except AssertionError: out="AFTER"
        else:
            f.press("End"); f.press_sequentially("!"); expect(save).to_be_enabled()
            st["held"]=[]; save.click(); page.wait_for_timeout(400)
            with page.expect_event("dialog"): row.link(page).click()
            try: expect(editor(page)).to_contain_text("Version 2",timeout=4000)
            except AssertionError: out="AFTER"
        out += " crashed" if page.get_by_text("An error occurred while rendering").count() else ""
        return out, asked, errs
    finally: context.close()

@pytest.mark.parametrize("mode",["write","save"])
def test_force(browser, judges_host, mode):
    for i in range(10): print(mode, i, *go(browser, judges_host, mode), flush=True)

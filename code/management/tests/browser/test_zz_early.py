import re, time, pytest
from playwright.sync_api import expect
from tests.browser.test_judges import EDITING, editor, judges_host  # noqa
pytestmark = pytest.mark.browser
JS="""([el, v, now]) => { Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(el,v);
 const r=()=>location.reload(); if(now) setTimeout(r); el.dispatchEvent(new Event('input',{bubbles:true})); }"""
def go(browser, host, wait):
    row=EDITING["judges"]; context,page=row.open(browser,host); st={"held":None}; log=[]; asked=[]
    t0=time.monotonic(); say=lambda *a: log.append(f"{time.monotonic()-t0:6.3f} "+" ".join(map(str,a)))
    def stay(d): asked.append(d.type); say("DIALOG",d.type); d.dismiss()
    def relay(sock):
        srv=sock.connect_to_server(); say("OPEN")
        def up(m): say("->",re.sub(r"reflex___state____state\.management_app___\w+\.?|\"router_data.*","",str(m))[:170]); srv.send(m)
        def down(m):
            s=str(m); r=re.findall(r'"(reset_id_rx_state_|dirty_rx_state_|status_rx_state_)":("?\w+"?)',s)
            if r: say("<-" if st["held"] is None else "<-HELD",r)
            sock.send(m) if st["held"] is None else st["held"].append((sock,m))
        sock.on_message(up); srv.on_message(down)
    page.on("dialog",stay); page.on("console",lambda m: say("CONSOLE",m.text[:100]))
    step="?"
    try:
        page.route_web_socket(re.compile("_event"),relay); page.reload(); f=row.field(page); expect(f).to_have_value(re.compile(r"\S"))
        page.wait_for_timeout(500); typed=f.input_value()+"!"; st["held"]=[]
        with page.expect_event("dialog"): f.evaluate("(el,v)=>("+JS+")([el,v,true])", typed)
        step="kept"; expect(f).to_have_value(typed); say("LINK")
        with page.expect_event("dialog"): row.link(page).click()
        page.wait_for_timeout(wait)
        a,st["held"]=st["held"],None
        say("RELEASE",len(a))
        for s,m in a: s.send(m)
        step="value"; expect(f).to_have_value(typed,timeout=3000); say("TYPE ?")
        f.press("End"); f.press_sequentially("?")
        step="click"; page.get_by_role("button",name="Save",exact=True).click(timeout=5000)
        step="saved"; expect(editor(page)).to_contain_text("Version 2",timeout=4000); step="ok"
    except Exception as e: say("FAILED",step,type(e).__name__)
    finally:
        try: say("END", f.input_value(timeout=500)); 
        except Exception: say("END gone")
        context.close()
    return step,log
@pytest.mark.parametrize("wait",[0,100,1000])
def test_early(browser, judges_host, wait):
    for i in range(4):
        s,l=go(browser,judges_host,wait); print("==",wait,i,s,flush=True)
        if i<1 or (s!="ok" and i<2): print("\n".join(l),flush=True)

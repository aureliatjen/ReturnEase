"""ReturnEase • claim review workstation (Streamlit 1.51)."""
from datetime import datetime, timezone
import os,re
import httpx
import streamlit as st

st.set_page_config(page_title="ReturnEase | E-Commerce Return Risk and Policy Assistant", page_icon="📦", layout="wide")
API = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
state = st.session_state

def api(name, body=None):
    """Allow only the existing internal FastAPI operations. No secrets in the browser."""
    if name not in ("meta", "predict", "agent", "retrieve", "ask", "advisories","case-status","case-search"):
        raise ValueError("Unknown operation.")
    if name == "case-status":
        ticket = body["ticket_id"]
        if not re.fullmatch(r"RF-[0-9A-F]{12}",ticket):
            raise ValueError("Invalid case number")
        name += "?ticket_id="+ticket
        body = {"status":body["status"]}
    get = name in ("meta", "advisories", "case-search")
    params = None
    if name == "case-search":
        params = dict(ticket_id=body.get("query",""),page=body.get("page",1))
        if body.get("status"):
            params["status"] = body["status"]
    try:
        r = httpx.request("GET" if get else "POST", f"{API}/{name}",
                          params=params, json=None if get else body, timeout=12 if get else 180, trust_env=False)
        payload = r.json()
        if r.is_error:
            detail = payload.get("detail")
            if isinstance(detail, list):
                detail = " · ".join(str(i.get("msg", "")) for i in detail)
            raise RuntimeError(detail or "The request could not be completed.")
        return payload
    except (httpx.HTTPError, ValueError) as exc:
        raise RuntimeError("Cannot reach ReturnEase. Check the backend and refresh. Check history before retrying a save.") from exc

# Font data is bundled at the end of the file for offline use.
STYLE = r"""
:host{display:block}
*{box-sizing:border-box}
#desk{
 --bg:#f5f6fa;--surface:#fff;--ink:#182237;--muted:#627087;--line:#e1e6ef;--sub:#f7f8fb;
 --field:#fff;--accent:#5647df;--pale:#efedff;--good:#137861;--goodbg:#e2f6ef;
 --alert:#b94133;--alertbg:#fff0ec;--track:#eef0f5;--coral:#ef675a;--teal:#21af93;--gold:#edaa3e;--purple:#8b7ce9;
 --shadow:0 2px 4px #27344c05,0 5px 16px #27344c03;
 font:14px/1.45 DeskSans,'Segoe UI',Arial,sans-serif;color:var(--ink);background:var(--bg);
 min-height:100vh;letter-spacing:-.16px;color-scheme:light;font-variant-numeric:tabular-nums;
}
#desk.dark{color-scheme:dark;--bg:#101422;--surface:#191f30;--ink:#f5f6ff;--muted:#adb7cf;--line:#303950;--sub:#21293c;--field:#151b2b;--accent:#ada2ff;--pale:#302c54;--good:#68ddbf;--goodbg:#163934;--alert:#ffab98;--alertbg:#452c31;--track:#30384a;--shadow:none}
h1,h2,h3,p{margin:0} h1{font-size:32px;line-height:1.2;letter-spacing:-1.25px} h2{font-size:18px;letter-spacing:-.58px} h3{font-size:15px}
small,.muted,.desc{color:var(--muted)} small{font-size:12px}p{line-height:1.55}
svg{flex:none;display:block}button,input,select,textarea{font:inherit;color:inherit;letter-spacing:inherit}
button,a{-webkit-tap-highlight-color:transparent}button{background:none;border:0;padding:0;cursor:pointer;white-space:nowrap;transition:background .16s,color .16s,border-color .16s}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
button:disabled{opacity:.57;cursor:default} :focus-visible{outline:3px solid #8a80f0;outline-offset:3px}
.flex,.spread,.btn,.ico,.navbtn,.tag,.inp,.link{display:flex;align-items:center;gap:9px}
.spread{justify-content:space-between}
.wrap{width:min(1190px,91%);margin:0 auto}
header{background:var(--surface);border-bottom:1px solid var(--line)}
.top{min-height:74px;gap:34px}
.brand{font-size:21px;font-weight:700;letter-spacing:-.95px;gap:10px}
.logo{border-radius:12px;width:37px;height:37px;display:grid;place-items:center;color:white;background:linear-gradient(145deg,#7767fa,#4838cf);box-shadow:inset 0 1px 1px #ffffff55}
.brand b{color:var(--accent)}
nav{display:flex;align-self:stretch;gap:27px}
.navbtn{color:var(--muted);font-weight:700;padding:0 5px;position:relative}
.navbtn:hover,.active,.link{color:var(--accent)}
.navbtn.active:after{content:'';position:absolute;left:0;right:0;bottom:-1px;height:3px;background:var(--accent);border-radius:3px 3px 0 0}
.tools{gap:7px}.mode{gap:8px;color:var(--muted);font-size:13px;padding-right:17px;margin-right:5px;border-right:1px solid var(--line)}
.dot{display:inline-block;width:8px;height:8px;background:#22b488;border-radius:50%;box-shadow:0 0 0 4px #20b28316}
.round{display:grid;place-items:center;color:var(--muted);width:34px;height:34px;border-radius:9px}
.round:hover,.ghost:hover{background:var(--sub);color:var(--accent)}
.heading{margin:33px 0 24px;gap:16px}.desc{margin-top:6px;font-size:14px}
.columns{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);align-items:start;gap:22px}
.stack{display:grid;gap:18px;min-width:0}
.panel{border:1px solid var(--line);border-radius:18px;background:var(--surface);box-shadow:var(--shadow);min-width:0;padding:23px 26px}
.panelHead{min-height:34px;gap:12px}
.panelHead .flex{gap:11px}
.ico{justify-content:center;color:var(--accent);background:var(--pale);border-radius:10px;width:34px;height:34px;flex:none}
.link{font-size:13px;gap:6px;font-weight:700}
.link:hover{text-decoration:underline}
.link.dim{color:var(--muted);font-weight:400}
.tag{display:inline-flex;gap:6px;font-size:12px;font-weight:700;color:var(--accent);background:var(--pale);padding:5px 10px;border-radius:50px;white-space:nowrap}
.warn{color:var(--alert);background:var(--alertbg)}.ok{color:var(--good);background:var(--goodbg)}
.grid>div:first-child{grid-column:1/-1}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:17px 18px;margin:22px 0 24px}
label.caption{display:block;font-size:13px;font-weight:700;margin:0 0 7px;letter-spacing:-.18px}
.inp,textarea{border-radius:10px;border:1px solid var(--line);background:var(--field);box-shadow:0 1px 2px #15274906}
.inp{position:relative;min-width:0;gap:0;height:44px;padding:0 13px}
.inp:focus-within,textarea:focus{border-color:var(--accent);box-shadow:0 0 0 3px var(--pale)}
.inp>svg{color:var(--muted)}
input,select,textarea{min-width:0;outline:none!important}
.inp input,.inp select{border:0;background:none;width:100%;height:100%;padding:0}
.inp select{appearance:none;cursor:pointer;padding:0 34px 0 13px;text-overflow:ellipsis}
option{background:var(--surface);color:var(--ink)}
.pick{padding:0}
.pick>svg{position:absolute;right:12px;pointer-events:none}
.preset{height:43px;border-radius:11px}
.preset select{font-weight:700;padding:0 38px 0 40px}
.preset>svg:first-child{left:13px;color:var(--accent)}
.presetLabel{font-size:13px;color:var(--muted);margin-right:3px}
.prefix{margin-right:9px;color:var(--muted)}.suffix{font-size:12px;color:var(--muted)}
input[type=number]{appearance:textfield;-moz-appearance:textfield}
input::-webkit-outer-spin-button,input::-webkit-inner-spin-button{-webkit-appearance:none;margin:0}
.step{display:flex;align-items:center;margin-right:-6px;gap:3px}
.step button{height:28px;width:28px;display:grid;place-items:center;color:var(--muted);border-radius:6px;background:var(--sub)}
.step button:hover{background:var(--pale);color:var(--accent)}
hr{border:none;border-top:1px solid var(--line);margin:18px 0}
.switchRow{display:flex;align-items:center;gap:10px;cursor:pointer;min-height:40px;font-size:14px}
.switchRow svg{color:var(--muted)}
.switchRow input{appearance:none;flex:none;position:relative;width:36px;height:21px;border-radius:18px;background:#bdc5d3;margin:0 0 0 auto;cursor:pointer}
.switchRow input:before{content:"";position:absolute;top:3px;left:3px;width:15px;height:15px;border-radius:100%;background:#fff;box-shadow:0 1px 3px #0002;transition:transform .18s}
.switchRow input:checked{background:#6050e7}.switchRow input:checked:before{transform:translateX(15px)}
.switchRow input:focus-visible{box-shadow:0 0 0 3px var(--pale)}
.actions{margin-top:20px;display:flex;gap:12px}.actions button{flex:1}.actions .primary{flex:1.35}
.btn{min-height:45px;border-radius:10px;justify-content:center;padding:0 17px;font-weight:700}
.primary{background:#5948e4;color:white;box-shadow:0 2px 4px #4c3cbd20}
.primary:hover{background:#4738cb}.outline{color:var(--accent);border:1px solid var(--line);background:var(--surface)}
.outline:hover{background:var(--pale)}
.distribution{display:grid;grid-template-columns:36% 1fr;gap:7%;align-items:center;margin:22px 0 18px}
.wheel{position:relative;width:min(100%,168px);aspect-ratio:1;margin:auto;display:grid;place-items:center}
.wheel svg{width:100%;position:absolute;inset:0;transform:rotate(-90deg)}
.center{text-align:center}.center strong{display:block;font-size:clamp(23px,2.4vw,32px);line-height:1.2;letter-spacing:-1.45px}
.center small{font-size:12px}
.legend{display:grid;gap:15px;font-size:13px}
.legend .spread:first-child{font-weight:700}.legend .flex{gap:9px}
.swatch{width:10px;height:10px;border-radius:3px;display:inline-block;flex:none}
.info{display:flex;align-items:flex-start;gap:9px;background:var(--sub);color:var(--muted);font-size:12.5px;padding:11px 13px;border-radius:9px;line-height:1.5}
.info svg{margin-top:1px}
.info.warn{background:var(--alertbg);color:var(--alert)}
.factors{display:grid;gap:14px;margin:17px 0 4px}
.factor{display:grid;align-items:center;grid-template-columns:34% 1fr 75px;gap:12px;font-size:13px}
.factor b{text-align:right;font-size:12.5px}
.track{height:8px;position:relative;background:var(--track);border-radius:50px}
.bar{display:block;background:#7365ed;border-radius:50px;height:100%}
.bar.neg{background:var(--teal)}.negnum{color:var(--good)}
.posnum{color:var(--accent)}
.detail{color:var(--muted);font-size:13px;margin-top:13px}
.break{overflow-wrap:anywhere;white-space:pre-line}
.toolrow{flex-wrap:wrap;font-size:12px;color:var(--muted);margin:12px 0}
footer{color:var(--muted);font-size:12px;gap:10px;padding:23px 0 30px;flex-wrap:wrap}
footer a{color:var(--muted)}
dialog{color:var(--ink);background:var(--surface);width:min(520px,94vw);border:1px solid var(--line);border-radius:21px;padding:25px;box-shadow:0 16px 80px #11182733}
dialog::backdrop{background:#121b3759;backdrop-filter:blur(3px)}
dialog p,.result p{margin:12px 0}
textarea{display:block;resize:vertical;width:100%;padding:12px;min-height:96px}
dialog .btn{margin-top:14px}
code{font-size:12px;overflow-wrap:anywhere}
.banner{margin:0 0 15px;border-radius:12px;padding:13px 16px}
.empty{text-align:center;padding:53px 20px}
.mini{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:14px}
.placeholder{display:grid;gap:17px;margin:25px 0 20px}
.placeholder div{height:10px;background:var(--track);border-radius:8px}
.blankring{height:148px;width:148px;border:13px solid var(--track);border-radius:50%;display:grid;place-items:center;margin:auto;color:var(--muted)}
.inp select:invalid{color:var(--muted)}.mini .tag{font-size:13px}
.empty .ico{margin:0 auto 14px;width:47px;height:47px;border-radius:14px}.empty p{margin-top:5px}
.sources{margin-top:16px;display:grid;gap:12px}
.source{border:1px solid var(--line);border-radius:12px;padding:17px}
.source p{margin:10px 0 14px}.source .link{width:fit-content}
.searchbox{display:flex;gap:12px}.searchbox .inp{flex:1;gap:9px;height:46px}
.suggestions{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
.suggestions button{background:var(--sub);border:1px solid var(--line);border-radius:8px;padding:7px 10px;font-size:13px}
.suggestions button:hover{color:var(--accent)}
details{border-bottom:1px solid var(--line);padding:16px 0}
details:last-child{border-bottom:none}summary{cursor:pointer;overflow-wrap:anywhere}
details[open]>summary{margin-bottom:18px}
#desk.busy button,#desk.busy input,#desk.busy select{pointer-events:none}
#desk.busy{cursor:progress}
.loading{position:fixed;z-index:10;inset:0;background:#1822371a;display:grid;place-items:center}
.loading div{padding:14px 22px;box-shadow:var(--shadow);border-radius:12px;background:var(--surface);font-weight:bold}
.loading div:before{content:"";display:inline-block;border:2px solid var(--line);border-top-color:var(--accent);border-radius:50%;width:14px;height:14px;margin-right:9px;vertical-align:middle;animation:spin 1s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
@media(min-width:1450px){
.wrap{width:min(1320px,88%)}.panel{padding:28px 31px}.heading{margin:40px 0 30px}.grid{gap:22px}.switchRow{min-height:45px}.factors{gap:16px}.wheel{width:180px}
.factor,.legend,.detail,label.caption{font-size:14px}.distribution{margin:26px 0 23px}.inp{height:46px}.top{height:79px}
}
@media(max-width:1110px){
.wrap{width:94%}.panel{padding:20px}.columns{gap:16px}.grid{gap:15px 12px}.top{gap:10px}nav{gap:14px}
.distribution{gap:5%}.legend{gap:12px}.factor{gap:6px;grid-template-columns:39% 1fr 70px}
}
@media(max-width:920px){.mode{display:none}.columns{grid-template-columns:1fr}.wrap{width:min(710px,93%)}.center strong{font-size:29px}.presetLabel{display:none}.top{min-height:65px}.navbtn{font-size:13px;gap:5px}.brand{font-size:19px}.heading h1{font-size:28px}.heading .desc{max-width:360px}.panel{padding:23px}.legend{font-size:14px}}
@media(max-width:740px){
.top{padding-top:14px;flex-wrap:wrap}.tools{order:1}.brand{order:0}nav{order:2;width:100%;height:43px;justify-content:space-between;gap:4px}.mode{display:flex;font-size:12px}.wrap{width:92%}
.heading{margin:23px 0 17px;align-items:stretch;flex-direction:column;gap:12px}.presetLabel{display:block}.preset{flex:1}.searchbox{flex-wrap:wrap}.searchbox .inp{flex-basis:100%}.grid{gap:14px}.panel{border-radius:15px;padding:17px}.desc{font-size:13px}.heading .desc{max-width:none}.searchbox{flex-wrap:wrap}.searchbox>.inp{flex-basis:100%}.searchbox>.btn{flex:1}.summaryButtons{flex-wrap:wrap}
}
@media(max-width:520px){
#desk{font-size:13px}.brand{font-size:18px}.logo{width:31px;height:31px;border-radius:9px}.navbtn{font-size:12px;padding:0;gap:5px}.navbtn svg{width:16px}
h2{font-size:16px}.panelHead .flex{gap:7px}.tag{font-size:11px;padding:5px 8px}.ico{width:29px;height:29px}
.grid{grid-template-columns:1fr 1fr;gap:13px 10px;margin:19px 0}.grid>div:nth-child(3),.grid>div:nth-child(2){grid-column:1/-1}
.inp{padding:0 10px}.pick{padding:0}.step button{width:24px}.btn{font-size:13px;padding:0 11px;gap:6px}
label.caption,.legend{font-size:12px}.distribution{grid-template-columns:1fr;gap:15px;margin:18px 0}.legend{gap:9px;font-size:13px}.wheel{width:142px}
.factor{font-size:12px;grid-template-columns:43% 1fr 63px}.factor b{font-size:11px}.link{font-size:12px}
.actions{gap:7px}.tools{gap:1px}.panel{padding:16px}.mode{padding-right:9px;margin:0}.suffix{display:none}.heading h1{font-size:26px}
}
@media(max-width:380px){.mode,.navbtn svg,.actions svg{display:none}.panel{padding:13px}.tools{gap:2px}.factor{grid-template-columns:42% 1fr 62px}.navbtn{font-size:12px}.tag svg{display:none}}

@media(min-width:921px) and (max-height:830px){
.top{min-height:61px;height:61px}.heading{margin:21px 0 17px}.heading h1{font-size:28px}.desc{margin-top:3px}
.panel{padding:18px 22px}.grid{gap:12px 15px;margin:16px 0 17px}.inp{height:40px}
.switchRow{min-height:36px}.actions{margin-top:16px}.btn{min-height:41px}.stack{gap:14px}
hr{margin:13px 0}.factors{gap:12px;margin:14px 0 0}.distribution{margin:14px 0 13px}
.wheel{width:min(100%,143px)}.legend{gap:12px}.detail{margin-top:10px}.factor{font-size:13px}footer{padding:15px 0}
}
@media(max-width:420px){.mode{display:none}}
/* In-context help, class definitions and explanations */
.fieldHint{display:block;margin-top:5px;font-size:12px;line-height:1.4}
.agentHint{color:var(--muted);font-size:12px;margin-top:11px;gap:7px}
.agentHint svg,.classKey:hover,.classKey[aria-expanded=true]{color:var(--accent)}
.mode.configured .dot{background:var(--gold);box-shadow:0 0 0 4px #e1a5341a}
.mode.offline .dot{background:var(--muted);box-shadow:none}
.mode.failed .dot{background:var(--alert);box-shadow:0 0 0 4px #df635023}
.classKey{font-weight:inherit;gap:7px;text-align:left;white-space:normal}
.classKey svg{color:var(--muted)}
.classNote{padding:10px 13px;background:var(--pale);border-radius:10px;margin:0 0 12px;font-size:13px}
.legend .spread{gap:6px}.legend .spread>b{white-space:nowrap}
.blankring>div{display:grid;justify-items:center;gap:6px}
.guide{display:flex;flex-wrap:wrap;gap:10px 20px;font-size:12px;font-weight:700;margin:16px 0 6px}
.guide span{display:flex;align-items:center;gap:7px}
.guide i{width:18px;height:6px;background:#7365ed;border-radius:4px}
.guide span+span i{background:var(--teal)}
.explain,.queried,.resultMeta,.sourceIds,.range,.pages{font-size:12.5px;color:var(--muted)}
.queried{overflow-wrap:anywhere;margin:0 0 8px}
.resultMeta{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;margin:12px 0;overflow-wrap:anywhere}
.next,.draftBox{padding:15px 17px;border-radius:12px;margin:14px 0}
.next{background:var(--pale);border-left:3px solid var(--accent)}
.next b,.trace code{color:var(--accent)}
.draftBox{border:1px solid var(--line);background:var(--sub)}
.next p{margin:5px 0 0}.draftBox p{margin:8px 0}.response{line-height:1.6}
.references,.trace{padding:12px 0}.trace{padding-bottom:0}
.references summary,.trace summary{font-weight:700;color:var(--accent);font-size:13px}
.sourceIds{font-weight:400;margin-left:6px}.trace ol{padding-left:20px;font-size:13px}
.trace li{margin:5px 0}.trace code{margin-left:6px}
.policyGuide{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:19px;padding-top:17px;border-top:1px solid var(--line)}
.policyGuide div{display:flex;align-items:flex-start;gap:10px;font-size:13px;color:var(--muted)}
.policyGuide b{display:block;color:var(--ink);margin-bottom:3px}
.policyGuide svg{margin-top:2px;color:var(--accent)}
/* Search and status navigation */
#findTicket .link{margin:0 7px}
.tabs{display:flex;flex-wrap:wrap;gap:7px;margin:16px 0}
.tabs button{border:1px solid var(--line);border-radius:9px;padding:7px 12px;font-size:13px;color:var(--muted)}
.tabs button:hover{color:var(--accent)}
.tabs button[aria-pressed=true]{color:var(--accent);background:var(--pale);border-color:var(--pale);font-weight:700}
.tabs b{padding-left:6px}
.range{padding:12px 0;flex-wrap:wrap;border-bottom:1px solid var(--line)}
.notice{font-size:13px;color:var(--good);margin:10px 0}
.ticket>summary{list-style:none}
.ticket>summary::-webkit-details-marker{display:none}
.ticketRow{display:grid;grid-template-columns:1.2fr 1fr .75fr 1fr 17px;align-items:center;gap:15px}
.ticketRow .tag{justify-self:start}.ticketName{display:grid;gap:4px}
.ticketRow>svg{color:var(--muted)}.ticket[open] .ticketRow>svg{transform:rotate(180deg)}
.ticket[open] .ticketName:first-child,.ticket>summary:hover .ticketName:first-child{color:var(--accent)}
.ticket[open]{border-bottom:2px solid var(--line)}
.ticket .stack{gap:15px}
.status1{background:#fff2d3;color:#89540b}.status2{background:var(--goodbg);color:var(--good)}
.dark .status1{background:#533b12;color:#ffdb8c}
.caseDetails{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));padding:16px;gap:15px;background:var(--sub);border-radius:12px}
.caseDetails b{display:block;font-size:13px;overflow-wrap:anywhere}
.caseMenu{flex-wrap:wrap}.caseMenu>.inp{max-width:100%}.pages{margin-top:16px}
@media(min-width:921px) and (max-width:1100px){
.distribution{grid-template-columns:32% 1fr;gap:4%}.blankring{width:118px;height:118px;border-width:10px}.center strong{font-size:24px}
.ticket .panel{padding:15px}.legend .flex{gap:6px}
}
@media(min-width:921px) and (max-height:830px){
.heading{margin:17px 0 13px}.grid{margin:13px 0}.switchRow{min-height:33px}.actions{margin-top:12px}.panel{padding:16px 21px}
.agentHint{margin-top:9px}
}
@media(max-width:920px){
.caseDetails{grid-template-columns:1fr 1fr}.ticketRow{gap:9px;font-size:13px}
}
@media(max-width:740px){
.policyGuide{grid-template-columns:1fr;gap:12px}.ticketRow{grid-template-columns:1fr auto 16px;gap:9px 6px}
.ticketRow .ticketName:nth-child(2){grid-row:2;grid-column:1}.ticketRow>strong{grid-column:2;grid-row:1;justify-self:end}
.ticketRow .tag{grid-row:2;grid-column:2;justify-self:end}.ticketRow>svg{grid-column:3;grid-row:1/3}
}
@media(max-width:520px){
.fieldHint{font-size:11px}.tabs{display:grid;grid-template-columns:1fr 1fr}
.tabs button{padding:8px 2px;font-size:11px;white-space:normal}.tabs b{padding-left:2px}
.caseDetails{gap:10px;padding:10px}.caseDetails small{font-size:11px}.caseDetails b{font-size:12px}
.ticket .panel{padding:14px}.ticketRow .tag{font-size:10px;white-space:normal}
.ticketName small{font-size:11px}.pages .btn{min-height:36px}
.draftBox,.next{padding:12px}.blankring{height:115px;width:115px;border-width:9px}
.classKey{min-height:25px}.guide{gap:6px 10px}
}
@media(max-width:380px){.panelHead{flex-wrap:wrap}.ticketRow .tag{max-width:105px}.actions button{padding:0 6px}}

@media(prefers-reduced-motion:reduce){button,.switchRow input:before{transition:none}}
"""

SCRIPT = r"""
export default function({parentElement, data, setTriggerValue}) {
  const root=parentElement.querySelector('#desk')
  const meta=data.meta, online=meta.hosted_configured
  const names={refund_amount_requested_usd:"Refund amount",days_to_return:"Days to return",previous_dispute_count:"Previous disputes",photo_evidence_provided:"Photo evidence",address_change_before_delivery:"Address change",discount_used:"Discount applied",product_category:"Product category",return_reason:"Return reason"}
  const colors={'Fraudulent Return':'coral','Policy Abuser':'gold','Legitimate':'teal','Wardrobing':'purple'}
  const paths={
    cube:'M12 2 3 7v10l9 5 9-5V7L12 2ZM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5',
    logo:'M3 9V6.5L12 2l9 4.5V17l-9 5-3-1.6M3 6.5l9 4.6 9-4.6M12 11.1v3.3M7 11.5l-4 4 4 4M3 15.5h6a4 4 0 0 1 4 4',
    investigate:'M21 21l-5-5M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0ZM7.5 10.4l2 2 3.8-4',
    book:'M12 6q-4-3-10-1v14q6-2 10 1 4-3 10-1V5Q16 3 12 6v14',
    clock:'M3 11a9 9 0 1 1 1 6M3 5v6h6M12 7v5l3 2',
    moon:'M20.5 14A9 9 0 0 1 10 3.5 9 9 0 1 0 20.5 14Z',
    sun:'M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5M17.5 17.5 19 19M5 19l1.5-1.5M17.5 6.5 19 5',
    help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 2.8q-1 .5-1 2.2m0 3h.01',
    info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v5m0-9h.01',
    pie:'M13.8 2v8h8a9 9 0 0 0-8-8ZM10 4a9 9 0 1 0 10 10H10Z',
    bars:'M5 20V9M12 20V4M19 20v-7',
    arrow:'M4 12h16m-6-6 6 6-6 6',up:'m6 15 6-6 6 6',down:'m6 9 6 6 6-6',
    reset:'M3 5v6h6M3 11a9 9 0 1 1 2 7',
    file:'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Zm0 0v6h6M8 12h8M8 16h6',
    scan:'M8 3H5a2 2 0 0 0-2 2v3m13-5h3a2 2 0 0 1 2 2v3M3 16v3a2 2 0 0 0 2 2h3m8 0h3a2 2 0 0 0 2-2v-3M4 12h16',
    flags:'M12 2 3 6v5q0 7 9 11 9-4 9-11V6ZM12 8v4m0 4h.01',
    photo:'M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2ZM3 17l5-5 4 4 4-6 5 6M10 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0',
    tag:'M3 3h9l9 9-9 9-9-9ZM9 7.5a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0',
    map:'M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
    stars:'m10 4 2.4 6.6L19 13l-6.6 2.4L10 22l-2.4-6.6L1 13l6.6-2.4ZM19 2v6m-3-3h6',
    plus:'M5 12h14M12 5v14',minus:'M5 12h14',close:'m6 6 12 12M6 18 18 6',
    out:'M14 3h7v7M21 3 11 13M10 5H5a2 2 0 0 0-2 2v12q0 2 2 2h12q2 0 2-2v-5',
    check:'m5 12 4 4L19 6',copy:'M9 8h11v13H9ZM5 16H3V3h11v2',
    db:'M21 6c0 5-18 5-18 0s18-5 18 0Zm0 0v12c0 5-18 5-18 0V6m0 6c0 5 18 5 18 0'
  }
  const icon=(k,n=18)=>`<svg aria-hidden="true" width="${n}" height="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[k]}"/></svg>`
  const esc=s=>String(s??'').replace(/[&<>"']/g,a=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[a]))
  const $=s=>root.querySelector(s)
  const s=data.view
  const last=data.service||{}
  const connection= !online ? 'Local mode' : !last.at ? 'Gemini configured' : last.ok ? 'Gemini responded' : 'Request failed'
  const serviceNote=!last.at?'No hosted request has been verified in this session.':
    (last.ok?'Last hosted request succeeded':'Last hosted request failed')+' · '+new Date(last.at).toLocaleString()
  const definitions={
    'Fraudulent Return':'Possible deception, such as returning a different item to obtain a refund.',
    'Legitimate':'A routine return, such as receiving the wrong product.',
    'Policy Abuser':'Possible misuse of return rules, such as repeatedly exploiting a loophole.',
    'Wardrobing':'Possible temporary use before returning an item, such as wearing a dress to an event.'
  }
  function legendKey(k){
    return `<button type="button" class="flex classKey" data-class="${esc(k)}" aria-label="Explain ${esc(k)}" aria-expanded="false"><i class="swatch" style="background:var(--${colors[k]})"></i>${esc(k)}${icon('info',14)}</button>`
  }
  const explainClass=(button,pin)=>{
    const section=button.closest('.panel')
    const note=section.querySelector('.classNote')
    if(!note)return
    const key=button.dataset.class
    if(pin)note.dataset.pinned=note.dataset.pinned===key?'':key
    if(!pin && note.dataset.pinned)return
    const active=pin?note.dataset.pinned:key
    note.hidden=!active
    note.textContent=active?definitions[active]:''
    section.querySelectorAll('.classKey').forEach(el=>el.setAttribute('aria-expanded',String(el.dataset.class===active)))
  }
  const tabs=[['investigate','Investigate'],['book','Policy library'],['clock','Case history']]
  const top=(k,name,end='')=>`<div class="panelHead spread"><div class="flex"><span class="ico">${icon(k,19)}</span><h2>${name}</h2></div>${end}</div>`
  const btn=(key,body,kind='link')=>`<button type="button" data-do="${key}" class="${kind}">${body}</button>`
  const round=(k,title)=>`<button type="button" class="round" title="${title}" aria-label="${title}" data-do="${k}">${icon(k,19)}</button>`
  const info=(txt,cl='')=>`<div class="info ${cl}">${icon('info',16)}<span>${txt}</span></div>`
  const pct=v=>v>.9995&&v<1?'&gt;99.9%':v>0 && v<.0005?'&lt;0.1%':(100*v).toFixed(1)+'%'
  const title=(name,desc,addon='')=>`<div class="spread heading"><div><h1>${name}</h1><p class="desc">${desc}</p></div>${addon}</div>`
  const options=(a,v)=>a.map((o,i)=>`<option value="${esc(o)}" ${o===v?'selected':''}>${esc(o)}</option>`).join('')
  const field=(k,l,inside)=>`<div><label class="caption" for="${k}">${l}</label>${inside}</div>`
  const pick=k=>field(k,names[k],`<div class="inp pick"><select id="${k}" name="${k}" required><option disabled value="" ${s.claim[k]?"":"selected"}>Select ${k==="return_reason"?"reason":"category"}</option>${options(meta.categories[k],s.claim[k])}</select>${icon('down',16)}</div>`)
  const count=(k,max)=>field(k,names[k],`<div class="inp"><input aria-describedby="${k}-hint" id="${k}" name="${k}" type="number" placeholder="Enter count" min="0" max="${max}" value="${esc(s.claim[k])}" required><div class="step">${['minus','plus'].map((op,i)=>`<button type="button" data-step="${i?1:-1}" data-id="${k}" aria-label="${i?'Increase':'Decrease'} ${names[k]}">${icon(op,15)}</button>`).join('')}</div></div><small class="fieldHint" id="${k}-hint">${k==='days_to_return'?'Days from order to return request':'Past disputes for this buyer'}</small>`)
  const toggle=(k,l,ico,yes)=>`<label class="switchRow">${icon(ico,17)}${l}<input type="checkbox" name="${k}" role="switch" ${yes?'checked':''}></label>`
  function agentHint(){
    return s.dirty?'Analyze the updated claim to use the agent again.':s.result?.prediction?
      'Ask the agent to check policy, draft a reply or save a ticket.':
      'Analyze the claim first to unlock policy guidance and a draft reply.'
  }
  function entry(){

    return title('Return investigation','Assess a return, check the policy and decide what needs review.')+`
      <div class="columns">
        <form id="claim" class="panel">
          ${top('file','Claim details',btn('reset',icon('reset',15)+'Reset','link dim'))}
          <div class="grid">

            ${field('money','Requested refund',`<div class="inp"><span class="prefix">$</span><input id="money" name="refund_amount_requested_usd" aria-label="Requested refund in USD" type="number" min="0.01" max="100000" step="0.01" placeholder="Enter amount" required value="${esc(s.claim.refund_amount_requested_usd===""?"":Number(s.claim.refund_amount_requested_usd).toFixed(2))}"><span class="suffix">USD</span></div>`)}
            ${pick('product_category')}${pick('return_reason')}${count('days_to_return',3650)}${count('previous_dispute_count',1000)}
          </div>
          <hr><h3 style="margin-bottom:8px">Additional details</h3>
          ${toggle('photo_evidence_provided','Photo evidence provided','photo',s.claim.photo_evidence_provided)}
          ${toggle('discount_used','Discount applied','tag',s.claim.discount_used)}
          ${toggle('address_change_before_delivery','Address changed before delivery','map',s.claim.address_change_before_delivery)}
          <div class="actions"><button class="btn primary" type="submit">${icon('scan')} Analyze claim</button><button type="button" class="btn outline" data-do="agent" ${s.result?.prediction&&!s.dirty?"":"disabled"}>${icon("stars")} AI agent</button></div>
          <div id="agentHint" class="agentHint flex">${icon('stars',15)}<span>${agentHint()}</span></div>
        </form>
        <div class="stack" aria-live="polite" id="output">${output()}</div>
      </div>`
  }
  function empty(k,t,desc){return `<div class="panel empty"><div class="ico">${icon(k,23)}</div><h2>${t}</h2><p class="muted">${desc}</p></div>`}
  function output(){
    if(!s.result||s.dirty)return `<section class="panel">${top('pie','Model assessment','<span class="tag">Awaiting analysis</span>')}
    <div class="distribution"><div class="blankring"><div>${icon('scan',24)}<small>No score yet</small></div></div><div class="legend">${Object.keys(colors).map(k=>`<div class="spread">${legendKey(k)}<b>—</b></div>`).join('')}</div></div>
    <div class="classNote" role="status" hidden></div>
    ${info(s.dirty?'Claim details changed. Select Analyze claim to refresh the scores.':'Select any class name to see what it means.')}</section>
    <section class="panel">${top('bars','Key factors')}
      <p class="detail">After analysis, you’ll see how the eight inputs affected the highest score.</p>
      ${factorGuide()}
    </section>`
    let result=s.result||{}
    return (result.answer?guidance(result):'')+(result.prediction?assessment(result.prediction):(!result.answer?empty('pie','Ready for review','Select Analyze claim to run the model.'):''))
  }
  function factorGuide(){
    return `<div class="guide"><span><i></i>Raises score</span><span><i></i>Lowers score</span></div>
      <p class="explain">Longer bars mean a bigger effect. A change from 20% to 25% is +5 percentage points (pp).</p>`
  }
  function assessment(p,all=false){
    let k=p.predicted_class,vals=Object.entries(p.scores).sort((a,b)=>b[1]-a[1]),offset=0
    const circles=vals.map(([l,v])=>{
      const arc=`<circle cx="90" cy="90" r="79" stroke="var(--${colors[l]})" stroke-width="16" fill="none" pathLength="100" stroke-dasharray="${100*v} 100" stroke-dashoffset="${-offset}"/>`
      offset+=100*v
      return arc
    }).join('')
    const flag=k!=='Legitimate'||p.outside_sample_range
    let tag=`<span class="tag ${flag?'warn':'ok'}">${flag?icon('flags',15)+'Manual review':icon('check',14)+'Standard checks'}</span>`
    const showAll=all||s.expanded
    const v=Object.entries(p.shap).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]))
    const max=Math.max(...v.map(([key,n])=>Math.abs(n)),.000001)
    return `<section class="panel">
        ${top('pie','Model assessment',tag)}
        <div class="distribution">
          <div class="wheel"><svg viewBox="0 0 180 180" aria-hidden="true">${circles}</svg><div class="center"><strong>${pct(p.scores[k])}</strong><small>Top score</small></div></div>
          <div class="legend">${vals.map(([l,n])=>`<div class="spread">${legendKey(l)}<b>${pct(n)}</b></div>`).join('')}</div>
        </div>
        <div class="classNote" role="status" hidden></div>
        ${p.outside_sample_range ? info('Outside the training range. Check the claim manually.', 'warn') : ''}
      </section>
      <section class="panel">
        ${top('bars','Key factors',all?'':btn('expand',(s.expanded?'Show less':'View all '+v.length)+icon(s.expanded?'up':'down',15)))}
        <p class="detail">SHAP explains how each input moved the <b>${esc(k)}</b> score from an average of ${pct(p.base)} in the reference sample to ${pct(p.scores[k])}.</p>
        <div class="factors">${v.slice(0,showAll?v.length:4).map(([key,n])=>`<div class="factor"><span>${esc(names[key]||key)}</span><span class="track"><i class="bar ${n<0?'neg':''}" style="width:${Math.abs(n)/max*100}%"></i></span><b class="${n<0?'negnum':'posnum'}">${n<0?'−':'+'}${Math.abs(n*100).toFixed(2)} pp</b></div>`).join('')}</div>
        ${factorGuide()}
      </section>`
  }
  function citations(items){
    if(!items?.length)return ''
    return `<div class="sources">${items.map(t=>`<div class="source"><div class="flex"><span class="tag">${esc(t.code)}</span><h3>${esc(t.section)}</h3></div><p class="muted">${esc(t.summary)}</p>${/^https:\/\/www\.ebay\.com\//.test(t.url)?`<a class="link" href="${esc(t.url)}" target="_blank" rel="noopener noreferrer">Original eBay policy ${icon('out',14)}</a>`:''}</div>`).join('')}</div>`
  }
  function guidance(r){
    const policy=!r.tools
    const fallback=(r.answer||'').startsWith('Local evidence summary')
    const lines=String(r.answer||'').split('\n').filter(Boolean)
    const messages=fallback?lines.slice(1):lines
    const sources=r.citations||[]
    const steps={predict_api:'Score claim',policy_search:'Find policies',hosted_answer:'Ask Gemini',
      local_extract:'Read passage',review_template:'Draft reply',create_case:'Save case'}
    const caption=fallback?'Local summary · Generated guidance filtered':
      r.citation_status&&r.citation_status!=='codes_in_retrieval'?'No verified policy answer':
      r.engine==='Local extract'?'Local extract':r.engine||r.planner
    return `<section class="panel result">
      ${top('stars',policy?'Policy answer':'Agent guidance')}
      <div class="resultMeta"><span>${esc(caption)}</span>${r.ticket_id?`<span class="tag ok">Ticket saved · ${esc(r.ticket_id)}</span>`:''}</div>
      ${r.internal_action?`<div class="next"><b>Recommended checks</b><p>${esc(r.internal_action)}</p></div>`:''}
      <div class="response">${messages.map(a=>`<p class="break">${esc(a)}</p>`).join('')}</div>
      ${r.draft?`<div class="draftBox"><div class="spread"><h3>Draft for review</h3>${btn('copy',icon('copy',15)+'Copy')}</div><p class="break draft">${esc(r.draft)}</p><small>Review before sending. No message has been sent.</small></div>`:''}
      ${sources.length?`<details class="references" ${policy?'open':''}><summary>Policy sources <span class="sourceIds">${sources.map(d=>esc(d.code)).join(' · ')}</span></summary>${citations(sources)}</details>`:''}
      ${r.tools?.length?`<details class="trace"><summary>Agent steps <span class="sourceIds">${r.tools.length} steps</span></summary><ol>${r.tools.map(t=>`<li>${esc(steps[t]||t)} <code>${esc(t)}</code></li>`).join('')}</ol>${r.planner?`<small>Planner · ${esc(r.planner)}</small>`:''}</details>`:''}
    </section>`
  }
  const prompts=['Who pays for return shipping on a defective item?','Can a buyer return an item after changing their mind?','How long do I have to respond to a return request?']
  function library(){
    return title('Policy library','Search 23 eBay.com policy summaries and check the original sources.')+`
    <div class="stack"><form id="library" class="panel"><label class="caption" for="query">Policy question</label>
      <div class="searchbox"><div class="inp">${icon('investigate')}<input id="query" placeholder="Ask about shipping, eligibility or deadlines" type="text" value="${esc(s.query)}" required minlength="3" maxlength="650"></div>
      <button type="submit" class="btn primary">Find passages</button>${btn('ask',icon('stars')+(online?'Ask Gemini':'Local answer'),'btn outline')}</div>
      <div class="suggestions">${['Return shipping','Change of mind','Response time'].map((v,i)=>btn('q'+i,v,'')).join('')}</div>
      <div class="policyGuide"><div>${icon('book',18)}<span><b>Find passages</b>Read the three closest matches without using Gemini.</span></div>
      <div>${icon('stars',18)}<span><b>${online?'Ask Gemini':'Local answer'}</b>${online?'Get an answer with sources. Your question and matching passages go to Gemini.':'See the closest passage when available. Hosted answers require Gemini.'}</span></div></div>
      </form>
    ${s.answer?`<div><p class="queried">Answer for “${esc(s.lastQuery)}”</p>${guidance(s.answer)}</div>`:''}
    ${s.refs?`<div class="panel">${top('book','Closest passages')}<p class="detail">Matches for “${esc(s.lastQuery)}”. Check whether each passage applies to the question.</p>${citations(s.refs)}</div>`:''}
    ${s.recent?.length?`<section class="panel">${top('clock','Recent questions')}${s.recent.map(x=>`<details><summary>${esc(x.q)}</summary><small>${esc(x.engine)}</small><p>${esc(x.a)}</p></details>`).join('')}</section>`:''}</div>`
  }
  const statuses=['Pending human review','Awaiting evidence','Closed']
  const usd=n=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(n)
  const statusTag=v=>`<span class="tag status${statuses.indexOf(v)}">${esc(v)}</span>`
  const fmt=(key,val)=>key==='refund_amount_requested_usd'?usd(val):
    ['photo_evidence_provided','discount_used','address_change_before_delivery'].includes(key)?(val?'Yes':'No'):val
  function ticket(item){
    const c=item.request.claim
    return `<details class="ticket" ${item._id===s.activeTicket?'open':''}>
      <summary><span class="ticketRow">
        <span class="ticketName"><b>${esc(item._id)}</b><small>${esc(new Date(item.created).toLocaleString())}</small></span>
        <span class="ticketName"><b>${esc(c.product_category)}</b><small>${esc(c.return_reason)}</small></span>
        <strong>${esc(usd(c.refund_amount_requested_usd))}</strong>
        ${statusTag(item.status)}${icon('down',17)}</span></summary>
      <div class="stack">
        <div class="spread caseMenu"><label class="inp pick"><select aria-label="Ticket status" data-ticket="${esc(item._id)}">${options(statuses,item.status)}</select>${icon('down')}</label>
        <a class="link" target="_blank" rel="noopener" href="${esc(data.publicAPI)}/cases/${encodeURIComponent(item._id)}/report">Download PDF ${icon('out',15)}</a></div>
        <div class="caseDetails">${Object.entries(c).map(([k,v])=>`<div><small>${esc(names[k]||k)}</small><b>${esc(fmt(k,v))}</b></div>`).join('')}</div>
        <p class="break"><b>Agent request</b> · ${esc(item.request.question)}</p>
        <div class="columns">${guidance(item.response)}${item.response.prediction?`<div class="stack">${assessment(item.response.prediction,true)}</div>`:''}</div>
      </div></details>`
  }
  function history(){
    const h=s.history
    const counts=h?.counts||{}
    const current=s.filters||{}
    const total=Object.values(counts).reduce((a,b)=>a+b,0)
    const clear=btn('clear','Clear filters','link')
    return title('Case history','Search all saved tickets and update their review status.',btn('reload',icon('reset',16)+'Refresh','btn outline'))+
      `<section class="panel cases"><form id="findTicket" class="searchbox"><div class="inp">${icon('investigate')}
      <input id="ticketQuery" aria-label="Search by ticket ID" placeholder="Full or partial ticket ID" maxlength="15" value="${esc(current.query||'')}"></div>
      <button type="submit" class="btn primary">Search</button>${clear}</form>
      <div class="tabs" aria-label="Filter by status">${['',...statuses].map((v,i)=>`<button type="button" data-do="filter${i}" aria-pressed="${(current.status||'')===v}">${v||'All tickets'} <b>${i?counts[v]||0:total}</b></button>`).join('')}</div>
      ${s.notice?`<p role="status" class="notice">${esc(s.notice)}</p>`:''}
      ${!h?'':!h.rows.length?current.query||current.status?empty('investigate','No matching tickets','Check the ID or clear the filters to see all cases.'):empty('clock','No saved tickets','Use the AI agent to create a ticket for human review.'):
      `<div class="spread range"><span>${(h.page-1)*h.size+1}–${(h.page-1)*h.size+h.rows.length} of ${h.total} · Newest first</span>${h.query?`<span>ID contains “${esc(h.query)}”</span>`:''}</div>
      ${h.rows.map(ticket).join('')}
      ${h.pages>1?`<div class="spread pages"><button type="button" data-do="prev" class="btn outline" ${h.page===1?'disabled':''}>Previous</button><span>Page ${h.page} of ${h.pages}</span><button type="button" class="btn outline" data-do="next" ${h.page===h.pages?'disabled':''}>Next</button></div>`:''}`}</section>`
  }
  function findTickets(status='',page=1,clear=false){
    const input=$('#ticketQuery')
    const query=clear?'':(input?.value??s.filters?.query??'').trim().toUpperCase()
    if(input&&!/^(RF-)?[0-9A-F]{0,12}$/.test(query)){
      input.setCustomValidity('Use the RF- prefix or enter up to 12 digits and letters A to F.')
      input.reportValidity();return
    }
    if(input)input.setCustomValidity('')
    s.filters={query,status,page}
    s.notice='';s.activeTicket=''
    return send('case-search',s.filters)
  }
  function render(){
    let dark=false
    try{dark=localStorage.getItem('refunddesk-theme')==='dark'}catch{}
    root.className=dark?'dark':''
    root.innerHTML=`<header><div class="wrap top spread">
        <div class="flex brand"><span class="logo">${icon('logo',26)}</span><span>Return<b>Ease</b></span></div>
        <nav>${tabs.map(([ic,label],i)=>`<button type="button" data-do="tab${i}" class="navbtn ${i===s.tab?'active':''}" ${i===s.tab?'aria-current="page"':''}>${icon(ic)}${label}</button>`).join('')}</nav>
        <div class="flex tools">${btn('mode','<i class="dot"></i>'+connection,'flex mode '+(!online?'offline':!last.at?'configured':last.ok?'verified':'failed'))}${round(dark?'sun':'moon','Switch theme')}${round('help','How it works')}</div>
      </div></header>
      <main class="wrap">${data.error?`<div style="margin-top:20px" class="banner warn" role="alert">${esc(data.error)}</div>`:''}${[entry,library,history][s.tab]()}</main>
      <footer class="wrap spread"><span class="flex">${icon('db',15)} Synthetic data only</span>${btn('help',icon('info',15)+'How it works','link dim')}</footer>
      <dialog aria-labelledby="dialogTitle"></dialog>`
  }
  function modal(which){
    const agent=which==='agent'
    const help=which==='help'
    const dialog=$('dialog')
    dialog.innerHTML=`<div class="spread"><h2 id="dialogTitle">${agent?'AI agent':help?'How it works':'Model settings'}</h2>${round('close','Close')}</div>`+
    (help?`<p><b>1. Enter claim details.</b> Enter the refund amount, product category, return reason and other relevant details. Select Analyze claim to generate a risk assessment.</p>
      <p><b>2. Review the results.</b> The chart shows scores for four return categories. Check the evidence before making a decision.</p>
      <p><b>3. Understand the prediction.</b> SHAP shows how each input affects the score for the top category. Positive values raise the score and negative values lower it.</p>
      <p><b>4. Check relevant policies.</b> Search the policy library or use the AI agent to review relevant policies, get recommendations and create an investigation ticket.</p>
      <p><b>Service</b> · ${esc(connection)}</p>${online?info(esc(serviceNote)):''}`:
      (!online&&!agent?`<p>Local predictions, SHAP and policy search are available. Local rules can create a ticket. Configure Gemini for hosted reasoning.</p>
      ${info('Set GOOGLE_API_KEY and GEMINI_MODEL in your local .env file, then recreate the backend container. Keep your key private.')}
      <p>Use synthetic data only. Agent requests send claim information to Gemini.</p>`:
      (!agent?`<p><b>${esc(connection)}</b></p><p>${esc(serviceNote)}</p>
      ${info('Use Ask Gemini in Policy library to test a hosted request. It uses API quota. A previous response does not guarantee the next call will succeed.')}
      <p>Local predictions and Find passages do not use Gemini.</p>`:
      `<form id="request"><p>${esc(s.claim.product_category)} · $${esc(Number(s.claim.refund_amount_requested_usd).toFixed(2))}</p>
        <label for="question" class="caption">Agent request</label><textarea id="question" required minlength="3" maxlength="650">${esc(s.question)}</textarea>
        ${toggle('save','Create a pending review ticket','file',false)}
        ${info(!online?'Local rules and extracts only. Gemini is offline. No message will be sent.':'Your request and case details go to Gemini. Use synthetic examples only. No payment or message will be sent.')}
        <button type="submit" class="btn primary">${icon('stars')}Run agent</button></form>`)))
    dialog.showModal()
  }
  function read(){
    if($('#query'))s.query=$('#query').value
    if(!$('#claim'))return
    const form=$('#claim').elements

    for(const k of Object.keys(s.claim)){
      const el=form.namedItem(k)
      s.claim[k]=el.type==='checkbox'?Number(el.checked):el.type==='number'&&el.value!==''?Number(el.value):el.value
    }
  }
  function send(op,body){
    if(root.classList.contains('busy'))return
    data.error=''
    if(op==='case-status')s.notice=''
    $('dialog')?.close()
    root.classList.add('busy')
    $('main').inert=true
    root.insertAdjacentHTML('beforeend',`<div class="loading" role="status"><div>${({'case-status':'Updating status',predict:'Analyzing claim',agent:'Reviewing claim','case-search':'Loading tickets',retrieve:'Searching policies',ask:'Checking sources'})[op]}…</div></div>`)
    s.jump=op==='agent'||op==='predict'
    setTriggerValue('action',{op,body,view:s,id:Date.now()+'-'+Math.random()})
  }
  function reset(){
    data.error="";s.claim={...data.blank};s.expanded=false;s.dirty=false;s.result=null
    s.question=data.defaultQuestion
    render()
  }
  function dirty(){
    read()
    if(s.result&&!s.dirty){s.dirty=true;$('#output').innerHTML=output();$('[data-do="agent"]').disabled=true;$('#agentHint span').textContent=agentHint()}
  }
  root.onmouseover=e=>{
    const b=e.target.closest('.classKey')
    if(b && window.matchMedia('(hover:hover)').matches)explainClass(b,false)
  }
  root.onmouseout=e=>{
    const b=e.target.closest('.classKey')
    if(!b || b.contains(e.relatedTarget))return
    const note=b.closest('.panel').querySelector('.classNote')
    if(note&&!note.dataset.pinned){note.hidden=true;b.setAttribute('aria-expanded','false')}
  }
  root.oninput=e=>{
    if(e.target.id==='ticketQuery')e.target.setCustomValidity('')
    if(e.target.closest('#claim'))dirty()
    if(e.target.id==='query')s.query=e.target.value
    if(e.target.id==='question')s.question=e.target.value
  }
  root.onchange=e=>{

    if(e.target.dataset.ticket)return send('case-status',{ticket_id:e.target.dataset.ticket,status:e.target.value})
    if(e.target.closest('#claim'))dirty()
  }
  root.onsubmit=e=>{
    e.preventDefault()
    read()
    if(e.target.id==='findTicket')return findTickets(s.filters?.status)
    if(e.target.id==='claim')return send('predict',s.claim)
    if(e.target.id==='request')return send('agent',{claim:s.claim,question:$('#question').value,save:e.target.elements.save.checked})
    send('retrieve',{question:s.query})
  }
  root.onclick=async e=>{
    let b=e.target.closest('button')
    if(!b||root.classList.contains('busy'))return
    if(b.dataset.class)return explainClass(b,true)
    if(b.dataset.step){
      const el=$('#'+b.dataset.id)
      if(+b.dataset.step>0)el.stepUp();else el.stepDown()
      dirty();return
    }
    const act=b.dataset.do
    if(!act)return
    read()
    if(act.startsWith('filter'))return findTickets(statuses[Number(act.slice(6))-1]||'')
    if(act==='clear')return findTickets('',1,true)
    if(act==='prev'||act==='next')return findTickets(s.filters?.status,s.history.page+(act==='next'?1:-1))
    if(act==='reset')return reset()
    if(act==='expand'){
      const open=Array.from(root.querySelectorAll('#output details')).map(d=>d.open)
      s.expanded=!s.expanded;$('#output').innerHTML=output()
      root.querySelectorAll('#output details').forEach((d,i)=>d.open=!!open[i])
      return
    }
    if(act==='mode'||act==='help'||act==='agent'){
      if(act==='agent'&&!$('#claim').reportValidity())return
      return modal(act)
    }
    if(act==='close')return $('dialog').close()
    if(act==='copy'){
      const txt=b.closest('.result').querySelector('.draft').textContent
      try{await navigator.clipboard.writeText(txt);b.textContent='Copied'}catch{b.textContent='Select the text to copy'}
      return
    }
    if(act==='moon'||act==='sun'){
      const dark=root.classList.toggle('dark')
      try{localStorage.setItem('refunddesk-theme',dark?'dark':'light')}catch{}
      b.dataset.do=dark?'sun':'moon';b.innerHTML=icon(b.dataset.do,19);return
    }
    if(act==='ask'){

      if($('#library').reportValidity())send('ask',{question:s.query})
      return
    }
    if(act[0]==='q'){
      s.query=prompts[Number(act[1])]
      return send('retrieve',{question:s.query})
    }
    if(act.startsWith('tab')||act==='reload'){
      data.error=''
      s.tab=act==='reload'?2:Number(act[3])
      if(s.tab===2)return act==='reload'?findTickets(s.filters?.status,s.filters?.page):findTickets('',1,true)
      render()
    }
  }
  render()
  if(s.jump && !data.error && s.tab===0 && window.innerWidth<=920){
    requestAnimationFrame(()=>$('#output')?.scrollIntoView({block:'start'}))
  }
}
"""

st.markdown("""<style>@font-face{font-family:DeskSans;font-style:normal;font-weight:400;src:url(data:font/woff2;base64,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) format('woff2')}</style>""", unsafe_allow_html=True)

st.markdown("""<style>@font-face{font-family:DeskSans;font-style:normal;font-weight:700;src:url(data:font/woff2;base64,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) format('woff2')}</style>""", unsafe_allow_html=True)

st.markdown("""<style>
header[data-testid="stHeader"],[data-testid="stToolbar"],#MainMenu,.stDeployButton,footer{display:none!important}
.stApp,[data-testid="stAppViewContainer"]{background:#f5f6fa}
.stMainBlockContainer,.block-container{padding:0!important;max-width:none!important}
[data-testid="stVerticalBlock"]{gap:0!important}
[data-testid="stElementContainer"]:has(.stMarkdown){height:0!important;min-height:0!important}
</style>""",unsafe_allow_html=True)

DEFAULT = "Investigate this claim and recommend the next step under eBay policy."
if "desk_model" not in state:
    try:
        state.desk_model = api("meta")
    except RuntimeError as exc:
        st.error(str(exc))
        if st.button("Reconnect"):
            st.rerun()
        st.stop()
meta = state.desk_model
blank = dict(refund_amount_requested_usd="",days_to_return="",previous_dispute_count="",
             product_category="",return_reason="",discount_used=0,photo_evidence_provided=0,address_change_before_delivery=0)
def bundle(view,error=""):
    return dict(view=view,blank=blank,meta=meta,defaultQuestion=DEFAULT,error=error,
                service=state.get("last_gemini",{}),
                publicAPI=os.getenv("PUBLIC_API","http://localhost:8000").rstrip("/"))
if "desk_payload" not in state:
    state.desk_payload = bundle(dict(tab=0,claim=blank.copy(),question=DEFAULT,query="",recent=[],
                                     result=None,expanded=False,dirty=False))

desk = st.components.v2.component("refund_desk",html='<div id="desk"></div>',css=STYLE,js=SCRIPT)
event = desk(key="case_workspace",data=state.desk_payload,on_action_change=lambda:None).action
if event and event["id"] != state.get("last_action"):
    state.last_action = event["id"]
    op, body, view = event["op"], event.get("body"), event["view"]
    error = ""
    try:
        answer = api(op,body)
        if op in ("ask","agent") and meta.get("hosted_configured"):
            source = answer.get("planner") or answer.get("engine")
            if source and source not in ("Local rules","Local extract"):
                state.last_gemini = dict(ok=True,at=datetime.now(timezone.utc).isoformat())
        if op == "predict":
            view.update(result=dict(prediction=answer),dirty=False)
        elif op == "agent":
            if not answer.get("prediction") and (view.get("result") or {}).get("prediction"):
                answer["prediction"] = view["result"]["prediction"]
            view.update(result=answer,dirty=False)
        elif op in ("case-search","case-status"):
            if op=="case-status":
                view["activeTicket"]=body["ticket_id"]
                view["notice"]="Status updated to "+body["status"]+" · "+body["ticket_id"]
                answer=api("case-search",view.get("filters",{}))
            view.update(history=answer, filters={k:answer[k] for k in ("query","status","page")})
        elif op == "ask":
            view["recent"] = ([dict(q=body["question"],a=answer["answer"],engine=answer["engine"])]+view.get("recent",[]))[:5]
            view.update(answer=answer,refs=None,lastQuery=body["question"])
        elif op == "retrieve":
            view.update(refs=answer,answer=None,lastQuery=body["question"])
    except (RuntimeError, ValueError) as exc:
        error = str(exc)
        if op in ("case-search","case-status"):
            view["history"] = None
        if op in ("ask","agent") and meta.get("hosted_configured"):
            state.last_gemini = dict(ok=False,at=datetime.now(timezone.utc).isoformat())
        if op in ("ask","retrieve"):
            view.update(answer=None,refs=None)
        if op == "agent":
            previous = (view.get("result") or {}).get("prediction")
            view["result"] = dict(prediction=previous) if previous else None
    state.desk_payload = bundle(view,error)
    st.rerun()


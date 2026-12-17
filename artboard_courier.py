#!/usr/bin/env python3
"""Artboard Courier, an unofficial bridge for Adobe Illustrator software.

It sends one job at a time over an SSH host alias you already configured to an
on-demand interactive Windows task, which talks to the Illustrator process
already running in that desktop session. It never launches Illustrator,
installs no listener or polling service, and typed changes default to dry-run.

Not affiliated with, sponsored by, or endorsed by Adobe. See README.md.
"""
import argparse, base64, csv, datetime, json, math, os, pathlib, re, subprocess, sys, tempfile, tomllib, uuid

ROOT = pathlib.Path(__file__).resolve().parent
CONFIG = {}
_HOST_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_REMOTE_RE = re.compile(r"^[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*$")

def _config_path(value):
    if value:
        return pathlib.Path(value).expanduser()
    if os.environ.get("ARTBOARD_COURIER_CONFIG"):
        return pathlib.Path(os.environ["ARTBOARD_COURIER_CONFIG"]).expanduser()
    base = pathlib.Path(os.environ.get("XDG_CONFIG_HOME", pathlib.Path.home() / ".config"))
    candidate = base / "artboard-courier" / "config.toml"
    return candidate if candidate.is_file() else None

def load_config(a):
    path = _config_path(a.config)
    data = {}
    if path is not None:
        if not path.is_file():
            raise SystemExit(f"config file not found: {path}")
        try:
            with path.open("rb") as f:
                data = tomllib.load(f)
        except Exception as e:
            raise SystemExit(f"invalid config {path}: {e}")
        unknown = set(data) - {"host", "remote_dir", "allow_arbitrary_jsx"}
        if unknown:
            raise SystemExit("unknown config keys: " + ", ".join(sorted(unknown)))
    host = a.host or data.get("host", "")
    remote_dir = a.remote_dir or data.get("remote_dir", ".artboard-courier")
    allow = data.get("allow_arbitrary_jsx", False)
    if not isinstance(host, str) or (host and not _HOST_RE.fullmatch(host)):
        raise SystemExit("host must be one SSH config alias (letters, digits, dot, underscore, hyphen)")
    if (not isinstance(remote_dir, str) or not _REMOTE_RE.fullmatch(remote_dir)
            or any(part in (".", "..") for part in remote_dir.split("/"))):
        raise SystemExit("remote_dir must be a simple relative path below the Windows user profile")
    if not isinstance(allow, bool):
        raise SystemExit("allow_arbitrary_jsx must be true or false")
    CONFIG.clear(); CONFIG.update(host=host, remote_dir=remote_dir,
                                  allow_arbitrary_jsx=allow)

def _host():
    if not CONFIG.get("host"):
        raise SystemExit("no SSH host alias: pass --host ALIAS or set host in the config file")
    return CONFIG["host"]

def sh(cmd, timeout=120):
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout)
    if r.returncode != 0:
        raise SystemExit(f"command failed ({r.returncode}): {' '.join(cmd[:2])}...\n{r.stdout}{r.stderr}")
    return r.stdout

def ssh_ps(command, timeout=120):
    # $base is resolved on Windows from the signed-in user's profile. The
    # relative directory was restricted to a simple path in load_config().
    rel = CONFIG["remote_dir"].replace("/", "\\")
    command = "$base = Join-Path $env:USERPROFILE '" + rel + "'; " + command
    enc = base64.b64encode(command.encode("utf-16-le")).decode()
    return sh(["ssh", _host(),
               f"powershell.exe -NoProfile -ExecutionPolicy Bypass -EncodedCommand {enc}"],
              timeout=timeout)

def _scp(source, destination, timeout=120):
    return sh(["scp", "--", source, destination], timeout=timeout)

def _remote_scp_path(suffix=""):
    return f"{_host()}:{CONFIG['remote_dir']}{suffix}"

def remote_base():
    out = ssh_ps("$base").strip()
    if not out or "\n" in out or "\r" in out:
        raise SystemExit("could not resolve the Windows install directory")
    return out

def install():
    ssh_ps("New-Item -ItemType Directory -Force (Join-Path $base 'jobs') | Out-Null")
    files = sorted(q for q in (ROOT / "windows").iterdir() if q.is_file())
    sh(["scp", "--"] + [str(q) for q in files] + [_remote_scp_path("/")])
    print(ssh_ps("& (Join-Path $base 'install.ps1')").strip())

def uninstall():
    print(ssh_ps("& (Join-Path $base 'uninstall.ps1')").strip())

WRAP = """
var __old = app.userInteractionLevel;
app.userInteractionLevel = UserInteractionLevel.DONTDISPLAYALERTS;
var __r;
try { __r = (function () {
%s
})(); } catch (e) { __r = "ERROR: " + e + (e.line ? " (line " + e.line + ")" : ""); }
app.userInteractionLevel = __old;
(__r === undefined || __r === null) ? "" : String(__r);
"""

# Tiny JSON writer + read-only inspection helpers for ExtendScript
# (no JSON object there, ES3). Coordinates are Illustrator points,
# origin/format as Illustrator reports them; bounds are [left,top,right,bottom].
JS_HELPERS = r"""
function __esc(s){s=String(s);var o='"';
  for(var i=0;i<s.length;i++){var c=s.charCodeAt(i),ch=s.charAt(i);
    if(ch=='\\')o+='\\\\';else if(ch=='"')o+='\\"';
    else if(c==13)o+='\\r';else if(c==10)o+='\\n';else if(c==9)o+='\\t';
    else if(c<32){var h=c.toString(16);o+='\\u'+'0000'.substring(h.length)+h;}
    else o+=ch;}
  return o+'"';}
function __obj(pairs){var a=[];for(var i=0;i<pairs.length;i++)a.push(__esc(pairs[i][0])+':'+pairs[i][1]);
  return '{'+a.join(',')+'}';}
function __arr(a){return '['+a.join(',')+']';}
function __angle(t){var m=t.matrix;return Math.atan2(m.mValueB,m.mValueA)*180/Math.PI;}
function __n(v){v=Number(v);return (isNaN(v)||!isFinite(v))?'null':String(Math.round(v*100)/100);}
function __nums(a){if(!a)return 'null';var o=[];for(var i=0;i<a.length;i++)o.push(__n(a[i]));return __arr(o);}
function __try(f,dflt){try{return f();}catch(e){return dflt;}}
function __path(d){return __try(function(){return d.fullName.fsName;},'');}
function __findDoc(name){
  if(!app.documents.length) throw new Error('no document open');
  var exact=[],names=[];
  for(var i=0;i<app.documents.length;i++){var d=app.documents[i];names.push(d.name);
    if(d.name===name)exact.push(d);}
  if(exact.length==1)return exact[0];
  throw new Error('document name must match exactly one open document: '+name+
    ' matches='+exact.length+' open=['+names.join(' / ')+']');}
function __selCount(d){return __try(function(){return d.selection.length;},-1);}
function __state(d){return __obj([
  ["activeDocument",__esc(app.activeDocument.name)],
  ["document",__esc(d.name)],["saved",d.saved],
  ["pageItems",d.pageItems.length],["selection",__selCount(d)],
  ["activeArtboard",__try(function(){return d.artboards.getActiveArtboardIndex();},-1)]]);}
function __docInfo(d,i){return __obj([
  ["index",i],["name",__esc(d.name)],["path",__esc(__path(d))],
  ["active",d===app.activeDocument],["saved",d.saved],
  ["layers",d.layers.length],["artboards",d.artboards.length],
  ["pageItems",d.pageItems.length],["textFrames",d.textFrames.length],
  ["selection",__selCount(d)],
  ["activeArtboard",__try(function(){return d.artboards.getActiveArtboardIndex();},-1)]]);}
function __layerInfo(L,prefix){
  var path=prefix?prefix+'/'+L.name:L.name,subs=[];
  for(var i=0;i<L.layers.length;i++)subs.push(__layerInfo(L.layers[i],path));
  return __obj([["name",__esc(L.name)],["path",__esc(path)],
    ["visible",L.visible],["locked",L.locked],
    ["pageItems",__try(function(){return L.pageItems.length;},-1)],
    ["textFrames",__try(function(){return L.textFrames.length;},-1)],
    ["sublayers",__arr(subs)]]);}
function __artboardInfo(d,i){var a=d.artboards[i],r=a.artboardRect;
  var w=r[2]-r[0],h=r[1]-r[3];
  return __obj([["index",i],["name",__esc(a.name)],
    ["active",i===__try(function(){return d.artboards.getActiveArtboardIndex();},-1)],
    ["rectPt",__nums(r)],["widthPt",__n(w)],["heightPt",__n(h)],
    ["widthMm",__n(w*25.4/72)],["heightMm",__n(h*25.4/72)]]);}
function __textExtra(t){
  var ca=__try(function(){return t.textRange.characterAttributes;},null);
  return [["contents",__esc(t.contents)],["angle",__n(__angle(t))],
    ["font",__esc(ca?__try(function(){return ca.textFont.name;},''):'')],
    ["fontFamily",__esc(ca?__try(function(){return ca.textFont.family;},''):'')],
    ["fontStyle",__esc(ca?__try(function(){return ca.textFont.style;},''):'')],
    ["fontSizePt",ca?__n(__try(function(){return ca.size;},NaN)):'null'],
    ["kind",__esc(__try(function(){return String(t.kind);},''))]];}
function __itemInfo(it){
  var b=__try(function(){return it.geometricBounds;},null);
  var pairs=[["type",__esc(it.typename)],
    ["uuid",__try(function(){return it.uuid;},'null')],
    ["name",__esc(__try(function(){return it.name;},''))],
    ["layer",__esc(__try(function(){return it.layer.name;},''))],
    ["positionPt",__nums(__try(function(){return it.position;},null))],
    ["boundsPt",__nums(b)],
    ["centerPt",b?__nums([(b[0]+b[2])/2,(b[1]+b[3])/2]):'null'],
    ["widthPt",__n(__try(function(){return it.width;},NaN))],
    ["heightPt",__n(__try(function(){return it.height;},NaN))],
    ["hidden",__try(function(){return it.hidden;},false)],
    ["locked",__try(function(){return it.locked;},false)]];
  if(it.typename==='TextFrame'){var x=__textExtra(it);
    for(var i=0;i<x.length;i++)pairs.push(x[i]);}
  if(it.typename==='GroupItem')
    pairs.push(["children",__try(function(){return it.pageItems.length;},-1)]);
  return __obj(pairs);}
"""

def execute(code, label, timeout=60, raw=False):
    _host()
    job = datetime.datetime.now().strftime("%Y%m%d%H%M%S") + "-" + uuid.uuid4().hex[:8]
    full = code if raw else WRAP % code
    # No local JSX/result log by default: the upload copy is temporary.
    # The unique job and result remain in the Windows jobs directory until
    # the user removes them; a timeout is never retried automatically.
    with tempfile.TemporaryDirectory(prefix="artboard-courier-") as td:
        local = pathlib.Path(td) / f"{job}.jsx"
        local.write_text(full, encoding="utf-8")
        _scp(str(local), _remote_scp_path(f"/jobs/{job}.jsx"))
    out = ssh_ps(f"& (Join-Path $base 'wait.ps1') -Id {job} -TimeoutSec {timeout}",
                 timeout=timeout + 60)
    b64 = "".join(out.split())
    result = base64.b64decode(b64).decode("utf-8-sig") if b64 else ""
    if result.startswith("ERROR:"):
        raise SystemExit(result)
    return result

def cmd_status(a):
    code = JS_HELPERS + r"""
if (!app.documents.length) return __obj([["version",__esc(app.version)],["documents","0"]]);
var d = app.activeDocument, sel = 0, path = "";
try { sel = d.selection.length; } catch (e) {}
try { path = d.fullName.fsName; } catch (e) {}
return __obj([
  ["version", __esc(app.version)], ["documents", app.documents.length],
  ["activeDocument", __esc(d.name)], ["path", __esc(path)],
  ["saved", d.saved], ["selection", sel],
  ["textFrames", d.textFrames.length], ["pageItems", d.pageItems.length],
  ["layers", d.layers.length], ["artboards", d.artboards.length]]);
"""
    print(json.dumps(json.loads(execute(code, "status", a.timeout)), ensure_ascii=False, indent=2))

def cmd_documents(a):
    code = JS_HELPERS + r"""
var rows=[];
for (var i=0;i<app.documents.length;i++) rows.push(__docInfo(app.documents[i],i));
return __obj([["version",__esc(app.version)],["count",app.documents.length],
  ["activeDocument",app.documents.length?__esc(app.activeDocument.name):'null'],
  ["documents",__arr(rows)]]);
"""
    print(json.dumps(json.loads(execute(code, "documents", a.timeout)), ensure_ascii=False, indent=2))

def cmd_inspect(a):
    out = _new_output(a.out)
    code = JS_HELPERS + r"""
var DOC = %s;
var d = __findDoc(DOC), before = __state(d);
var layers=[], artboards=[], sel=[], texts=[];
// Indexed access to a large pageItems collection can freeze Illustrator
// for minutes (each access appears to rebuild it). Never iterate
// pageItems here: type counts come from typed collection lengths only,
// collections/lengths are cached, and loops bail out on a deadline so a
// read can never hold the UI hostage again.
var START=(new Date()).getTime(), DEADLINE=START+25000, partial=false;
function __late(){ if((new Date()).getTime()>DEADLINE){partial=true;return true;} return false; }
var DL=d.layers, DA=d.artboards, DT=d.textFrames;
for (var i=0,n=DL.length;i<n;i++) layers.push(__layerInfo(DL[i],''));
for (var i=0,n=DA.length;i<n;i++) artboards.push(__artboardInfo(d,i));
// Selection only for the active document; do not touch other documents' UI state.
var selection = (d===app.activeDocument) ? __try(function(){return d.selection;},[]) : [];
for (var i=0,n=selection.length;i<n;i++){ if(__late())break; sel.push(__itemInfo(selection[i])); }
for (var i=0,n=DT.length;i<n;i++){ if(i%%20===0&&__late())break; texts.push(__itemInfo(DT[i])); }
var KINDS=['pathItems','compoundPathItems','textFrames','groupItems','rasterItems',
  'placedItems','symbolItems','meshItems','graphItems','pluginItems','legacyTextItems','nonNativeItems'];
var pairs=[];
for (var i=0;i<KINDS.length;i++)(function(k){
  pairs.push([k, __try(function(){return d[k].length;},-1)]);})(KINDS[i]);
var idx=-1;
for (var i=0;i<app.documents.length;i++) if(app.documents[i]===d) idx=i;
return __obj([["document",__docInfo(d,idx)],
  ["units",__esc('pt; bounds=[left,top,right,bottom]')],
  ["layers",__arr(layers)],["artboards",__arr(artboards)],
  ["typeCounts",__obj(pairs)],
  ["selectionCount",selection.length],["selection",__arr(sel)],
  ["textCount",DT.length],["textsReturned",texts.length],["texts",__arr(texts)],
  ["partial",partial],["elapsedMs",(new Date()).getTime()-START],
  ["stateBefore",before],["stateAfter",__state(d)]]);
""" % json.dumps(a.doc)
    data = json.loads(execute(code, "inspect", a.timeout))
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    if not a.full and len(data.get("texts", [])) > a.texts_limit:
        data = dict(data)
        data["texts"] = data["texts"][:a.texts_limit]
        data["textsTruncatedTo"] = a.texts_limit
    data["fullFile"] = str(out)
    print(json.dumps(data, ensure_ascii=False, indent=2))

def cmd_preview(a):
    # imageCapture(clipBounds) renders a rect of the given document object:
    # no export dialog, no save, and no setActiveArtboardIndex / activate(),
    # so the user's active document, view and selection are left alone.
    _new_output(a.out)
    stamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S") + "-" + uuid.uuid4().hex[:8]
    pc_png = remote_base() + f"\\jobs\\preview-{stamp}.png"
    code = JS_HELPERS + r"""
var DOC = %s, AB = %s, RES = %s, MAXPX = %s, OUT = %s;
var d = __findDoc(DOC), before = __state(d), idx;
if (AB === null) idx = __try(function(){return d.artboards.getActiveArtboardIndex();},0);
else if (/^-?[0-9]+$/.test(AB)) idx = parseInt(AB,10);
else { idx = -1;
  for (var i=0;i<d.artboards.length;i++) if (d.artboards[i].name===AB) idx=i;
  if (idx<0) throw new Error('artboard not found: '+AB); }
if (idx<0 || idx>=d.artboards.length)
  throw new Error('artboard index out of range: '+idx+' (0..'+(d.artboards.length-1)+')');
var ab=d.artboards[idx], r=ab.artboardRect;
var longPt=Math.max(r[2]-r[0], r[1]-r[3]), res=RES;
if (MAXPX>0 && longPt*res/72>MAXPX) res=Math.max(72, Math.floor(MAXPX*72/longPt));
var o=new ImageCaptureOptions();
o.resolution=res; o.antiAliasing=true; o.transparency=false; o.matte=true;
var white=new RGBColor(); white.red=255; white.green=255; white.blue=255;
o.matteColor=white;
var f=new File(OUT);
d.imageCapture(f, r, o);
if (!f.exists || !f.length) throw new Error('imageCapture produced no file');
return __obj([["document",__esc(d.name)],["artboardIndex",idx],
  ["artboard",__esc(ab.name)],["rectPt",__nums(r)],
  ["resolution",res],["bytes",f.length],
  ["stateBefore",before],["stateAfter",__state(d)]]);
""" % (json.dumps(a.doc), json.dumps(a.artboard), a.resolution, a.max_px,
       json.dumps(pc_png.replace("\\", "/")))
    data = json.loads(execute(code, "preview", a.timeout))
    out = pathlib.Path(a.out)
    _scp(_remote_scp_path(f"/jobs/preview-{stamp}.png"), str(out))
    data["file"] = str(out)
    data["localBytes"] = out.stat().st_size
    print(json.dumps(data, ensure_ascii=False, indent=2))

def cmd_run(a):
    if not CONFIG.get("allow_arbitrary_jsx"):
        raise SystemExit(
            "arbitrary JSX is disabled. It is equivalent to arbitrary code "
            "execution in the Windows desktop session, is not sandboxed, and "
            "cannot be made safe by string inspection. To enable it, set "
            "allow_arbitrary_jsx = true in your config file.")
    code = sys.stdin.read() if a.file == "-" else pathlib.Path(a.file).read_text(encoding="utf-8")
    print(execute(code, "arbitrary-jsx", a.timeout, raw=a.raw))

def cmd_horizontalize(a):
    if bool(a.pattern) == bool(a.selection):
        raise SystemExit("give exactly one of --pattern / --selection")
    code = "var CFG = " + _js_data({"doc": a.doc}) + ";\n" + _DOCUMENT_GUARD + JS_HELPERS + r"""
var PATTERN = %s, APPLY = %s;
var d = doc, texts = [];
if (PATTERN) {
  var re = new RegExp(PATTERN), DT = d.textFrames;
  for (var i = 0, n = DT.length; i < n; i++)
    if (re.test(DT[i].contents)) texts.push(DT[i]);
} else {
  var collect = function (it) {
    if (it.typename === "TextFrame") { texts.push(it); return; }
    if (it.typename === "GroupItem")
      for (var j = 0; j < it.textFrames.length; j++) texts.push(it.textFrames[j]);
  };
  for (var i = 0; i < d.selection.length; i++) collect(d.selection[i]);
}
var rows = [], changed = 0;
for (var k = 0; k < texts.length; k++) {
  var t = texts[k], ang = __angle(t);
  var layerLocked = __try(function(){return t.layer.locked;}, false);
  var layerVisible = __try(function(){return t.layer.visible;}, true);
  var skip = (t.locked || t.hidden || layerLocked || !layerVisible);
  if (APPLY && !skip && Math.abs(ang) > 0.01) {
    t.rotate(-ang, true, true, true, true, Transformation.CENTER); changed++;
  }
  rows.push(__obj([["contents",__esc(t.contents)],
    ["layer",__esc(__try(function(){return t.layer.name;},''))],
    ["angleBefore", Math.round(ang*100)/100],
    ["angleAfter", Math.round(__angle(t)*100)/100],
    ["skipped", skip]]));
}
return __obj([["dryRun", !APPLY], ["document", __esc(d.name)],
  ["targets", texts.length], ["changed", changed],
  ["items", "[" + rows.join(",") + "]"]]);
""" % (json.dumps(a.pattern) if a.pattern else "null", "true" if a.apply else "false")
    print(json.dumps(json.loads(execute(code, "horizontalize", a.timeout)), ensure_ascii=False, indent=2))

# ---------------------------------------------------------------------------
# Typed recipe commands
#
# Canonical JSX bodies live in recipes/ beside this file. Python validates
# every argument before contacting the PC and passes values only as one JSON
# data literal (CFG); argument text is never spliced into code. The old
# arbitrary-JSX `run` command is separate and disabled by default.
# Every Illustrator recipe requires --doc with an exact, unique document
# name, and stops instead of switching documents when it is not active.

DEFAULT_FONT = ""  # empty keeps Illustrator's current/default text font

def _text(s):
    if "\x00" in s:
        raise argparse.ArgumentTypeError("text must not contain NUL")
    return s

def _nonempty(s):
    s = _text(s)
    if not s:
        raise argparse.ArgumentTypeError("value must not be empty")
    return s

def _float_range(lo=None, hi=None, lo_exclusive=False):
    def parse(s):
        try:
            v = float(s)
        except ValueError:
            raise argparse.ArgumentTypeError(f"not a number: {s!r}")
        if not math.isfinite(v):
            raise argparse.ArgumentTypeError("number must be finite")
        if lo is not None and (v <= lo if lo_exclusive else v < lo):
            raise argparse.ArgumentTypeError(
                f"number must be {'>' if lo_exclusive else '>='} {lo}")
        if hi is not None and v > hi:
            raise argparse.ArgumentTypeError(f"number must be <= {hi}")
        return v
    return parse

def _int_range(lo=None, hi=None):
    def parse(s):
        try:
            v = int(s, 10)
        except ValueError:
            raise argparse.ArgumentTypeError(f"not an integer: {s!r}")
        if lo is not None and v < lo:
            raise argparse.ArgumentTypeError(f"integer must be >= {lo}")
        if hi is not None and v > hi:
            raise argparse.ArgumentTypeError(f"integer must be <= {hi}")
        return v
    return parse

def _rgb(s):
    parts = s.split(",")
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("RGB must look like 220,30,30")
    try:
        values = [int(p, 10) for p in parts]
    except ValueError:
        raise argparse.ArgumentTypeError("RGB channels must be integers")
    if any(v < 0 or v > 255 for v in values):
        raise argparse.ArgumentTypeError("RGB channels must be 0..255")
    return values

def _positive_float_list(s):
    try:
        values = [float(p) for p in s.split(",") if p != ""]
    except ValueError:
        raise argparse.ArgumentTypeError("expected comma-separated numbers")
    if (not values or len(values) > 50 or
            any(not math.isfinite(v) or v <= 0 for v in values) or
            len(set(values)) != len(values)):
        raise argparse.ArgumentTypeError(
            "expected 1..50 unique positive finite numbers")
    return sorted(values)

def _check_data(value):
    if isinstance(value, str):
        if "\x00" in value:
            raise SystemExit("text must not contain NUL")
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise SystemExit("numbers must be finite")
    elif isinstance(value, dict):
        for k, v in value.items():
            _check_data(k); _check_data(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            _check_data(v)

def _js_data(value):
    _check_data(value)
    # JSON is the data literal; ensure the two legacy JS line separators are
    # escaped too. Quotes, backslashes and controls are handled by json.
    return (json.dumps(value, ensure_ascii=False, allow_nan=False)
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))

_DOCUMENT_GUARD = r"""
if (!app.documents.length) return "STOP no document open";
var __hits = [], __names = [];
for (var __di = 0; __di < app.documents.length; __di++) {
    __names.push(app.documents[__di].name);
    if (app.documents[__di].name === CFG.doc) __hits.push(app.documents[__di]);
}
if (__hits.length !== 1)
    return "STOP document name must match exactly one open document: " + CFG.doc +
           " matches=" + __hits.length + " open=[" + __names.join(" / ") + "]";
if (app.activeDocument !== __hits[0])
    return "STOP specified document is not active (never switches documents): " +
           CFG.doc + " active=" + app.activeDocument.name;
var doc = __hits[0];
var __layerStop = "", __fontStop = "";
function __layersExact(name){
    var hits = [];
    for (var i = 0; i < doc.layers.length; i++)
        if (doc.layers[i].name === name) hits.push(doc.layers[i]);
    return hits;
}
function __oneLayer(name){
    var hits = __layersExact(name);
    if (hits.length !== 1) {
        __layerStop = "STOP layer name must match exactly one top-level layer: " +
                      name + " matches=" + hits.length;
        return null;
    }
    return hits[0];
}
function __editableTop(item){
    try {
        return item.parent.typename === "Layer" && !item.locked && !item.hidden &&
               !item.layer.locked && item.layer.visible;
    } catch(e){ return false; }
}
function __fontOrStop(name){
    if (!name) return null;
    try { return app.textFonts.getByName(name); }
    catch(e){ __fontStop = "STOP font not found: " + name; return null; }
}
"""

def build_typed_jsx(recipe, cfg):
    path = ROOT / "recipes" / f"{recipe}.jsx"
    if not path.is_file():
        raise SystemExit(f"missing recipe body: {path}")
    return ("var CFG = " + _js_data(cfg) + ";\n" + _DOCUMENT_GUARD +
            path.read_text(encoding="utf-8"))

def _execute_typed(a, recipe, cfg):
    code = build_typed_jsx(recipe, cfg)
    if getattr(a, "print_jsx", False):
        print(code)
        return None
    result = execute(code, recipe, a.timeout)
    if result.startswith("STOP"):
        raise SystemExit(result)
    return result

def _print_typed(a, recipe, cfg):
    result = _execute_typed(a, recipe, cfg)
    if result is not None:
        print(result)

def cmd_inventory(a):
    _print_typed(a, "inventory", {"doc": a.doc})

def cmd_preflight(a):
    _print_typed(a, "preflight", {"doc": a.doc, "minTextPt": a.min_text_pt,
                                  "minStrokePt": a.min_stroke_pt})

def cmd_cleanup(a):
    _print_typed(a, "cleanup", {"doc": a.doc, "apply": a.apply,
                                "tinyPt": a.tiny_pt})

def cmd_normalize_line_widths(a):
    _print_typed(a, "normalize-line-widths",
                 {"doc": a.doc, "apply": a.apply, "layer": a.layer,
                  "widths": a.widths})

def cmd_replace_color_grid_snap(a):
    if len(set(a.snap_name)) != len(a.snap_name):
        raise SystemExit("--snap-name values must be unique")
    _print_typed(a, "replace-color-grid-snap",
                 {"doc": a.doc, "apply": a.apply, "layer": a.layer,
                  "fromRgb": a.from_rgb, "toRgb": a.to_rgb,
                  "tolerance": a.tolerance, "snapNames": a.snap_name,
                  "grid": a.grid})

def cmd_bulk_layer_move(a):
    if len(set(a.source_layer)) != len(a.source_layer):
        raise SystemExit("--source-layer values must be unique")
    if a.to_layer in a.source_layer:
        raise SystemExit("--to-layer must differ from every --source-layer")
    if (a.text_contains or a.min_size is not None or a.max_size is not None) and a.kind != "text":
        raise SystemExit("text filters require --kind text")
    if (a.min_stroke is not None or a.max_stroke is not None) and a.kind != "path":
        raise SystemExit("stroke filters require --kind path")
    for lo, hi, label in [(a.min_size, a.max_size, "size"),
                          (a.min_stroke, a.max_stroke, "stroke")]:
        if lo is not None and hi is not None and lo > hi:
            raise SystemExit(f"minimum {label} exceeds maximum")
    _print_typed(a, "bulk-layer-move",
                 {"doc": a.doc, "apply": a.apply,
                  "sourceLayers": a.source_layer, "toLayer": a.to_layer,
                  "kind": a.kind, "nameContains": a.name_contains,
                  "textContains": a.text_contains, "minSize": a.min_size,
                  "maxSize": a.max_size, "minStroke": a.min_stroke,
                  "maxStroke": a.max_stroke})

def cmd_scalebar_north(a):
    pt_per_m = a.pt_per_m
    if pt_per_m is None:
        # 1 m at 1:N is 1000/N mm on paper; 72 pt = 25.4 mm.
        pt_per_m = round(1000 / a.scale_denominator * 72 / 25.4, 6)
    _print_typed(a, "scalebar-north",
                 {"doc": a.doc, "apply": a.apply, "layer": a.layer,
                  "font": a.font, "x": a.x, "y": a.y, "totalM": a.total_m,
                  "segments": a.segments, "ptPerM": pt_per_m})

def _read_csv_rows(path):
    p = pathlib.Path(path)
    if not p.is_file():
        raise SystemExit(f"CSV file not found: {p}")
    with p.open(encoding="utf-8-sig", newline="") as f:
        rows = [row for row in csv.reader(f) if any(cell != "" for cell in row)]
    if not rows or len(rows) > 200 or max(len(r) for r in rows) > 50:
        raise SystemExit("CSV must have 1..200 non-empty rows and at most 50 columns")
    if any("\x00" in cell or len(cell) > 500 for row in rows for cell in row):
        raise SystemExit("CSV cells must not contain NUL or exceed 500 characters")
    return rows

def cmd_csv_table(a):
    _print_typed(a, "csv-table",
                 {"doc": a.doc, "apply": a.apply, "layer": a.layer,
                  "font": a.font, "x": a.x, "y": a.y, "size": a.size,
                  "rows": _read_csv_rows(a.csv)})

def cmd_page_numbers(a):
    _print_typed(a, "page-numbers",
                 {"doc": a.doc, "apply": a.apply, "layer": a.layer,
                  "font": a.font, "header": a.header, "size": a.size,
                  "startPage": a.start_page, "margin": a.margin})

def cmd_text_style_unify(a):
    exclude = [] if a.no_exclusions else (
        a.exclude_layer if a.exclude_layer is not None
        else ["Page furniture", "Scale and north"])
    if len(set(exclude)) != len(exclude):
        raise SystemExit("--exclude-layer values must be unique")
    _print_typed(a, "text-style-unify",
                 {"doc": a.doc, "apply": a.apply, "sizes": a.sizes,
                  "font": "" if a.keep_fonts else a.font,
                  "excludeLayers": exclude})

def cmd_export_artboards(a):
    out = pathlib.Path(a.out)
    if a.apply and not a.print_jsx:
        if out.exists() and (not out.is_dir() or any(out.iterdir())):
            raise SystemExit(f"export directory must be new or empty: {out}")
    pc_dir = ""
    if a.apply:
        stamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        job_name = f"export-{stamp}-{uuid.uuid4().hex[:8]}"
        pc_dir = ("<windows-install-dir>/jobs/" + job_name if a.print_jsx
                  else (remote_base() + "\\jobs\\" + job_name).replace("\\", "/"))
    result = _execute_typed(
        a, "export-artboards",
        {"doc": a.doc, "apply": a.apply, "resolution": a.resolution,
         "exportDir": pc_dir})
    if result is None:
        return
    print(result)
    if not a.apply:
        print(f"localOut={out} (nothing written)")
        return
    out.mkdir(parents=True, exist_ok=True)
    for line in result.splitlines()[1:]:
        name, size = line.rsplit("\t", 1)
        if pathlib.Path(name).name != name or name in ("", ".", ".."):
            raise SystemExit(f"unsafe exported file name: {name!r}")
        local = out / name
        _scp(_remote_scp_path(f"/jobs/{job_name}/{name}"), str(local))
        if local.stat().st_size != int(size):
            raise SystemExit(f"export size mismatch: {local}")
        print(f"fetched {local} ({size}B)")

def _new_output(path):
    out = pathlib.Path(path)
    if out.exists():
        raise SystemExit(f"output already exists (never overwrites): {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    return out

def cmd_contact_sheet(a):
    from PIL import Image, ImageDraw, ImageFont
    out = _new_output(a.out)
    files = [pathlib.Path(p) for p in a.inputs]
    missing = [str(p) for p in files if not p.is_file()]
    if missing:
        raise SystemExit("input images not found: " + ", ".join(missing))
    thumbs = []
    for p in sorted(files, key=lambda p: p.name):
        with Image.open(p) as opened:
            im = opened.convert("RGB")
        im.thumbnail((a.thumb, a.thumb))
        thumbs.append((p.name, im))
    cols = min(a.cols, len(thumbs)); rows = math.ceil(len(thumbs) / cols)
    cell_w = max(t.width for _, t in thumbs) + 16
    cell_h = max(t.height for _, t in thumbs) + 36
    sheet = Image.new("RGB", (cols * cell_w + 16, rows * cell_h + 16),
                      (245, 245, 245))
    dr = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for k, (name, t) in enumerate(thumbs):
        x = 16 + (k % cols) * cell_w; y = 16 + (k // cols) * cell_h
        sheet.paste(t, (x, y))
        dr.rectangle([x, y, x + t.width - 1, y + t.height - 1],
                     outline=(180, 180, 180))
        dr.text((x, y + t.height + 6), name, fill=(40, 40, 40), font=font)
    sheet.save(out)
    print(f"CONTACT {len(thumbs)} images {cols}x{rows} -> {out} "
          f"({sheet.width}x{sheet.height})")

def cmd_preview_diff(a):
    from PIL import Image, ImageDraw
    out = _new_output(a.out)
    for p in (a.before, a.after):
        if not pathlib.Path(p).is_file():
            raise SystemExit(f"input image not found: {p}")
    with Image.open(a.before) as opened:
        b = opened.convert("RGB")
    with Image.open(a.after) as opened:
        f = opened.convert("RGB")
    if b.size != f.size:
        raise SystemExit(f"STOP size mismatch before={b.size} after={f.size} "
                         "(same artboard/resolution required)")
    W, H = b.size
    bp, fp = b.load(), f.load()
    se = 0.0; changed = 0; tiles = set()
    for y in range(H):
        for x in range(W):
            d = [fp[x, y][c] - bp[x, y][c] for c in range(3)]
            se += sum(v * v for v in d)
            if max(abs(v) for v in d) > a.thresh:
                changed += 1
                tiles.add((x // a.tile, y // a.tile))
    rmse = math.sqrt(se / (W * H * 3))
    result = f.copy(); dr = ImageDraw.Draw(result)
    regions = []; seen = set()
    for t in sorted(tiles):
        if t in seen:
            continue
        stack, comp = [t], []
        while stack:
            c = stack.pop()
            if c in seen or c not in tiles:
                continue
            seen.add(c); comp.append(c)
            stack += [(c[0] + dx, c[1] + dy)
                      for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
        xs = [c[0] for c in comp]; ys = [c[1] for c in comp]
        regions.append((min(xs), min(ys), max(xs), max(ys)))
    for x0, y0, x1, y1 in regions:
        dr.rectangle([x0 * a.tile, y0 * a.tile,
                      min(W, (x1 + 1) * a.tile) - 1,
                      min(H, (y1 + 1) * a.tile) - 1],
                     outline=(220, 30, 30), width=3)
    result.save(out)
    print(f"DIFF size={W}x{H} rmse={rmse:.2f} changedPx={changed} "
          f"({changed / (W * H) * 100:.2f}%) changedTiles={len(tiles)} "
          f"regions={len(regions)} -> {out}")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", help="TOML config file (default: ARTBOARD_COURIER_CONFIG or ~/.config/artboard-courier/config.toml)")
    p.add_argument("--host", help="SSH host alias from your own SSH config")
    p.add_argument("--remote-dir", help="simple relative directory below the Windows user profile (default .artboard-courier)")
    p.add_argument("--timeout", type=_int_range(1, 3600), default=60)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("status"); s.add_parser("install"); s.add_parser("uninstall"); s.add_parser("documents")
    ins = s.add_parser("inspect", help="read-only JSON: layers, artboards, selection, texts, type counts")
    ins.add_argument("--doc", required=True, type=_nonempty, help="exact name of one open document")
    ins.add_argument("--out", required=True, help="new JSON file (never overwrites)")
    ins.add_argument("--texts-limit", type=_int_range(0, 100000), default=80,
        help="texts printed before truncating (full list stays in the file)")
    ins.add_argument("--full", action="store_true", help="print every text")
    pv = s.add_parser("preview", help="PNG of one artboard via imageCapture (no save, no activation)")
    pv.add_argument("--doc", required=True, type=_nonempty, help="exact name of one open document")
    pv.add_argument("--artboard", help="artboard index or name; default that document's active artboard")
    pv.add_argument("--resolution", type=_int_range(36, 1200), default=150)
    pv.add_argument("--max-px", type=_int_range(0, 100000), default=2400, help="cap long side in pixels (0 = no cap)")
    pv.add_argument("--out", required=True, help="new local PNG file (never overwrites)")
    r = s.add_parser("run", help="DANGER: arbitrary JSX, disabled unless enabled in config"); r.add_argument("file"); r.add_argument("--raw", action="store_true",
        help="send JSX unwrapped (last expression is the result)")
    h = s.add_parser("horizontalize", help="experimental: rotate matching/selected text horizontal")
    h.add_argument("--doc", required=True, type=_nonempty, help="exact name of the active document")
    h.add_argument("--experimental", action="store_true", required=True,
                   help="required: candidate form live-verified only on one fictional fixture; still experimental")
    h.add_argument("--pattern", help="regex matched against text contents")
    h.add_argument("--selection", action="store_true")
    h.add_argument("--apply", action="store_true", help="actually rotate (default: dry-run)")
    def typed(name, help, apply=True, experimental=None):
        q = s.add_parser(name, help=help)
        q.add_argument("--doc", required=True, type=_nonempty,
            help="exact name of the active document (never switches documents)")
        if apply:
            q.add_argument("--apply", action="store_true",
                help="make the change (default: dry-run)")
        q.add_argument("--print-jsx", action="store_true",
            help="print generated JSX and contact nothing")
        if experimental:
            q.add_argument("--experimental", action="store_true",
                help=experimental)
        q.set_defaults(_experimental_mode=("always" if experimental and experimental.startswith("required:") else
                                           "apply" if experimental else ""))
        return q
    positive = _float_range(0, lo_exclusive=True)
    nonnegative = _float_range(0)
    finite = _float_range()
    typed("inventory", "read-only line widths, fonts, colors, empties, duplicates",
          apply=False)
    q = typed("preflight", "read-only submission check", apply=False)
    q.add_argument("--min-text-pt", type=positive, default=7)
    q.add_argument("--min-stroke-pt", type=positive, default=0.25)
    q = typed("cleanup", "duplicate/tiny/invisible paths and empty texts (apply experimental)", experimental="required with --apply: CLI apply live-verified only on one fictional fixture; still experimental")
    q.add_argument("--tiny-pt", type=positive, default=1)
    q = typed("normalize-line-widths", "experimental: snap stroke widths in one layer", experimental="required: CLI form live-verified only on one fictional fixture; still experimental")
    q.add_argument("--layer", required=True, type=_nonempty)
    q.add_argument("--widths", type=_positive_float_list,
                   default=[0.25, 0.5, 1.0, 2.0, 4.0],
                   help="comma-separated standard widths in pt")
    q = typed("replace-color-grid-snap",
              "experimental: replace one stroke RGB in a layer and optionally snap named paths", experimental="required: CLI form live-verified only on one fictional fixture; still experimental")
    q.add_argument("--layer", required=True, type=_nonempty)
    q.add_argument("--from-rgb", required=True, type=_rgb, metavar="R,G,B")
    q.add_argument("--to-rgb", required=True, type=_rgb, metavar="R,G,B")
    q.add_argument("--tolerance", type=_float_range(0, 255), default=2)
    q.add_argument("--snap-name", action="append", default=[], type=_nonempty,
                   help="exact path name to snap (repeatable)")
    q.add_argument("--grid", type=positive, default=10)
    q = typed("bulk-layer-move", "move a kind/filter from exact layers to one layer (apply experimental)", experimental="required with --apply: CLI apply live-verified only on one fictional fixture; still experimental")
    q.add_argument("--source-layer", action="append", required=True,
                   type=_nonempty, help="exact source layer (repeatable)")
    q.add_argument("--to-layer", required=True, type=_nonempty)
    q.add_argument("--kind", choices=["text", "path", "image", "all"],
                   default="text")
    q.add_argument("--name-contains", type=_text, default="")
    q.add_argument("--text-contains", type=_text, default="")
    q.add_argument("--min-size", type=positive); q.add_argument("--max-size", type=positive)
    q.add_argument("--min-stroke", type=nonnegative); q.add_argument("--max-stroke", type=nonnegative)
    q = typed("scalebar-north", "editable scale bar and north arrow")
    scale = q.add_mutually_exclusive_group(required=True)
    scale.add_argument("--scale-denominator", type=positive,
                       help="500 for a 1:500 drawing")
    scale.add_argument("--pt-per-m", type=positive)
    q.add_argument("--x", type=finite, default=60); q.add_argument("--y", type=finite, default=80)
    q.add_argument("--total-m", type=positive, default=20)
    q.add_argument("--segments", type=_int_range(1, 100), default=4)
    q.add_argument("--layer", type=_nonempty, default="Scale and north")
    q.add_argument("--font", type=_text, default=DEFAULT_FONT)
    q = typed("csv-table", "CSV file to editable text frames and rules (apply experimental)", experimental="required with --apply: CLI apply live-verified only on one fictional fixture; still experimental")
    q.add_argument("--csv", required=True, help="UTF-8 CSV file")
    q.add_argument("--x", type=finite, default=60); q.add_argument("--y", type=finite, default=500)
    q.add_argument("--size", type=positive, default=11)
    q.add_argument("--layer", type=_nonempty, default="Table")
    q.add_argument("--font", type=_text, default=DEFAULT_FONT)
    q = typed("page-numbers", "experimental: common header and page numbers on every artboard", experimental="required: CLI form live-verified only on one fictional fixture; still experimental")
    q.add_argument("--header", type=_text, default="")
    q.add_argument("--size", type=positive, default=10)
    q.add_argument("--start-page", type=_int_range(0, 100000), default=1)
    q.add_argument("--margin", type=nonnegative, default=24)
    q.add_argument("--layer", type=_nonempty, default="Page furniture")
    q.add_argument("--font", type=_text, default=DEFAULT_FONT)
    q = typed("text-style-unify", "experimental: snap text sizes and optionally unify font", experimental="required: CLI form live-verified only on one fictional fixture; still experimental")
    q.add_argument("--sizes", type=_positive_float_list,
                   default=[9.0, 11.0, 14.0, 18.0, 24.0, 36.0])
    q.add_argument("--font", type=_text, default=DEFAULT_FONT, help="exact Illustrator font name; empty keeps fonts")
    q.add_argument("--keep-fonts", action="store_true")
    q.add_argument("--exclude-layer", action="append", type=_nonempty,
                   help="replace the default exclusions (repeatable)")
    q.add_argument("--no-exclusions", action="store_true")
    q = typed("export-artboards", "PNG every artboard and fetch new files")
    q.add_argument("--out", required=True, help="new or empty local directory")
    q.add_argument("--resolution", type=_int_range(36, 1200), default=150)
    q = s.add_parser("contact-sheet", help="local contact sheet from images")
    q.add_argument("--out", required=True); q.add_argument("inputs", nargs="+")
    q.add_argument("--cols", type=_int_range(1, 20), default=3)
    q.add_argument("--thumb", type=_int_range(32, 4000), default=560)
    q = s.add_parser("preview-diff", help="local before/after PNG diff")
    q.add_argument("before"); q.add_argument("after")
    q.add_argument("--out", required=True)
    q.add_argument("--tile", type=_int_range(4, 1000), default=40)
    q.add_argument("--thresh", type=_int_range(0, 255), default=12)
    a = p.parse_args()
    load_config(a)
    mode = getattr(a, "_experimental_mode", "")
    if mode == "always" and not getattr(a, "experimental", False):
        raise SystemExit(f"{a.cmd} is experimental in this candidate; pass --experimental after reading README.md")
    if mode == "apply" and getattr(a, "apply", False) and not getattr(a, "experimental", False):
        raise SystemExit(f"{a.cmd} --apply is experimental in this candidate; review the dry-run, then pass --experimental")
    {"status": cmd_status, "documents": cmd_documents, "inspect": cmd_inspect,
     "preview": cmd_preview, "run": cmd_run, "horizontalize": cmd_horizontalize,
     "inventory": cmd_inventory, "preflight": cmd_preflight,
     "cleanup": cmd_cleanup,
     "normalize-line-widths": cmd_normalize_line_widths,
     "replace-color-grid-snap": cmd_replace_color_grid_snap,
     "bulk-layer-move": cmd_bulk_layer_move,
     "scalebar-north": cmd_scalebar_north, "csv-table": cmd_csv_table,
     "page-numbers": cmd_page_numbers,
     "text-style-unify": cmd_text_style_unify,
     "export-artboards": cmd_export_artboards,
     "contact-sheet": cmd_contact_sheet, "preview-diff": cmd_preview_diff,
     "install": lambda a: install(), "uninstall": lambda a: uninstall()}[a.cmd](a)

if __name__ == "__main__":
    main()

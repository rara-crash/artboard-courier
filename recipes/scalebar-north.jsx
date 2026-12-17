// Typed command body: scalebar-north. Dry-run default; existing layer STOPs.
if (__layersExact(CFG.layer).length) return "STOP layer already exists: " + CFG.layer;
var font = __fontOrStop(CFG.font);
if (__fontStop) return __fontStop;
var segW = CFG.totalM / CFG.segments * CFG.ptPerM, barH = 6, i;
var plan = "doc=" + doc.name + " scalebar " + CFG.totalM + "m/" + CFG.segments +
           "seg width=" + Math.round(CFG.totalM*CFG.ptPerM*10)/10 +
           "pt ptPerM=" + CFG.ptPerM + " + north arrow layer=" + CFG.layer;
if (!CFG.apply) return "DRY-RUN " + plan;
var lay = doc.layers.add(); lay.name = CFG.layer;
function rgb(r,g,b){ var c = new RGBColor(); c.red=r; c.green=g; c.blue=b; return c; }
var black = rgb(30,30,30), white = rgb(255,255,255);
function text(s, tx, ty, size, name){
    var t = lay.textFrames.add(); t.contents = s; t.name = name;
    t.textRange.characterAttributes.size = size;
    if (font) t.textRange.characterAttributes.textFont = font;
    t.position = [tx, ty]; return t;
}
for (i = 0; i < CFG.segments; i++){
    var r = lay.pathItems.rectangle(CFG.y, CFG.x + i*segW, segW, barH);
    r.name = "scalebar-seg" + i; r.filled = true; r.fillColor = (i % 2) ? white : black;
    r.stroked = true; r.strokeColor = black; r.strokeWidth = 0.5;
}
for (i = 0; i <= CFG.segments; i++)
    text(String(CFG.totalM/CFG.segments*i) + (i === CFG.segments ? "m" : ""),
         CFG.x + i*segW - 4, CFG.y + 14, 9, "scalebar-label" + i);
var cx = CFG.x + CFG.totalM*CFG.ptPerM + 50, cy = CFG.y - 4, R = 18;
var circ = lay.pathItems.ellipse(cy + R, cx - R, R*2, R*2);
circ.name = "north-circle"; circ.filled = false; circ.stroked = true;
circ.strokeColor = black; circ.strokeWidth = 0.75;
var tri = lay.pathItems.add(); tri.name = "north-arrow";
tri.setEntirePath([[cx, cy + R - 3], [cx - 6, cy - 8], [cx + 6, cy - 8]]);
tri.closed = true; tri.filled = true; tri.fillColor = black; tri.stroked = false;
text("N", cx - 4, cy + R + 14, 12, "north-N");
return "APPLIED " + plan + " texts=" + lay.textFrames.length + " paths=" + lay.pathItems.length;

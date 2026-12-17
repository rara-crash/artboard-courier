// Typed command body: page-numbers. Dry-run default; existing layer STOPs.
if (__layersExact(CFG.layer).length) return "STOP layer already exists: " + CFG.layer;
var font = __fontOrStop(CFG.font);
if (__fontStop) return __fontStop;
var n = doc.artboards.length, i;
var plan = "doc=" + doc.name + " artboards=" + n + " pages=" + CFG.startPage +
           ".." + (CFG.startPage + n - 1) +
           " header=" + (CFG.header ? "yes" : "none") + " layer=" + CFG.layer;
if (!CFG.apply) return "DRY-RUN " + plan;
var lay = doc.layers.add(); lay.name = CFG.layer;
function text(s, x, y, name){
    var t = lay.textFrames.add(); t.contents = s; t.name = name;
    t.textRange.characterAttributes.size = CFG.size;
    if (font) t.textRange.characterAttributes.textFont = font;
    var c = new RGBColor(); c.red = 90; c.green = 90; c.blue = 90;
    t.textRange.characterAttributes.fillColor = c;
    t.position = [x, y]; return t;
}
for (i = 0; i < n; i++){
    var r = doc.artboards[i].artboardRect;
    if (CFG.header) text(CFG.header, r[0] + CFG.margin, r[1] - CFG.margin, "header-" + (i + 1));
    var t = text(String(CFG.startPage + i), r[2] - CFG.margin,
                 r[3] + CFG.margin + CFG.size, "pagenum-" + (i + 1));
    t.position = [r[2] - CFG.margin - t.width, r[3] + CFG.margin + CFG.size];
}
return "APPLIED " + plan + " texts=" + lay.textFrames.length;

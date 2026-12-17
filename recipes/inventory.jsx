// Typed command body: inventory. ai_bridge.py supplies CFG, doc, and guards.
// Read-only. Typed collections only; never indexes through doc.pageItems.
var i, j;
function bump(map, key){ map[key] = (map[key] || 0) + 1; }
function dump(map){ var a=[]; for(var k in map) a.push(k+"x"+map[k]); a.sort(); return a.join(", "); }
function colorKey(c){
    try {
        if (c.typename === "RGBColor") return "rgb("+Math.round(c.red)+","+Math.round(c.green)+","+Math.round(c.blue)+")";
        if (c.typename === "GrayColor") return "gray"+Math.round(c.gray);
        return c.typename;
    } catch(e){ return "?"; }
}
var widths={}, colors={}, fonts={}, hashes={}, dups=[], overflow=[], emptyTexts=[];
var DP = doc.pathItems;
for (i = 0; i < DP.length; i++) {
    var p = DP[i];
    try { if (p.stroked) { bump(widths, String(Math.round(p.strokeWidth*100)/100)); bump(colors, "stroke:"+colorKey(p.strokeColor)); } } catch(e){}
    try { if (p.filled) bump(colors, "fill:"+colorKey(p.fillColor)); } catch(e){}
    try {
        var pts = [];
        for (j = 0; j < p.pathPoints.length; j++)
            pts.push(Math.round(p.pathPoints[j].anchor[0]*10)/10 + "," + Math.round(p.pathPoints[j].anchor[1]*10)/10);
        var h = pts.join(";") + "|" + p.closed;
        if (hashes[h]) dups.push(hashes[h] + "=" + (p.name || ("path"+i)));
        else hashes[h] = p.name || ("path"+i);
    } catch(e){}
}
var DT = doc.textFrames;
for (i = 0; i < DT.length; i++) {
    var t = DT[i];
    try { bump(fonts, t.textRange.characterAttributes.textFont.name + "/" + t.textRange.characterAttributes.size); } catch(e){}
    if (!t.contents) emptyTexts.push(t.name || ("text"+i));
    if (String(t.kind).indexOf("AREATEXT") >= 0 && t.contents) {
        var lineChars = 0;
        for (j = 0; j < t.lines.length; j++) lineChars += t.lines[j].characters.length;
        if (lineChars < t.contents.length)
            overflow.push((t.name || ("text"+i)) + "(visible~" + lineChars + "/" + t.contents.length + ")");
    }
}
var emptyLayers = [];
for (i = 0; i < doc.layers.length; i++)
    if (!doc.layers[i].pageItems.length) emptyLayers.push(doc.layers[i].name);
return "document=" + doc.name + " artboards=" + doc.artboards.length + " layers=" + doc.layers.length +
    " texts=" + DT.length + " paths=" + DP.length +
    " placed=" + doc.placedItems.length + " raster=" + doc.rasterItems.length +
    "\nlineWidthsPt: " + dump(widths) +
    "\nfonts: " + dump(fonts) +
    "\ncolors: " + dump(colors) +
    "\nemptyLayers: " + (emptyLayers.join(", ") || "none") +
    "\nemptyTexts: " + (emptyTexts.join(", ") || "none") +
    "\noverflowAreaTexts: " + (overflow.join(", ") || "none") +
    "\nduplicatePaths: " + (dups.join(", ") || "none");

// Typed command body: preflight. Read-only; typed collections only.
var i, j, abs = [];
for (i = 0; i < doc.artboards.length; i++) abs.push(doc.artboards[i].artboardRect);
function insideAny(b){
    for (var k = 0; k < abs.length; k++){
        var a = abs[k];
        if (b[0] >= a[0]-0.5 && b[1] <= a[1]+0.5 && b[2] <= a[2]+0.5 && b[3] >= a[3]-0.5) return true;
    }
    return false;
}
var overflow=[], outside=[], tiny=[], hair=[], missing=[], empty=[];
for (i = 0; i < doc.textFrames.length; i++){
    var t = doc.textFrames[i];
    try {
        if (!t.contents) empty.push(t.name || "(text"+i+")");
        var sz = t.textRange.characterAttributes.size;
        if (t.contents && sz < CFG.minTextPt) tiny.push((t.name||t.contents) + "(" + sz + "pt)");
        if (String(t.kind).indexOf("AREATEXT") >= 0 && t.contents){
            var vis = 0;
            for (j = 0; j < t.lines.length; j++) vis += t.lines[j].characters.length;
            if (vis < t.contents.length) overflow.push((t.name||"(text)") + "(~"+vis+"/"+t.contents.length+")");
        }
        if (t.contents && !insideAny(t.geometricBounds)) outside.push("text:" + (t.name || t.contents));
    } catch(e){}
}
for (i = 0; i < doc.pathItems.length; i++){
    var p = doc.pathItems[i];
    try {
        if (p.stroked && p.strokeWidth < CFG.minStrokePt) hair.push((p.name||("(path"+i+")")) + "(" + p.strokeWidth + "pt)");
        if ((p.filled || p.stroked) && !insideAny(p.geometricBounds)) outside.push("path:" + (p.name || i));
    } catch(e){}
}
for (i = 0; i < doc.placedItems.length; i++){
    var q = doc.placedItems[i];
    try { if (!q.file || !q.file.exists) missing.push(q.name || ("placed"+i)); }
    catch(e){ missing.push(q.name || ("placed"+i)); }
    try { if (!insideAny(q.geometricBounds)) outside.push("placed:" + (q.name || i)); } catch(e){}
}
function sec(name, a){ return name + "=" + a.length + (a.length ? " [" + a.join(", ") + "]" : ""); }
var total = overflow.length + outside.length + tiny.length + hair.length + missing.length + empty.length;
return "PREFLIGHT doc=" + doc.name + " issues=" + total + "\n" +
    sec("overflow", overflow) + "\n" + sec("outsideArtboard", outside) + "\n" +
    sec("tinyText", tiny) + "\n" + sec("hairline", hair) + "\n" +
    sec("missingLinks", missing) + "\n" + sec("emptyTexts", empty);

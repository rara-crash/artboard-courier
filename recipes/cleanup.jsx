// Typed command body: cleanup. Dry-run unless CFG.apply.
// Exact duplicates (first kept), tiny fragments, invisible paths, empty texts.
// Locked/hidden and nested group/clipping internals are never removed.
var i, j, hashes = {}, targets = [], report = [], skipped = 0;
for (i = 0; i < doc.pathItems.length; i++){
    var p = doc.pathItems[i], why = "";
    try {
        if (!__editableTop(p)) { skipped++; continue; }
        var b = p.geometricBounds;
        var w = Math.abs(b[2]-b[0]), h = Math.abs(b[1]-b[3]);
        var pts = [];
        for (j = 0; j < p.pathPoints.length; j++)
            pts.push(Math.round(p.pathPoints[j].anchor[0]*10)/10 + "," + Math.round(p.pathPoints[j].anchor[1]*10)/10);
        var key = pts.join(";") + "|" + p.closed + "|" + p.filled + "|" + p.stroked +
                  "|" + (p.stroked ? Math.round(p.strokeWidth*100)/100 : 0);
        if (!p.filled && !p.stroked) why = "invisible";
        else if (Math.max(w,h) < CFG.tinyPt) why = "tiny(" + Math.round(Math.max(w,h)*100)/100 + "pt)";
        else if (hashes[key]) why = "duplicate-of:" + hashes[key];
        else hashes[key] = p.name || ("path"+i);
        if (why){ targets.push(p); report.push((p.name||("path"+i)) + " " + why); }
    } catch(e){ skipped++; }
}
for (i = 0; i < doc.textFrames.length; i++){
    var t = doc.textFrames[i];
    try {
        if (!t.contents && __editableTop(t)){ targets.push(t); report.push((t.name||("text"+i)) + " empty-text"); }
    } catch(e){ skipped++; }
}
var removed = 0;
if (CFG.apply){
    for (i = targets.length - 1; i >= 0; i--){ try { targets[i].remove(); removed++; } catch(e){} }
}
return (CFG.apply ? "APPLIED" : "DRY-RUN") + " doc=" + doc.name + " targets=" + targets.length +
    " skippedLockedHiddenNestedOrUnreadable=" + skipped +
    (CFG.apply ? " removed=" + removed : "") + "\n" + (report.join("\n") || "none");

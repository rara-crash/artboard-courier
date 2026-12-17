// Typed command body: text-style-unify. Dry-run default, frame by frame.
var font = __fontOrStop(CFG.font);
if (__fontStop) return __fontStop;
function nearest(w){ var b = CFG.sizes[0];
    for (var k = 0; k < CFG.sizes.length; k++)
        if (Math.abs(CFG.sizes[k] - w) < Math.abs(b - w)) b = CFG.sizes[k];
    return b; }
var plan = [], skips = 0, i, j;
for (i = 0; i < doc.textFrames.length; i++){
    var t = doc.textFrames[i];
    try {
        if (!t.contents) continue;
        var ex = false;
        for (j = 0; j < CFG.excludeLayers.length; j++)
            if (t.layer.name === CFG.excludeLayers[j]) ex = true;
        if (ex || t.locked || t.hidden || t.layer.locked || !t.layer.visible){ skips++; continue; }
        var ca = t.textRange.characterAttributes;
        var to = nearest(ca.size);
        var fontChange = !!(font && ca.textFont.name !== CFG.font);
        if (Math.abs(to - ca.size) > 0.001 || fontChange)
            plan.push({ item: t, from: Math.round(ca.size * 10) / 10, to: to,
                        fromFont: ca.textFont.name, fontChange: fontChange });
    } catch(e){ skips++; }
}
var rows = [];
for (i = 0; i < plan.length; i++)
    rows.push((plan[i].item.name || plan[i].item.contents) + " " + plan[i].from + "->" + plan[i].to + "pt" +
              (plan[i].fontChange ? " font:" + plan[i].fromFont + "->" + CFG.font : ""));
if (!CFG.apply)
    return "DRY-RUN doc=" + doc.name + " targets=" + plan.length + " skipped=" + skips +
           "\n" + (rows.join("\n") || "none");
for (i = 0; i < plan.length; i++){
    plan[i].item.textRange.characterAttributes.size = plan[i].to;
    if (plan[i].fontChange) plan[i].item.textRange.characterAttributes.textFont = font;
}
var back = [];
for (i = 0; i < plan.length; i++)
    back.push((plan[i].item.name || "?") + "=" + plan[i].item.textRange.characterAttributes.size + "pt/" +
              plan[i].item.textRange.characterAttributes.textFont.name);
return "APPLIED doc=" + doc.name + " targets=" + plan.length + " skipped=" + skips +
       "\n" + (back.join("\n") || "none");

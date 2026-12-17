// Typed command body: replace-color-grid-snap. One exact layer, dry-run default.
var layer = __oneLayer(CFG.layer);
if (!layer) return __layerStop;
if (layer.locked || !layer.visible) return "STOP layer is locked or hidden: " + CFG.layer;
function match(c){ return c && c.typename==="RGBColor" &&
  Math.abs(c.red-CFG.fromRgb[0])<=CFG.tolerance &&
  Math.abs(c.green-CFG.fromRgb[1])<=CFG.tolerance &&
  Math.abs(c.blue-CFG.fromRgb[2])<=CFG.tolerance; }
var colored = [], skipped = 0, DP = layer.pathItems, i, j;
for (i = 0; i < DP.length; i++) {
    try {
        if (DP[i].stroked && match(DP[i].strokeColor)) {
            if (__editableTop(DP[i])) colored.push(DP[i]); else skipped++;
        }
    } catch(e){ skipped++; }
}
var snaps = [];
for (i = 0; i < CFG.snapNames.length; i++) {
    var hits = [];
    for (j = 0; j < DP.length; j++) if (DP[j].name === CFG.snapNames[i]) hits.push(DP[j]);
    if (hits.length !== 1)
        return "STOP snap name must match exactly one path in the layer: " + CFG.snapNames[i] + " matches=" + hits.length;
    if (!__editableTop(hits[0])) return "STOP snap target is locked, hidden, or nested: " + CFG.snapNames[i];
    snaps.push(hits[0]);
}
var names = [], snapRows = [];
for (i = 0; i < colored.length; i++) names.push(colored[i].name || ("path"+i));
for (i = 0; i < snaps.length; i++) {
    var p0 = snaps[i].position;
    snapRows.push(snaps[i].name + " " + p0.join(",") + "->" +
        (Math.round(p0[0]/CFG.grid)*CFG.grid) + "," + (Math.round(p0[1]/CFG.grid)*CFG.grid));
}
var desc = "doc=" + doc.name + " layer=" + CFG.layer + " colorTargets=" + colored.length +
    " [" + names.join(", ") + "] snapTargets=" + snaps.length + " skipped=" + skipped +
    (snapRows.length ? "\n" + snapRows.join("\n") : "");
if (!CFG.apply) return "DRY-RUN " + desc;
var c = new RGBColor(); c.red = CFG.toRgb[0]; c.green = CFG.toRgb[1]; c.blue = CFG.toRgb[2];
for (i = 0; i < colored.length; i++) colored[i].strokeColor = c;
for (i = 0; i < snaps.length; i++) {
    var p = snaps[i];
    p.position = [Math.round(p.position[0]/CFG.grid)*CFG.grid, Math.round(p.position[1]/CFG.grid)*CFG.grid];
}
return "APPLIED " + desc + "\nstroke=rgb(" + CFG.toRgb.join(",") + ")";

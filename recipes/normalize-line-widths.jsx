// Typed command body: normalize-line-widths. One exact layer, dry-run default.
var layer = __oneLayer(CFG.layer);
if (!layer) return __layerStop;
if (layer.locked || !layer.visible) return "STOP layer is locked or hidden: " + CFG.layer;
function nearest(w){ var best=CFG.widths[0];
  for(var k=0;k<CFG.widths.length;k++) if(Math.abs(CFG.widths[k]-w)<Math.abs(best-w)) best=CFG.widths[k];
  return best; }
var plan = [], skipped = 0, DP = layer.pathItems, i;
for (i = 0; i < DP.length; i++) {
    var p = DP[i];
    try {
        if (!p.stroked) continue;
        if (!__editableTop(p)) { skipped++; continue; }
        var to = nearest(p.strokeWidth);
        if (Math.abs(to - p.strokeWidth) > 0.001) plan.push({ item:p, from:p.strokeWidth, to:to });
    } catch(e){ skipped++; }
}
var rows = [];
for (i = 0; i < plan.length; i++) rows.push((plan[i].item.name || ("path"+i)) + " " + plan[i].from + "->" + plan[i].to);
if (!CFG.apply) return "DRY-RUN doc=" + doc.name + " layer=" + CFG.layer + " targets=" + plan.length +
    " skipped=" + skipped + "\n" + (rows.join("\n") || "none");
for (i = 0; i < plan.length; i++) plan[i].item.strokeWidth = plan[i].to;
var back = [];
for (i = 0; i < plan.length; i++) back.push((plan[i].item.name || ("path"+i)) + "=" + plan[i].item.strokeWidth);
return "APPLIED doc=" + doc.name + " layer=" + CFG.layer + " targets=" + plan.length +
    " skipped=" + skipped + "\n" + (back.join("\n") || "none");

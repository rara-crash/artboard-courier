// Typed command body: bulk-layer-move. Exact source layers, one destination,
// kind + optional filters, dry-run default. Locked/hidden/nested items are
// reported and never moved, so groups and clipping masks are not broken.
var i, j, k, sources = [];
for (i = 0; i < CFG.sourceLayers.length; i++) {
    var L = __oneLayer(CFG.sourceLayers[i]);
    if (!L) return __layerStop;
    sources.push(L);
}
var destHits = __layersExact(CFG.toLayer);
if (destHits.length > 1) return "STOP destination layer name is ambiguous: " + CFG.toLayer;
if (destHits.length === 1 && (destHits[0].locked || !destHits[0].visible))
    return "STOP destination layer is locked or hidden: " + CFG.toLayer;
function contains(s, part){ return !part || String(s).indexOf(part) >= 0; }
function inRange(v, lo, hi){ return (lo === null || v >= lo) && (hi === null || v <= hi); }
function skipReason(item, layer){
    if (layer.locked) return "locked-layer";
    if (!layer.visible) return "hidden-layer";
    if (item.locked) return "locked-item";
    if (item.hidden) return "hidden-item";
    if (item.parent.typename !== "Layer") return "nested-" + item.parent.typename;
    return "";
}
var plan = [], skips = [];
function consider(item, layer, kind, why){
    if (!contains(item.name || "", CFG.nameContains)) return;
    var r = skipReason(item, layer);
    if (r) skips.push((item.name || "(unnamed)") + "(" + r + ")");
    else plan.push({ item:item, kind:kind, why:why, from:layer.name });
}
for (i = 0; i < sources.length; i++) {
    var layer = sources[i];
    if (CFG.kind === "text" || CFG.kind === "all") {
        var texts = layer.textFrames;
        for (j = 0; j < texts.length; j++) {
            var t = texts[j], size = null;
            try { size = t.textRange.characterAttributes.size; } catch(e){}
            if (!contains(t.contents || "", CFG.textContains)) continue;
            if ((CFG.minSize !== null || CFG.maxSize !== null) &&
                (size === null || !inRange(size, CFG.minSize, CFG.maxSize))) continue;
            consider(t, layer, "text", "size=" + size);
        }
    }
    if (CFG.kind === "path" || CFG.kind === "all") {
        var paths = layer.pathItems;
        for (j = 0; j < paths.length; j++) {
            var p = paths[j], width = null;
            try { width = p.stroked ? p.strokeWidth : null; } catch(e){}
            if ((CFG.minStroke !== null || CFG.maxStroke !== null) &&
                (width === null || !inRange(width, CFG.minStroke, CFG.maxStroke))) continue;
            consider(p, layer, "path", "strokeWidth=" + width);
        }
    }
    if (CFG.kind === "image" || CFG.kind === "all") {
        var kinds = ["placedItems", "rasterItems"];
        for (k = 0; k < kinds.length; k++) {
            var imgs = layer[kinds[k]];
            for (j = 0; j < imgs.length; j++) consider(imgs[j], layer, "image", kinds[k]);
        }
    }
}
var rows = [];
for (i = 0; i < plan.length; i++)
    rows.push((plan[i].item.name || "(unnamed)") + " [" + plan[i].kind + " " + plan[i].why +
              "] " + plan[i].from + " -> " + CFG.toLayer);
var head = "doc=" + doc.name + " kind=" + CFG.kind + " targets=" + plan.length +
           " destination=" + CFG.toLayer + (destHits.length ? " (existing)" : " (will create)");
if (!CFG.apply)
    return "DRY-RUN " + head + "\n" + (rows.join("\n") || "none") +
           "\nSKIP " + skips.length + ": " + skips.join(", ");
var dest = destHits.length ? destHits[0] : null;
if (!dest) { dest = doc.layers.add(); dest.name = CFG.toLayer; }
for (i = 0; i < plan.length; i++) plan[i].item.move(dest, ElementPlacement.PLACEATEND);
var back = [];
for (i = 0; i < plan.length; i++) back.push((plan[i].item.name || "(unnamed)") + "@" + plan[i].item.layer.name);
return "APPLIED " + head + "\n" + (back.join("\n") || "none") +
       "\nSKIP " + skips.length + ": " + skips.join(", ");

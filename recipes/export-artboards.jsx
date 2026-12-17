// Typed command body: export-artboards. imageCapture only: no save, no
// dialog, active artboard untouched. Dry-run default; never overwrites.
var i;
function pad(k){ return (k < 10 ? "0" : "") + k; }
function safe(s){ return String(s).replace(/[\\\/:*?"<>|\u0000-\u001f]/g, "_"); }
var names = [], seen = {};
for (i = 0; i < doc.artboards.length; i++) {
    var n = pad(i + 1) + "_" + safe(doc.artboards[i].name) + ".png";
    if (seen[n]) return "STOP exported file names collide: " + n;
    seen[n] = true; names.push(n);
}
var plan = "doc=" + doc.name + " export " + names.length + " artboards @" +
           CFG.resolution + "dpi";
if (!CFG.apply) return "DRY-RUN " + plan + "\n" + names.join("\n");
var dir = new Folder(CFG.exportDir);
if (!dir.exists && !dir.create()) return "STOP cannot create export directory";
for (i = 0; i < names.length; i++)
    if (new File(CFG.exportDir + "/" + names[i]).exists)
        return "STOP file already exists (never overwrites): " + names[i];
var done = [];
for (i = 0; i < doc.artboards.length; i++){
    var o = new ImageCaptureOptions();
    o.resolution = CFG.resolution; o.antiAliasing = true;
    o.transparency = false; o.matte = true;
    var w = new RGBColor(); w.red = 255; w.green = 255; w.blue = 255; o.matteColor = w;
    var f = new File(CFG.exportDir + "/" + names[i]);
    doc.imageCapture(f, doc.artboards[i].artboardRect, o);
    if (!f.exists || !f.length) return "STOP capture failed: " + names[i];
    done.push(names[i] + "\t" + f.length);
}
return "APPLIED " + plan + "\n" + done.join("\n");

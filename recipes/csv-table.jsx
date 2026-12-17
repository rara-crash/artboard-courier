// Typed command body: csv-table. Python parses and validates the CSV and
// passes rows as data; this body only draws editable text frames and rules.
if (__layersExact(CFG.layer).length) return "STOP layer already exists: " + CFG.layer;
var font = __fontOrStop(CFG.font);
if (__fontStop) return __fontStop;
var rows = CFG.rows, i, j, cols = 0;
for (i = 0; i < rows.length; i++) cols = Math.max(cols, rows[i].length);
var widths = [];
for (j = 0; j < cols; j++){
    var m = 2;
    for (i = 0; i < rows.length; i++)
        if (rows[i][j]) m = Math.max(m, String(rows[i][j]).length);
    widths.push(m * CFG.size * 0.95 + 14);
}
var rowH = CFG.size * 1.9, totalW = 0;
for (j = 0; j < cols; j++) totalW += widths[j];
var plan = "doc=" + doc.name + " table rows=" + rows.length + " cols=" + cols +
           " size=" + Math.round(totalW) + "x" + Math.round(rowH*rows.length) +
           "pt layer=" + CFG.layer;
if (!CFG.apply) return "DRY-RUN " + plan;
var lay = doc.layers.add(); lay.name = CFG.layer;
function rgb(r,g,b){ var c = new RGBColor(); c.red=r; c.green=g; c.blue=b; return c; }
var ink = rgb(40,40,40), head = rgb(225,235,225), x = CFG.x, y = CFG.y;
var hd = lay.pathItems.rectangle(y, x, totalW, rowH);
hd.name = "table-header"; hd.filled = true; hd.fillColor = head; hd.stroked = false;
for (i = 0; i <= rows.length; i++){
    var ln = lay.pathItems.add(); ln.name = "table-rule-h" + i;
    ln.setEntirePath([[x, y - i*rowH], [x + totalW, y - i*rowH]]);
    ln.filled = false; ln.stroked = true; ln.strokeColor = ink;
    ln.strokeWidth = (i===0||i===rows.length) ? 1 : 0.4;
}
var cx = x;
for (j = 0; j <= cols; j++){
    var v = lay.pathItems.add(); v.name = "table-rule-v" + j;
    v.setEntirePath([[cx, y], [cx, y - rowH*rows.length]]);
    v.filled = false; v.stroked = true; v.strokeColor = ink; v.strokeWidth = 0.4;
    if (j < cols) cx += widths[j];
}
for (i = 0; i < rows.length; i++){
    cx = x;
    for (j = 0; j < cols; j++){
        if (rows[i][j]){
            var t = lay.textFrames.add(); t.contents = rows[i][j];
            t.name = "table-r" + i + "c" + j;
            t.textRange.characterAttributes.size = CFG.size;
            if (font) t.textRange.characterAttributes.textFont = font;
            t.position = [cx + 7, y - i*rowH - 5];
        }
        cx += widths[j];
    }
}
return "APPLIED " + plan + " texts=" + lay.textFrames.length + " paths=" + lay.pathItems.length;

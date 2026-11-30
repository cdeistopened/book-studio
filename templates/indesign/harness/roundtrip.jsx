// roundtrip.jsx — open a generated IDML and immediately re-export it as IDML.
//
// The roundtrip is the cheapest structural test there is: whatever InDesign writes back
// is what it actually understood. Diff your generated package against the roundtrip
// output and every silently-dropped attribute shows up as a deletion.
//
// Also reports each page's side (left/right) and item count, which is how you catch a
// recto/verso flip before it reaches a printed proof.

var IDML_IN     = "/ABSOLUTE/PATH/TO/your-book.idml";
var IDML_OUT    = "/ABSOLUTE/PATH/TO/roundtrip.idml";
var REPORT_PATH = "/ABSOLUTE/PATH/TO/roundtrip-report.txt";

app.scriptPreferences.userInteractionLevel = UserInteractionLevels.NEVER_INTERACT;
var r = [];
try {
  var doc = app.open(new File(IDML_IN));
  var names = [];
  for (var i = 0; i < doc.pages.length; i++) {
    names.push(doc.pages[i].name +
               "(" + doc.pages[i].side.toString().replace("PageSideOptions.", "") +
               ", items:" + doc.pages[i].pageItems.length + ")");
  }
  r.push(names.join(" | "));
  doc.exportFile(ExportFormat.INDESIGN_MARKUP, new File(IDML_OUT), false);
  doc.close(SaveOptions.NO);
  r.push("exported");
} catch (e) { r.push("ERROR: " + e.message); }
var out = new File(REPORT_PATH);
out.encoding = "UTF-8"; out.open("w"); out.write(r.join("\n")); out.close();

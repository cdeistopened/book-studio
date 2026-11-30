// make-reference.jsx — have InDesign emit a small ground-truth IDML you can diff against.
//
// Why this exists: when a generated IDML opens wrong, the fastest way to find out what
// InDesign actually expects is to make InDesign write the same construct itself, unzip
// both, and compare the XML. This produces a 6x9 facing-pages doc with mirrored margins,
// a roman->arabic section break, a master with an auto page number, and a threaded chain.
//
// Run: osascript -e 'tell application "Adobe InDesign 2025" to do script (POSIX file "<abs>/make-reference.jsx") language javascript'

var IDML_OUT    = "/ABSOLUTE/PATH/TO/reference.idml";
var REPORT_PATH = "/ABSOLUTE/PATH/TO/reference-report.txt";

app.scriptPreferences.userInteractionLevel = UserInteractionLevels.NEVER_INTERACT;
var report = [];
try {
  var doc = app.documents.add();
  doc.documentPreferences.facingPages = true;
  doc.documentPreferences.pageWidth = "432pt";    // 6 in
  doc.documentPreferences.pageHeight = "648pt";   // 9 in
  doc.documentPreferences.pagesPerDocument = 6;
  doc.marginPreferences.top = "50.4pt";
  doc.marginPreferences.bottom = "54.72pt";
  doc.marginPreferences.left = "56.16pt";   // inside (gutter side)
  doc.marginPreferences.right = "41.76pt";  // outside

  // master page: folio frame carrying an auto page number on both pages
  var master = doc.masterSpreads[0];
  for (var p = 0; p < master.pages.length; p++) {
    var tf = master.pages[p].textFrames.add();
    tf.geometricBounds = ["600pt", "100pt", "615pt", "300pt"];
    tf.insertionPoints[0].contents = SpecialCharacters.AUTO_PAGE_NUMBER;
  }

  // sections: pages 1-2 roman, pages 3-6 arabic restarting at 1
  doc.sections[0].pageNumberStyle = PageNumberStyle.LOWER_ROMAN;
  var sec2 = doc.sections.add(doc.pages[2]);
  sec2.continueNumbering = false;
  sec2.pageNumberStart = 1;
  sec2.pageNumberStyle = PageNumberStyle.ARABIC;

  // threaded frames across pages 3..6
  var prev = null, first = null;
  for (var i = 2; i < 6; i++) {
    var fr = doc.pages[i].textFrames.add();
    fr.geometricBounds = ["50.4pt", "56.16pt", "593.28pt", "390.24pt"];
    if (prev) prev.nextTextFrame = fr;
    if (!first) first = fr;
    prev = fr;
  }
  first.parentStory.insertionPoints[0].contents = "Ground truth. ";

  var f = new File(IDML_OUT);
  doc.exportFile(ExportFormat.INDESIGN_MARKUP, f, false);
  report.push("EXPORTED " + f.fsName);
  doc.close(SaveOptions.NO);
} catch (e) {
  report.push("ERROR: " + e.message + (e.line ? " (line " + e.line + ")" : ""));
}
var out = new File(REPORT_PATH);
out.encoding = "UTF-8"; out.open("w"); out.write(report.join("\n")); out.close();

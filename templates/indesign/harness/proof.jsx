// proof.jsx — open a generated IDML headlessly, report structure, export a PDF proof.
//
// InDesign is used here as a VALIDATOR, not an authoring surface. Nothing is saved back.
//
// Set the three paths below, then run:
//   osascript -e 'tell application "Adobe InDesign 2025" to do script (POSIX file "<abs path>/proof.jsx") language javascript'
// Read the report at REPORT_PATH — it is the only channel out of the scripting host.

var IDML_PATH   = "/ABSOLUTE/PATH/TO/your-book.idml";
var PDF_PATH    = "/ABSOLUTE/PATH/TO/your-book-proof.pdf";
var REPORT_PATH = "/ABSOLUTE/PATH/TO/proof-report.txt";

app.scriptPreferences.userInteractionLevel = UserInteractionLevels.NEVER_INTERACT;
var report = [];
try {
  var doc = app.open(new File(IDML_PATH));
  report.push("OPENED pages=" + doc.pages.length + " spreads=" + doc.spreads.length);
  report.push("masters=" + doc.masterSpreads.length + " [" + (function () {
    var n = []; for (var i = 0; i < doc.masterSpreads.length; i++) n.push(doc.masterSpreads[i].name);
    return n.join(", ");
  })() + "]");
  report.push("pstyles=" + doc.paragraphStyles.length + " cstyles=" + doc.characterStyles.length);
  report.push("stories=" + doc.stories.length);

  // main chain: longest story by frame count; report threading + overset
  var maxFrames = 0, mainStory = null;
  for (var i = 0; i < doc.stories.length; i++) {
    var st = doc.stories[i];
    if (st.textContainers.length > maxFrames) { maxFrames = st.textContainers.length; mainStory = st; }
  }
  if (mainStory) {
    report.push("main story: frames=" + maxFrames +
                " words=" + mainStory.words.length +
                " footnotes=" + mainStory.footnotes.length +
                " overset=" + mainStory.overflows);
  }

  // per-chain fill — this is the number you rebuild against (see SKILL.md step 3)
  for (var si = 0; si < doc.stories.length; si++) {
    var stx = doc.stories[si];
    if (stx.textContainers.length > 1) {
      var filled = 0;
      for (var ci = 0; ci < stx.textContainers.length; ci++) {
        if (stx.textContainers[ci].characters.length > 0) filled++;
      }
      report.push("chain fill: frames=" + stx.textContainers.length + " filled=" + filled +
                  " overset=" + stx.overflows + " firstWords=[" +
                  stx.characters.itemByRange(0, Math.min(24, stx.characters.length - 1)).contents + "]");
    }
  }

  var secs = [];
  for (var s = 0; s < doc.sections.length; s++) {
    secs.push(doc.sections[s].pageStart.name + "/" + doc.sections[s].length);
  }
  report.push("sections=[" + secs.join(" | ") + "]");
  report.push("first pages: " + (function () {
    var n = []; for (var p = 0; p < 14 && p < doc.pages.length; p++) n.push(doc.pages[p].name);
    return n.join(",");
  })());

  // missing fonts — some font objects throw on property access, so guard each one
  var missing = [];
  for (var fo = 0; fo < doc.fonts.length; fo++) {
    try {
      var ft = doc.fonts[fo];
      if (ft.status !== FontStatus.INSTALLED) missing.push(ft.fontFamily + " " + ft.fontStyleName + " (" + ft.status.toString() + ")");
    } catch (fe) { missing.push("(unreadable font entry)"); }
  }
  report.push("uninstalled fonts: " + (missing.length ? missing.join("; ") : "none"));

  var pdf = new File(PDF_PATH);
  doc.exportFile(ExportFormat.PDF_TYPE, pdf, false);
  report.push("EXPORTED " + pdf.fsName);
  doc.close(SaveOptions.NO);
} catch (e) {
  report.push("ERROR: " + e.message + (e.line ? " (line " + e.line + ")" : ""));
}
var out = new File(REPORT_PATH);
out.encoding = "UTF-8"; out.open("w"); out.write(report.join("\n")); out.close();

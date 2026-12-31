// Adds a Copy button to each command block. Without JavaScript the commands can still be selected by hand.
(function () {
  "use strict";
  document.querySelectorAll("pre:not(.output)").forEach(function (pre) {
    var wrap = document.createElement("div");
    wrap.className = "code-wrap";
    pre.parentNode.insertBefore(wrap, pre);
    wrap.appendChild(pre);
    var button = document.createElement("button");
    button.type = "button";
    button.className = "copy-btn";
    button.textContent = "Copy";
    button.setAttribute("aria-live", "polite");
    wrap.appendChild(button);
    var timer;
    function show(label) {
      button.textContent = label;
      clearTimeout(timer);
      timer = setTimeout(function () { button.textContent = "Copy"; }, 2000);
    }
    // If the browser refuses clipboard access, select the text so it can be copied with the keyboard.
    function selectInstead() {
      window.getSelection().selectAllChildren(pre);
      show("Selected");
    }
    button.addEventListener("click", function () {
      if (!navigator.clipboard) { selectInstead(); return; }
      navigator.clipboard.writeText(pre.textContent.trim()).then(function () { show("Copied"); }, selectInstead);
    });
  });
})();

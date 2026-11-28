// Sorting in place and relative ages for the Blind Gaming Mod Tracker.
// The page is complete without this script. All orders are worked out when the page is built
// and stored as data-rank- attributes, so this script only moves the articles.
(function () {
  "use strict";

  var DAY = 24 * 60 * 60 * 1000;
  var LABELS = {
    commit: "last commit, newest first",
    release: "last release, newest first",
    name: "name, A to Z",
    game: "game, A to Z",
    docs: "documentation, most complete first"
  };

  function utcDay(date) {
    return Math.floor(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()) / DAY);
  }

  function relativeAge(isoDate, now) {
    var days = utcDay(now) - utcDay(new Date(isoDate));
    if (days <= 0) return "today";
    if (days === 1) return "yesterday";
    if (days < 14) return days + " days ago";
    if (days < 60) return Math.floor(days / 7) + " weeks ago";
    if (days < 730) return Math.floor(days / 30) + " months ago";
    return Math.floor(days / 365) + " years ago";
  }

  function statusText(order, count) {
    return "Sorted by " + LABELS[order] + ". " + count + (count === 1 ? " mod." : " mods.");
  }

  function rankName(order) {
    return "rank" + order.charAt(0).toUpperCase() + order.slice(1);
  }

  function start(document, window) {
    var fieldset = document.getElementById("sort-buttons");
    var list = document.getElementById("mod-list");
    var status = document.getElementById("sort-status");
    if (!fieldset || !list || !status) return;

    var now = new Date();
    var times = list.querySelectorAll("time[datetime]");
    for (var i = 0; i < times.length; i++) {
      var age = document.createTextNode(", " + relativeAge(times[i].getAttribute("datetime"), now));
      times[i].parentNode.insertBefore(age, times[i].nextSibling);
    }

    var buttons = Array.prototype.slice.call(fieldset.querySelectorAll("button[data-order]"));
    if (!buttons.length) return;
    var defaultOrder = buttons[0].getAttribute("data-order");

    function sortBy(order, announce) {
      var key = rankName(order);
      var articles = Array.prototype.slice.call(list.querySelectorAll(":scope > article"));
      articles.sort(function (a, b) { return Number(a.dataset[key]) - Number(b.dataset[key]); });
      articles.forEach(function (article) { list.appendChild(article); });
      buttons.forEach(function (button) {
        button.setAttribute("aria-pressed", button.getAttribute("data-order") === order ? "true" : "false");
      });
      if (!announce) return;
      var text = statusText(order, articles.length);
      // A screen reader may stay silent when a status message is set to the text it already holds.
      status.textContent = status.textContent === text ? text + " " : text;
      try {
        var address = window.location.pathname + (order === defaultOrder ? "" : "?sort=" + order) + window.location.hash;
        window.history.replaceState(null, "", address);
      } catch (error) {
        // Some browsers refuse to change the address of a page opened from a file.
      }
    }

    buttons.forEach(function (button) {
      button.addEventListener("click", function () { sortBy(button.getAttribute("data-order"), true); });
    });

    var asked = new URLSearchParams(window.location.search).get("sort");
    var known = buttons.some(function (button) { return button.getAttribute("data-order") === asked; });
    if (asked && known && asked !== defaultOrder) sortBy(asked, false);

    fieldset.hidden = false;
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { relativeAge: relativeAge, statusText: statusText };
  }
  if (typeof document !== "undefined") {
    start(document, window);
  }
})();

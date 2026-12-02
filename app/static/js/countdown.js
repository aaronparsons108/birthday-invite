// Ticks down to the party, then flips the card to "live" and later "over".
// Times come from Python as data attributes (local time, no offset), so the
// browser reads them in the guest's own timezone. CSS shows the right state.
(function () {
  var el = document.getElementById("countdown");
  if (!el) return;

  var start = new Date(el.dataset.start).getTime();
  var end = el.dataset.end ? new Date(el.dataset.end).getTime() : start + 6 * 3600 * 1000;
  if (isNaN(start)) return;

  var units = el.querySelectorAll("[data-unit]");
  var seconds = { days: 86400, hours: 3600, minutes: 60, seconds: 1 };
  var rollover = { days: Infinity, hours: 24, minutes: 60, seconds: 60 };

  function tick() {
    var now = Date.now();
    el.dataset.state = now >= end ? "over" : now >= start ? "live" : "upcoming";
    if (now >= start) return;

    var left = Math.floor((start - now) / 1000);
    units.forEach(function (span) {
      var unit = span.dataset.unit;
      span.textContent = String(Math.floor(left / seconds[unit]) % rollover[unit]).padStart(2, "0");
    });
  }

  tick();
  setInterval(tick, 1000);
})();

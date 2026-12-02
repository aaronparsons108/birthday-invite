// Ticks down to the party. The start time comes from Python via a data attribute.
(function () {
  var el = document.getElementById("countdown");
  if (!el) return;

  var target = new Date(el.dataset.start).getTime();
  if (isNaN(target)) return;

  var fields = {
    days: el.querySelector('[data-unit="days"]'),
    hours: el.querySelector('[data-unit="hours"]'),
    minutes: el.querySelector('[data-unit="minutes"]'),
    seconds: el.querySelector('[data-unit="seconds"]'),
  };

  function pad(n) {
    return String(n).padStart(2, "0");
  }

  function tick() {
    var left = target - Date.now();
    if (left <= 0) {
      el.classList.add("is-live");
      fields.days.textContent = "00";
      fields.hours.textContent = "00";
      fields.minutes.textContent = "00";
      fields.seconds.textContent = "00";
      clearInterval(timer);
      return;
    }
    var s = Math.floor(left / 1000);
    fields.days.textContent = pad(Math.floor(s / 86400));
    fields.hours.textContent = pad(Math.floor(s / 3600) % 24);
    fields.minutes.textContent = pad(Math.floor(s / 60) % 60);
    fields.seconds.textContent = pad(s % 60);
  }

  tick();
  var timer = setInterval(tick, 1000);
})();

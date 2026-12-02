// The "how many of your guests are playing" question only makes sense once
// someone says they're bringing people. Server re-validates either way.
(function () {
  var guests = document.querySelector('input[name="guests"]');
  var field = document.getElementById("guest-gifts-field");
  if (!guests || !field) return;

  var count = field.querySelector('input[name="guest_gifts"]');

  function sync() {
    var n = parseInt(guests.value, 10);
    if (isNaN(n) || n < 1) {
      field.hidden = true;
      count.value = "0";
      return;
    }
    field.hidden = false;
    count.max = String(n);
    if (parseInt(count.value, 10) > n) count.value = String(n);
  }

  guests.addEventListener("input", sync);
  guests.addEventListener("change", sync);
  sync();
})();

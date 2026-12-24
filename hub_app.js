(function() {
  function pad(n) { return String(n).padStart(2, '0'); }
  function updateParisClock() {
    const now = new Date();
    const utcMs = now.getTime() + now.getTimezoneOffset() * 60000;
    const paris = new Date(utcMs + 3600000); // GMT+1 fixe (Paris hiver)
    const hh = paris.getHours(), mm = paris.getMinutes(), ss = paris.getSeconds();
    const timeStr = `${pad(hh)}:${pad(mm)}:${pad(ss)} GMT+1`;
    const clockEl = document.getElementById('parisClock');
    if (clockEl) clockEl.textContent = timeStr;

    const mins = hh * 60 + mm;
    let session = 'Pause Rollover / Hors session';
    let badgeClass = 'warn';
    if (mins >= 90 && mins < 780) { // 01:30 - 13:00
      session = 'Session Overnight / Matin (Duo S15 + S20)';
      badgeClass = 'ro';
    } else if (mins >= 780 && mins < 1320) { // 13:00 - 22:00
      session = 'Session US / NY (QUANT & News Guard)';
      badgeClass = 'tz';
    }
    const sEl = document.getElementById('activeSession');
    if (sEl) { sEl.textContent = session; sEl.className = 'badge ' + badgeClass; }
  }
  updateParisClock();
  setInterval(updateParisClock, 1000);
})();

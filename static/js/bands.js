/* Muzikos grupės: mini grotuvas (vienas visam puslapiui) */
(function () {
  const bar = () => document.getElementById("player-bar");
  const player = () => document.getElementById("player");

  document.addEventListener("click", (e) => {
    const playBtn = e.target.closest?.("[data-play]");
    if (playBtn) {
      const audio = player();
      if (!audio) return;
      const src = new URL(playBtn.dataset.play, location.href).href;
      if (audio.src !== src) audio.src = src;
      document.getElementById("player-title").textContent = playBtn.dataset.title || "";
      bar().classList.remove("d-none");
      document.body.classList.add("has-player");
      audio.play();
      return;
    }
    if (e.target.closest?.("[data-player-close]")) {
      player()?.pause();
      bar()?.classList.add("d-none");
      document.body.classList.remove("has-player");
    }
  });
})();

/* Dainos forma: trukmės nuskaitymas iš garso failo (naršyklės <audio> metaduomenys) */
(function () {
  const mmss = (sec) => {
    sec = Math.round(sec);
    const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
    const pad = (n) => String(n).padStart(2, "0");
    return h ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`;
  };

  function readDuration(src) {
    return new Promise((resolve, reject) => {
      const audio = new Audio();
      audio.preload = "metadata";
      audio.onloadedmetadata = () => {
        if (isFinite(audio.duration) && audio.duration > 0) resolve(audio.duration);
        else reject(new Error("no duration"));
        audio.removeAttribute("src");
      };
      audio.onerror = () => reject(new Error("load error"));
      audio.src = src;
    });
  }

  async function fill(btn, { silent = false } = {}) {
    const target = document.getElementById(btn.dataset.target);
    const fileInput = document.getElementById(btn.dataset.fileInput);
    const info = document.getElementById("duration-info");
    const file = fileInput?.files?.[0];

    let src = null, objectUrl = null;
    if (file) src = objectUrl = URL.createObjectURL(file); // naujai pasirinktas failas
    else if (btn.dataset.currentUrl) src = btn.dataset.currentUrl; // jau prisegtas
    if (!src) {
      if (!silent && info) info.textContent = "Pirma pasirinkite garso failą.";
      return;
    }

    btn.disabled = true;
    if (info) info.textContent = "Skaitoma…";
    try {
      const seconds = await readDuration(src);
      target.value = mmss(seconds);
      target.classList.remove("is-invalid");
      if (info) info.textContent = "Trukmė paimta iš failo.";
    } catch (e) {
      if (info) info.textContent = "Nepavyko nuskaityti trukmės (naršyklė nepalaiko šio formato?).";
    } finally {
      btn.disabled = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    }
  }

  document.addEventListener("click", (e) => {
    const btn = e.target.closest?.("[data-duration-from-audio]");
    if (btn) fill(btn);
  });

  // Pasirinkus naują failą, kai trukmė dar neįvesta – užpildom automatiškai
  document.addEventListener("change", (e) => {
    const input = e.target;
    if (input.type !== "file") return;
    const btn = document.querySelector(`[data-duration-from-audio][data-file-input="${input.id}"]`);
    if (!btn) return;
    const target = document.getElementById(btn.dataset.target);
    if (target && !target.value.trim()) fill(btn, { silent: true });
  });
})();

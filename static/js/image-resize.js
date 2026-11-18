/*
 * Nuotraukų mažinimas naršyklėje prieš įkeliant (be papildomų bibliotekų).
 * <input type="file" data-resize data-thumb="id" data-preview="id" data-info="id">
 *  - pagrindinė nuotrauka: ilgiausia kraštinė ≤ 1600 px (aiškiai matosi ir dideliame ekrane)
 *  - miniatiūra sąrašui: ≤ 480 px
 *  - formatas WebP (jei naršyklė moka), kitaip JPEG; kokybė 0.82
 */
(function () {
  const MAX_SIDE = 1600;
  const THUMB_SIDE = 480;
  const QUALITY = 0.82;

  const canvasProbe = document.createElement("canvas");
  canvasProbe.width = canvasProbe.height = 1;
  const TYPE = canvasProbe.toDataURL("image/webp").startsWith("data:image/webp")
    ? "image/webp"
    : "image/jpeg";
  const EXT = TYPE === "image/webp" ? ".webp" : ".jpg";

  const fmt = (b) => (b > 1048576 ? (b / 1048576).toFixed(1) + " MB" : Math.round(b / 1024) + " KB");

  async function loadImage(file) {
    if (window.createImageBitmap) {
      try {
        return await createImageBitmap(file, { imageOrientation: "from-image" });
      } catch (e) { /* bandome per <img> */ }
    }
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = reject;
      img.src = URL.createObjectURL(file);
    });
  }

  function encode(img, maxSide) {
    const w = img.width, h = img.height;
    const scale = Math.min(1, maxSide / Math.max(w, h));
    const c = document.createElement("canvas");
    c.width = Math.round(w * scale);
    c.height = Math.round(h * scale);
    const ctx = c.getContext("2d");
    if (TYPE === "image/jpeg") { // JPEG neturi permatomumo – baltas fonas
      ctx.fillStyle = "#fff";
      ctx.fillRect(0, 0, c.width, c.height);
    }
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(img, 0, 0, c.width, c.height);
    return new Promise((resolve) =>
      c.toBlob((blob) => resolve({ blob, width: c.width, height: c.height }), TYPE, QUALITY)
    );
  }

  function setFile(input, file) {
    const dt = new DataTransfer();
    dt.items.add(file);
    input.files = dt.files; // programinis priskyrimas „change“ neiššaukia
  }

  document.addEventListener("change", async (e) => {
    const input = e.target;
    if (!input.matches?.("input[type=file][data-resize]")) return;

    const file = input.files[0];
    const thumbInput = document.getElementById(input.dataset.thumb);
    const preview = document.getElementById(input.dataset.preview);
    const info = document.getElementById(input.dataset.info);
    const submit = input.form?.querySelector("[type=submit]");

    if (thumbInput) thumbInput.value = "";
    if (!file || !file.type.startsWith("image/")) return;

    if (submit) submit.disabled = true;
    if (info) info.textContent = "Mažinama…";
    let img;
    try {
      img = await loadImage(file);
      const main = await encode(img, MAX_SIDE);
      const thumb = await encode(img, THUMB_SIDE);
      const base = file.name.replace(/\.[^.]+$/, "") || "nuotrauka";

      // jei originalas jau mažas ir lengvesnis – paliekam jį
      const keepOriginal =
        /image\/(jpeg|png|webp)/.test(file.type) &&
        Math.max(img.width, img.height) <= MAX_SIDE &&
        file.size <= main.blob.size;
      const mainFile = keepOriginal ? file : new File([main.blob], base + EXT, { type: TYPE });

      setFile(input, mainFile);
      if (thumbInput) setFile(thumbInput, new File([thumb.blob], base + "_thumb" + EXT, { type: TYPE }));

      if (preview) {
        preview.src = URL.createObjectURL(mainFile);
        preview.classList.remove("d-none");
      }
      if (info) {
        info.textContent = keepOriginal
          ? `Nuotrauka jau optimali: ${img.width}×${img.height}, ${fmt(file.size)}`
          : `Sumažinta: ${img.width}×${img.height}, ${fmt(file.size)} → ${main.width}×${main.height}, ${fmt(mainFile.size)}`;
      }
    } catch (err) {
      if (info) info.textContent = "Nepavyko sumažinti – bus įkelta originali nuotrauka.";
    } finally {
      img?.close?.();
      if (submit) submit.disabled = false;
    }
  });
})();

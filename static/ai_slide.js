(() => {
  const root = document.getElementById("ai-slide-maker");
  if (!root) return;

  const $ = (id) => document.getElementById(id);
  const themes = JSON.parse(root.dataset.themes || "{}");
  const types = JSON.parse(root.dataset.types || "[]");
  const icons = {
    Education: "📚",
    "Business Pitch": "💼",
    "Project Report": "📋",
    "Marketing Plan": "📣",
    Research: "🔬",
    "Product Launch": "🚀",
    Portfolio: "🎨",
  };
  const themeOrder = ["Midnight", "Ivory", "Emerald", "Royal", "Sky"];
  let selectedType = "Education";
  let selectedTheme = "Midnight";
  let selectedLanguage = "Auto";
  let deck = null;
  let deckId = null;
  let activeSlide = 0;
  let presenterSlide = 0;
  let saveTimer = null;
  let recognition = null;
  let slideObserver = null;

  const setStatus = (message, isError = false) => {
    $("ai-status").textContent = message;
    $("ai-status").dataset.error = isError ? "true" : "false";
  };

  const requestJSON = async (url, options = {}) => {
    const response = await fetch(url, {
      cache: "no-store",
      credentials: "same-origin",
      ...options,
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    });
    const contentType = response.headers.get("Content-Type") || "";
    if (!contentType.includes("application/json")) {
      if (response.redirected) window.location.assign("/login");
      throw new Error("The server returned an unexpected response. Please sign in again and retry.");
    }
    const data = await response.json();
    if (response.status === 401) {
      window.location.assign("/login");
      throw new Error("Please sign in again.");
    }
    if (!response.ok) throw new Error(data.error || `Request failed (${response.status}).`);
    return data;
  };

  const makeCard = (name, active, icon, onClick) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `ai-option ${active ? "is-active" : ""}`;
    button.setAttribute("aria-pressed", active ? "true" : "false");
    if (icon) {
      button.classList.add("ai-type-option");
      const emoji = document.createElement("span");
      emoji.className = "ai-type-icon";
      emoji.textContent = icon;
      button.append(emoji);
    } else {
      button.classList.add("ai-theme-option");
    }
    const label = document.createElement("span");
    label.textContent = name;
    button.append(label);
    button.addEventListener("click", onClick);
    return button;
  };

  const drawTypes = () => {
    const box = $("ai-types");
    box.replaceChildren();
    types.forEach((name) => {
      const button = makeCard(name, selectedType === name, icons[name] || "✨", () => {
        selectedType = name;
        drawTypes();
      });
      box.append(button);
    });
  };

  const drawThemes = () => {
    const box = $("ai-themes");
    box.replaceChildren();
    themeOrder.filter((name) => themes[name]).forEach((name) => {
      const colors = themes[name];
      const button = makeCard(name, selectedTheme === name, null, () => {
        selectedTheme = name;
        drawThemes();
        if (deck) {
          renderDeck();
          scheduleSave();
        }
      });
      const swatch = document.createElement("span");
      swatch.className = "ai-theme-swatch";
      swatch.style.setProperty("--sw1", `#${colors[0]}`);
      swatch.style.setProperty("--sw2", `#${colors[1]}`);
      swatch.style.setProperty("--sw3", `#${colors[3]}`);
      for (let i = 0; i < 3; i += 1) swatch.append(document.createElement("i"));
      button.prepend(swatch);
      box.append(button);
    });
  };

  const setLanguage = (language) => {
    selectedLanguage = language;
    $("ai-language").querySelectorAll("button").forEach((button) => {
      const active = button.dataset.value === language;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-pressed", active ? "true" : "false");
    });
  };
  $("ai-language").addEventListener("click", (event) => {
    const button = event.target.closest("button[data-value]");
    if (button) setLanguage(button.dataset.value);
  });
  $("ai-count").addEventListener("input", () => {
    $("ai-count-value").textContent = $("ai-count").value;
  });
  $("ai-prompts").addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (button) $("ai-topic").value = button.textContent;
  });

  const speechAvailable = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!speechAvailable) {
    $("ai-mic").disabled = true;
    $("ai-mic-note").textContent = "Voice input is not supported in this browser.";
  } else {
    $("ai-mic").addEventListener("click", () => {
      if (recognition) {
        recognition.stop();
        return;
      }
      recognition = new speechAvailable();
      recognition.lang = selectedLanguage === "Bangla" ? "bn-BD" : "en-US";
      recognition.continuous = false;
      recognition.interimResults = true;
      const baseText = $("ai-topic").value.trim();
      let finalText = "";
      $("ai-mic-note").textContent = `Listening in ${recognition.lang === "bn-BD" ? "বাংলা" : "English"}…`;
      $("ai-mic").classList.add("is-listening");
      recognition.onresult = (event) => {
        let interim = "";
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const text = event.results[i][0].transcript;
          if (event.results[i].isFinal) finalText += text;
          else interim += text;
        }
        $("ai-topic").value = `${baseText}${baseText && (finalText || interim) ? " " : ""}${finalText}${interim ? `${finalText ? " " : ""}${interim}` : ""}`;
      };
      recognition.onerror = (event) => {
        $("ai-mic-note").textContent = event.error === "not-allowed"
          ? "Microphone permission was denied."
          : `Voice input failed: ${event.error}.`;
      };
      recognition.onend = () => {
        recognition = null;
        $("ai-mic").classList.remove("is-listening");
        if (!$("ai-mic-note").textContent.startsWith("Voice input failed")
          && !$("ai-mic-note").textContent.startsWith("Microphone permission")) {
          $("ai-mic-note").textContent = "";
        }
      };
      recognition.start();
    });
  }

  const slideRecords = () => [
    { title: deck.title, subtitle: deck.subtitle, emoji: deck.emoji, image: deck.image, bullets: [], cover: true },
    ...deck.slides.map((slide) => ({ ...slide, cover: false })),
  ];

  const createEditable = (tag, className, value, field, slideIndex, bulletIndex) => {
    const element = document.createElement(tag);
    element.className = className;
    element.textContent = value || "";
    element.contentEditable = "true";
    element.spellcheck = true;
    element.dataset.editField = field;
    if (slideIndex !== undefined) element.dataset.slideIndex = String(slideIndex);
    if (bulletIndex !== undefined) element.dataset.bulletIndex = String(bulletIndex);
    element.addEventListener("blur", () => {
      const text = element.textContent.trim().slice(0, 800);
      const index = Number(element.dataset.slideIndex);
      if (element.dataset.editField === "title") {
        if (index === 0) deck.title = text;
        else deck.slides[index - 1].title = text;
      } else if (element.dataset.editField === "subtitle") {
        if (index === 0) deck.subtitle = text;
        else deck.slides[index - 1].subtitle = text;
      } else if (element.dataset.editField === "bullet") {
        deck.slides[index - 1].bullets[Number(element.dataset.bulletIndex)] = text;
      }
      drawThumbnails();
      scheduleSave();
    });
    element.setAttribute("aria-label", `Edit slide ${slideIndex + 1} ${field}`);
    return element;
  };

  const makeStage = (record, index, compact = false) => {
    const colors = themes[selectedTheme] || themes.Midnight;
    const stage = document.createElement("article");
    stage.className = `ai-slide-stage ${record.cover ? "is-cover" : ""}`;
    stage.dataset.slideIndex = String(index);
    stage.style.setProperty("--slide1", `#${colors[0]}`);
    stage.style.setProperty("--slide2", `#${colors[1]}`);
    stage.style.setProperty("--slide-card", `#${colors[2]}`);
    stage.style.setProperty("--slide-accent", `#${colors[3]}`);
    stage.style.setProperty("--slide-text", `#${colors[4]}`);

    const copy = document.createElement("div");
    copy.className = "ai-slide-copy";
    const icon = document.createElement("span");
    icon.className = "ai-slide-icon";
    icon.textContent = record.emoji || "✨";
    copy.append(icon);
    copy.append(createEditable("h3", "ai-slide-title", record.title, "title", index));
    if (record.subtitle) {
      copy.append(createEditable("p", "ai-slide-subtitle", record.subtitle, "subtitle", index));
    }
    if (!record.cover && Array.isArray(record.bullets) && record.bullets.length) {
      const list = document.createElement("ul");
      list.className = "ai-slide-bullets";
      record.bullets.slice(0, 7).forEach((bullet, bulletIndex) => {
        list.append(createEditable("li", "", bullet, "bullet", index, bulletIndex));
      });
      copy.append(list);
    }
    stage.append(copy);

    const visual = document.createElement("div");
    if (deck.pics) {
      const image = document.createElement("img");
      image.className = "ai-slide-image";
      image.alt = `Illustration for ${record.image || deck.title}`;
      image.loading = compact ? "lazy" : "eager";
      const query = record.image || deck.image || deck.title;
      image.src = `/api/ai-slide/photo?q=${encodeURIComponent(query)}&t=${encodeURIComponent(deck.title)}&theme=${encodeURIComponent(selectedTheme)}`;
      image.onerror = () => {
        image.removeAttribute("src");
        image.alt = "Decorative slide illustration";
      };
      visual.append(image);
    } else {
      visual.className = "ai-slide-image";
      visual.setAttribute("aria-hidden", "true");
      visual.style.display = "grid";
      visual.style.placeItems = "center";
      visual.style.color = `#${colors[3]}`;
      visual.style.fontSize = "clamp(20px,5vw,60px)";
      visual.textContent = record.emoji || "✦";
    }
    stage.append(visual);
    if (compact) stage.querySelectorAll('[contenteditable="true"]').forEach((el) => { el.contentEditable = "false"; });
    return stage;
  };

  const drawThumbnails = () => {
    if (!deck) return;
    const box = $("ai-thumbnails");
    box.replaceChildren();
    const colors = themes[selectedTheme] || themes.Midnight;
    slideRecords().forEach((record, index) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = `ai-thumb ${index === activeSlide ? "is-active" : ""}`;
      button.style.setProperty("--thumb1", `#${colors[0]}`);
      button.style.setProperty("--thumb2", `#${colors[1]}`);
      const small = document.createElement("small");
      small.textContent = `Slide ${index + 1}`;
      const title = document.createElement("strong");
      title.textContent = record.title;
      button.append(small, title);
      button.addEventListener("click", () => scrollToSlide(index));
      box.append(button);
    });
    $("ai-slide-count").textContent = `${slideRecords().length} slides · ${selectedTheme}`;
  };

  const updateActiveSlide = (index) => {
    activeSlide = Math.max(0, Math.min(index, slideRecords().length - 1));
    $("ai-thumbnails").querySelectorAll(".ai-thumb").forEach((button, i) => {
      button.classList.toggle("is-active", i === activeSlide);
    });
  };

  const scrollToSlide = (index) => {
    const target = document.getElementById(`ai-slide-${index}`);
    if (!target) return;
    updateActiveSlide(index);
    target.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const renderDeck = () => {
    if (!deck) return;
    $("ai-preview").hidden = false;
    const list = $("ai-slide-list");
    list.replaceChildren();
    slideRecords().forEach((record, index) => {
      const wrapper = document.createElement("div");
      wrapper.id = `ai-slide-${index}`;
      wrapper.className = "ai-slide-wrap";
      const meta = document.createElement("div");
      meta.className = "ai-slide-meta";
      const label = document.createElement("span");
      label.textContent = `Slide ${index + 1}`;
      const note = document.createElement("span");
      note.textContent = "Click text to edit";
      meta.append(label, note);
      wrapper.append(meta, makeStage(record, index));
      list.append(wrapper);
    });
    drawThumbnails();
    $("ai-prev").disabled = activeSlide <= 0;
    $("ai-next").disabled = activeSlide >= slideRecords().length - 1;
    if (slideObserver) {
      document.querySelectorAll("#ai-slide-list .ai-slide-wrap").forEach((element) => slideObserver.observe(element));
    }
  };

  const scheduleSave = () => {
    if (!deck) return;
    window.clearTimeout(saveTimer);
    saveTimer = window.setTimeout(() => {
      saveDeck().catch((error) => setStatus(error.message, true));
    }, 650);
  };

  const saveDeck = async () => {
    if (!deck) return;
    const result = await requestJSON("/api/ai-slide/history", {
      method: "POST",
      body: JSON.stringify({ id: deckId, deck, theme: selectedTheme }),
    });
    deckId = result.id;
  };

  const makeDeck = async () => {
    const topic = $("ai-topic").value.trim();
    if (!topic) {
      setStatus("Describe a topic before creating slides.", true);
      $("ai-topic").focus();
      return;
    }
    const button = $("ai-create");
    button.disabled = true;
    setStatus("Creating your presentation…");
    try {
      const data = await requestJSON("/api/ai-slide/generate", {
        method: "POST",
        body: JSON.stringify({
          presentation_type: selectedType,
          theme: selectedTheme,
          language: selectedLanguage,
          tone: $("ai-tone").value,
          audience: $("ai-audience").value,
          detail: $("ai-detail").value,
          num_slides: Number($("ai-count").value),
          include_pictures: $("ai-pictures").checked,
          topic,
        }),
      });
      if (!Array.isArray(data.slides) || data.slides.length < 2) {
        throw new Error("The slide service returned incomplete presentation data.");
      }
      deck = {
        title: data.title,
        subtitle: data.subtitle,
        emoji: data.emoji || "✨",
        image: data.image_query || topic,
        notes: data.speaker_notes || "",
        lang: data.language || "English",
        pics: data.include_pictures !== false,
        presentation_type: selectedType,
        slides: data.slides.map((slide) => ({
          title: slide.title,
          subtitle: slide.subtitle || "",
          emoji: slide.emoji || "✨",
          bullets: Array.isArray(slide.bullets) ? slide.bullets : [],
          image: slide.image_query || data.image_query || topic,
          notes: slide.speaker_notes || "",
        })),
      };
      deckId = null;
      activeSlide = 0;
      renderDeck();
      await saveDeck();
      setStatus(`${data.source === "built-in" ? "Created with the built-in generator" : "Slides created"} · ${slideRecords().length} slides.`);
    } catch (error) {
      setStatus(error.message || "Could not create the presentation.", true);
    } finally {
      button.disabled = false;
    }
  };
  $("ai-create").addEventListener("click", makeDeck);

  const loadHistory = async () => {
    const box = $("ai-history-list");
    box.replaceChildren();
    try {
      const data = await requestJSON("/api/ai-slide/history", { method: "GET", headers: {} });
      if (!data.items.length) {
        const empty = document.createElement("p");
        empty.className = "ai-caption";
        empty.textContent = "No saved presentations yet.";
        box.append(empty);
        return;
      }
      data.items.forEach((item) => {
        const row = document.createElement("div");
        row.className = "ai-history-row";
        const details = document.createElement("div");
        const title = document.createElement("strong");
        title.textContent = item.title || "Untitled presentation";
        const small = document.createElement("small");
        small.textContent = `${item.slides} slides · ${new Date(item.updated * 1000).toLocaleString()}`;
        details.append(title, small);
        const open = document.createElement("button");
        open.type = "button";
        open.textContent = "Open";
        open.addEventListener("click", () => openHistory(item.id));
        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "ai-delete-history";
        remove.textContent = "Delete";
        remove.addEventListener("click", () => deleteHistory(item.id));
        row.append(details, open, remove);
        box.append(row);
      });
    } catch (error) {
      const message = document.createElement("p");
      message.className = "ai-caption";
      message.textContent = error.message;
      box.append(message);
    }
  };

  const openHistory = async (id) => {
    try {
      const data = await requestJSON(`/api/ai-slide/history/${encodeURIComponent(id)}`, { method: "GET", headers: {} });
      deck = data.deck;
      deckId = data.id;
      selectedTheme = data.theme;
      drawThemes();
      activeSlide = 0;
      renderDeck();
      $("ai-history-dialog").close();
      setStatus("Presentation opened from your history.");
    } catch (error) {
      setStatus(error.message, true);
    }
  };

  const deleteHistory = async (id) => {
    try {
      await requestJSON("/api/ai-slide/history/delete", { method: "POST", body: JSON.stringify({ id }) });
      await loadHistory();
    } catch (error) {
      setStatus(error.message, true);
    }
  };
  $("ai-history-open").addEventListener("click", async () => {
    await loadHistory();
    $("ai-history-dialog").showModal();
  });
  $("ai-history-close").addEventListener("click", () => $("ai-history-dialog").close());

  const postDownload = async (url, body, filename) => {
    const response = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      cache: "no-store",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (response.status === 401) {
      window.location.assign("/login");
      throw new Error("Please sign in again.");
    }
    if (response.redirected) {
      window.location.assign("/login");
      throw new Error("Please sign in again.");
    }
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.error || `Export failed (${response.status}).`);
    }
    const blob = await response.blob();
    const urlObject = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = urlObject;
    anchor.download = filename;
    anchor.click();
    URL.revokeObjectURL(urlObject);
  };

  const runExport = async (button, label, job) => {
    if (!deck) return;
    button.disabled = true;
    setStatus(`Preparing ${label}…`);
    try {
      await job();
      setStatus(`${label} downloaded.`);
    } catch (error) {
      setStatus(error.message || `${label} export failed.`, true);
    } finally {
      button.disabled = false;
    }
  };
  $("ai-export-pptx").addEventListener("click", (event) => runExport(event.currentTarget, "PowerPoint", () =>
    postDownload("/api/ai-slide/export/pptx", { deck, theme: selectedTheme }, "presentation.pptx")));
  $("ai-export-xlsx").addEventListener("click", (event) => runExport(event.currentTarget, "Excel", () =>
    postDownload("/api/ai-slide/export/xlsx", { deck, theme: selectedTheme }, "presentation.xlsx")));

  $("ai-export-pdf").addEventListener("click", (event) => runExport(event.currentTarget, "PDF", async () => {
    if (!window.html2canvas) throw new Error("The PDF renderer could not be loaded. Please reload and try again.");
    const records = slideRecords();
    const images = [];
    for (let index = 0; index < records.length; index += 1) {
      const stage = document.querySelector(`#ai-slide-${index} .ai-slide-stage`);
      if (!stage) throw new Error(`Slide ${index + 1} is not ready to export.`);
      await Promise.all([...stage.querySelectorAll("img")].map((image) => image.decode().catch(() => undefined)));
      const canvas = await window.html2canvas(stage, { backgroundColor: null, scale: 1.25, useCORS: true });
      images.push(canvas.toDataURL("image/jpeg", 0.9));
    }
    await postDownload("/api/ai-slide/export/pdf", { images }, "presentation.pdf");
  }));

  const showPresenterSlide = () => {
    const records = slideRecords();
    presenterSlide = Math.max(0, Math.min(presenterSlide, records.length - 1));
    const stage = makeStage(records[presenterSlide], presenterSlide, true);
    $("ai-presenter-stage").replaceChildren(stage);
    $("ai-present-count").textContent = `Slide ${presenterSlide + 1} of ${records.length}`;
    $("ai-present-prev").disabled = presenterSlide === 0;
    $("ai-present-next").disabled = presenterSlide === records.length - 1;
  };
  const changePresenterSlide = (step) => {
    presenterSlide += step;
    showPresenterSlide();
  };
  $("ai-present").addEventListener("click", () => {
    if (!deck) return;
    presenterSlide = activeSlide;
    showPresenterSlide();
    $("ai-presenter").hidden = false;
  });
  $("ai-present-prev").addEventListener("click", () => changePresenterSlide(-1));
  $("ai-present-next").addEventListener("click", () => changePresenterSlide(1));
  $("ai-present-close").addEventListener("click", () => { $("ai-presenter").hidden = true; });
  document.addEventListener("keydown", (event) => {
    if ($("ai-presenter").hidden) return;
    if (event.key === "Escape") $("ai-presenter").hidden = true;
    if (event.key === "ArrowLeft") changePresenterSlide(-1);
    if (event.key === "ArrowRight") changePresenterSlide(1);
  });

  $("ai-prev").addEventListener("click", () => scrollToSlide(activeSlide - 1));
  $("ai-next").addEventListener("click", () => scrollToSlide(activeSlide + 1));
  if ("IntersectionObserver" in window) {
    slideObserver = new IntersectionObserver((entries) => {
      const visible = entries.filter((entry) => entry.isIntersecting)
        .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
      if (visible) {
        updateActiveSlide(Number(visible.target.id.replace("ai-slide-", "")));
        $("ai-prev").disabled = activeSlide <= 0;
        $("ai-next").disabled = activeSlide >= slideRecords().length - 1;
      }
    }, { threshold: [0.35, 0.6] });
  }

  drawTypes();
  drawThemes();
})();

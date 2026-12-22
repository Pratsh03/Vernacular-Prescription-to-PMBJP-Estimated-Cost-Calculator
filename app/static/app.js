/* PMBJP estimated-cost calculator — vanilla JS, no build step. */
(() => {
  "use strict";

  const $ = (selector, root = document) => root.querySelector(selector);

  const state = {
    items: [],
    result: null,
    lang: "en",
    audio: null,
    audioUrl: null,
    evaluationId: null,
    privateTotal: null,
    autoSavings: null,
    previewTimer: null,
    calcIndexes: [],
    acTimer: null,
    acResults: [],
    acIndex: -1,
    acInputEl: null,
    acRowIndex: -1,
    costChart: null,
    voiceGender: "female",
    ttsRequestId: 0,
    ttsAbort: null,
    ttsCache: new Map(),
    ttsPrefetch: new Map(),
    previewRows: [],
    leafletMap: null,
    leafletLayer: null,
    user: null,
    googleConfigured: false,
    firebaseConfig: null,
    firebaseAuth: null,
    fbRecaptcha: null,
    fbConfirmation: null,
    isRegisterMode: false,
  };

  const UI_TRANSLATIONS = {
    en: {
      eyebrow: "Jan Aushadhi Seva · PMBJP Price & Store Finder",
      hero_title: "Jan Aushadhi Medicine Cost Calculator",
      hero_lede: "Check official Jan Aushadhi (PMBJP) generic medicine prices, estimate your savings, listen in English, हिंदी, and ಕನ್ನಡ, and find the nearest store.",
      step1_short: "Input",
      step1_sub: "Photo or text",
      step2_short: "Verify",
      step2_sub: "Match & quantity",
      step3_short: "Savings & Slip",
      step3_sub: "Compare & print",
      step1_title: "Add your prescription",
      step1_desc: "Upload a prescription photo, paste your medicine list, or try a common prescription below.",
      quick_rx: "Quick Prescriptions:",
      scan_title: "Scan printed prescription",
      scan_note: "JPG or PNG up to 8 MB. Read in memory and discarded immediately.",
      choose_photo: "Choose photo / take picture",
      paste_title: "Type or paste medicines",
      paste_note: "Enter one medicine per line, or start with a blank row.",
      extract_btn: "Extract medicines",
      blank_row_btn: "Add blank row",
      step2_title: "Verify items before pricing",
      step2_desc: "Select strength (mg), adjust quantities, check substitutes, and confirm any fuzzy suggestions before calculating.",
      col_med: "Medicine name (brand or generic)",
      col_strength: "Strength (mg)",
      col_qty: "Qty (units)",
      col_match: "PMBJP match check",
      add_row_btn: "Add another row",
      accept_all_btn: "Accept suggested typo fixes",
      calc_btn: "Confirm & Calculate Savings",
      reset_btn: "Start over",
      step3_title: "Savings comparison & transparent breakdown",
      readout_title: "Vernacular readout & counter slip",
      readout_sub: "Switch language, listen to the cost summary, or print a counter slip for the pharmacy.",
      speak_btn: "Read Out Loud",
      stop_btn: "Stop",
      slip_btn: "Print Counter Slip",
    },
    hi: {
      eyebrow: "जन औषधि सेवा · PMBJP मूल्य और स्टोर खोजक",
      hero_title: "जन औषधि दवाई खर्च कैलकुलेटर",
      hero_lede: "आधिकारिक जन औषधि (PMBJP) जेनेरिक दवाइयों की कीमत जांचें, बचत का अनुमान लगाएं, English, हिंदी या ಕನ್ನಡ में सुनें और नज़दीकी स्टोर खोजें।",
      step1_short: "इनपुट",
      step1_sub: "फ़ोटो या टेक्स्ट",
      step2_short: "जांचें",
      step2_sub: "मिलान और मात्रा",
      step3_short: "बचत और पर्ची",
      step3_sub: "तुलना और प्रिंट",
      step1_title: "अपना प्रिस्क्रिप्शन जोड़ें",
      step1_desc: "प्रिस्क्रिप्शन की फ़ोटो अपलोड करें, दवाइयों की लिस्ट पेस्ट करें, या नीचे दिए गए सामान्य नुस्खे चुनें।",
      quick_rx: "त्वरित नुस्खे:",
      scan_title: "प्रिस्क्रिप्शन फ़ोटो स्कैन करें",
      scan_note: "JPG या PNG (8 MB तक)। फ़ोटो कहीं सेव नहीं होती।",
      choose_photo: "फ़ोटो चुनें / कैमरा खोलें",
      paste_title: "दवाइयाँ टाइप या पेस्ट करें",
      paste_note: "हर लाइन में एक दवाई लिखें, या खाली पंक्ति से शुरू करें।",
      extract_btn: "दवाइयाँ निकालें",
      blank_row_btn: "खाली पंक्ति जोड़ें",
      step2_title: "कीमत से पहले दवाइयाँ जांचें",
      step2_desc: "मात्रा (mg) चुनें, टैबलेट संख्या बदलें, विकल्प (substitute) देखें और गणना से पहले पुष्टि करें।",
      col_med: "दवाई का नाम (ब्रांड या जेनेरिक)",
      col_strength: "ताकत (mg)",
      col_qty: "मात्रा",
      col_match: "PMBJP मिलान जांच",
      add_row_btn: "एक और पंक्ति जोड़ें",
      accept_all_btn: "सुझाए गए सुधार स्वीकार करें",
      calc_btn: "पुष्टि करें और बचत निकालें",
      reset_btn: "फिर से शुरू करें",
      step3_title: "बचत तुलना और पूरा विवरण",
      readout_title: "आवाज़ में सारांश और काउंटर स्लिप",
      readout_sub: "भाषा बदलें, खर्च का सारांश सुनें, या फ़ार्मेसी के लिए पर्ची प्रिंट करें।",
      speak_btn: "सुनें (Read Out Loud)",
      stop_btn: "रोकें",
      slip_btn: "काउंटर स्लिप प्रिंट करें",
    },
    kn: {
      eyebrow: "ಜನ್ ಔಷಧಿ ಸೇವೆ · PMBJP ಬೆಲೆ ಮತ್ತು ಅಂಗಡಿ ಶೋಧಕ",
      hero_title: "ಜನ್ ಔಷಧಿ ಔಷಧ ವೆಚ್ಚದ ಕ್ಯಾಲ್ಕುಲೇಟರ್",
      hero_lede: "ಅಧಿಕೃತ ಜನ್ ಔಷಧಿ (PMBJP) ಜೆನೆರಿಕ್ ಔಷಧಿಗಳ ಬೆಲೆ ಪರಿಶೀಲಿಸಿ, ಉಳಿತಾಯವನ್ನು ಅಂದಾಜಿಸಿ, English, हिंदी ಅಥವಾ ಕನ್ನಡದಲ್ಲಿ ಕೇಳಿ ಮತ್ತು ಹತ್ತಿರದ ಅಂಗಡಿ ಹುಡುಕಿ.",
      step1_short: "ಇನ್‌ಪುಟ್",
      step1_sub: "ಫೋಟೋ ಅಥವಾ ಪಠ್ಯ",
      step2_short: "ಪರಿಶೀಲಿಸಿ",
      step2_sub: "ಹೊಂದಾಣಿಕೆ ಮತ್ತು ಪ್ರಮಾಣ",
      step3_short: "ಉಳಿತಾಯ ಮತ್ತು ಸ್ಲಿಪ್",
      step3_sub: "ಹೋಲಿಕೆ ಮತ್ತು ಪ್ರಿಂಟ್",
      step1_title: "ನಿಮ್ಮ ಪ್ರಿಸ್ಕ್ರಿಪ್ಷನ್ ಸೇರಿಸಿ",
      step1_desc: "ಪ್ರಿಸ್ಕ್ರಿಪ್ಷನ್ ಫೋಟೋ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ, ಔಷಧಿಗಳ ಪಟ್ಟಿಯನ್ನು ಅಂಟಿಸಿ, ಅಥವಾ ಕೆಳಗಿನ ಮಾದರಿಗಳನ್ನು ಪ್ರಯತ್ನಿಸಿ.",
      quick_rx: "ತ್ವರಿತ ಪ್ರಿಸ್ಕ್ರಿಪ್ಷನ್‌ಗಳು:",
      scan_title: "ಪ್ರಿಸ್ಕ್ರಿಪ್ಷನ್ ಫೋಟೋ ಸ್ಕ್ಯಾನ್ ಮಾಡಿ",
      scan_note: "JPG ಅಥವಾ PNG (8 MB ವರೆಗೆ). ಫೋಟೋವನ್ನು ಎಲ್ಲಿಯೂ ಉಳಿಸಲಾಗುವುದಿಲ್ಲ.",
      choose_photo: "ಫೋಟೋ ಆಯ್ಕೆಮಾಡಿ / ಕ್ಯಾಮೆರಾ",
      paste_title: "ಔಷಧಿಗಳನ್ನು ಟೈಪ್ ಮಾಡಿ ಅಥವಾ ಅಂಟಿಸಿ",
      paste_note: "ಪ್ರತಿ ಸಾಲಿಗೆ ಒಂದು ಔಷಧಿ ನಮೂದಿಸಿ, ಅಥವಾ ಖಾಲಿ ಸಾಲಿನಿಂದ ಪ್ರಾರಂಭಿಸಿ.",
      extract_btn: "ಔಷಧಿಗಳನ್ನು ಪಡೆಯಿರಿ",
      blank_row_btn: "ಖಾಲಿ ಸಾಲು ಸೇರಿಸಿ",
      step2_title: "ಬೆಲೆ ಲೆಕ್ಕಿಸುವ ಮೊದಲು ಪರಿಶೀಲಿಸಿ",
      step2_desc: "ಪ್ರಮಾಣ (mg) ಆಯ್ಕೆಮಾಡಿ, ಸಂಖ್ಯೆಯನ್ನು ಹೊಂದಿಸಿ, ಪರ್ಯಾಯ ಔಷಧಿಗಳನ್ನು ನೋಡಿ ಮತ್ತು ಖಚಿತಪಡಿಸಿ.",
      col_med: "ಔಷಧಿಯ ಹೆಸರು (ಬ್ರಾಂಡ್ ಅಥವಾ ಜೆನೆರಿಕ್)",
      col_strength: "ಪ್ರಮಾಣ (mg)",
      col_qty: "ಸಂಖ್ಯೆ",
      col_match: "PMBJP ಹೊಂದಾಣಿಕೆ",
      add_row_btn: "ಇನ್ನೊಂದು ಸಾಲು ಸೇರಿಸಿ",
      accept_all_btn: "ಸೂಚಿಸಿದ ತಿದ್ದುಪಡಿಗಳನ್ನು ಸ್ವೀಕರಿಸಿ",
      calc_btn: "ಖಚಿತಪಡಿಸಿ ಮತ್ತು ಉಳಿತಾಯ ಲೆಕ್ಕಿಸಿ",
      reset_btn: "ಮತ್ತೆ ಪ್ರಾರಂಭಿಸಿ",
      step3_title: "ಉಳಿತಾಯ ಹೋಲಿಕೆ ಮತ್ತು ವಿವರವಾದ ಪಟ್ಟಿ",
      readout_title: "ಧ್ವನಿ ಸಾರಾಂಶ ಮತ್ತು ಕೌಂಟರ್ ಸ್ಲಿಪ್",
      readout_sub: "ಭಾಷೆ ಬದಲಿಸಿ, ವೆಚ್ಚದ ಸಾರಾಂಶ ಕೇಳಿ, ಅಥವಾ ಫಾರ್ಮಸಿಗೆ ಸ್ಲಿಪ್ ಪ್ರಿಂಟ್ ಮಾಡಿ.",
      speak_btn: "ಕೇಳಿ (Read Out Loud)",
      stop_btn: "ನಿಲ್ಲಿಸಿ",
      slip_btn: "ಕೌಂಟರ್ ಸ್ಲಿಪ್ ಪ್ರಿಂಟ್ ಮಾಡಿ",
    },
  };

  const DEFAULT_MG_OPTIONS = [
    "5 mg", "10 mg", "20 mg", "25 mg", "40 mg", "50 mg",
    "100 mg", "125 mg", "200 mg", "250 mg", "400 mg", "500 mg", "650 mg", "1000 mg",
  ];

  const LANG_LABELS = { en: "English", hi: "हिंदी", kn: "ಕನ್ನಡ" };
  const VOICE_LOCALE = { en: "en-IN", hi: "hi-IN", kn: "kn-IN" };
  const STORE_FINDER_FALLBACK = {
    en: "Find Nearest Jan Aushadhi Store",
    kn: "ಹತ್ತಿರದ ಜನ್ ಔಷಧಿ ಅಂಗಡಿ ಹುಡುಕಿ",
    hi: "नज़दीकी जन औषधि केंद्र खोजें",
  };
  const money = new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

  const SAMPLE_PRESCRIPTIONS = {
    diabetes_bp: {
      label: "Diabetes & BP",
      text: [
        "Tab. Glycomet GP1 1-0-1 x 15 days",
        "Tab. Telma 40 1-0-0 x 30 days",
        "Tab. Amlong 5 1-0-0 x 30 days",
        "Tab. Met XL 50 1-0-0 x 30 days",
      ].join("\n"),
    },
    fever_gastric: {
      label: "Fever & Gastric Care",
      text: [
        "Tab. Dolo 650 1-1-1 x 5 days",
        "Cap. Pan-D 1-0-0 x 15 days",
        "Tab. Azithral 500 1-0-0 x 5 days",
        "Tab. Emeset 4 1-0-1 x 3 days",
      ].join("\n"),
    },
    cardiac: {
      label: "Senior Cardiac Care",
      text: [
        "Tab. Ecosprin 75 0-1-0 x 30 days",
        "Tab. Atorva 10 0-0-1 x 30 days",
        "Tab. Clopilet 75 1-0-0 x 30 days",
        "Tab. Telma H 1-0-0 x 30 days",
        "Tab. Pan 40 1-0-0 x 30 days",
      ].join("\n"),
    },
  };

  const SALT_STOP_WORDS = new Set([
    "tab", "tabs", "tablet", "tablets", "cap", "caps", "capsule", "capsules",
    "syp", "syrup", "susp", "suspension", "inj", "injection", "drops", "drop",
    "ip", "bp", "usp", "mg", "mcg", "ml", "g", "gm", "iu", "and", "with", "of",
    "for", "per", "in", "w", "v", "acid", "hydrochloride", "dihydrochloride",
    "sodium", "potassium", "calcium", "magnesium", "besilate", "besylate",
    "succinate", "tartrate", "sulphate", "sulfate", "hydrobromide", "maleate",
    "fumarate", "monohydrate", "dihydrate", "trihydrate", "phosphate",
    "carbonate", "mesylate", "proxetil", "axetil", "medoxomil", "prolonged",
    "release", "sustained", "extended", "modified", "delayed", "gastro",
    "resistance", "resistant", "enteric", "coated", "dispersible", "soluble",
    "inhalation", "respules", "sachet", "powder", "granules", "gel", "cream",
    "ointment", "lotion", "inhaler", "oral", "solution", "sr", "er", "pr", "mr",
    "vitamin", "plain", "extra", "plus", "forte",
  ]);

  function esc(value) {
    return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
  }

  function initIcons() {
    if (window.lucide && typeof window.lucide.createIcons === "function") {
      window.lucide.createIcons();
    }
  }

  function setStatus(el, message, isError = false) {
    if (!el) return;
    el.textContent = message || "";
    el.classList.toggle("is-error", Boolean(isError));
  }

  function show(section) {
    if (section) section.classList.remove("is-hidden");
  }

  function hide(section) {
    if (section) section.classList.add("is-hidden");
  }

  function setStep(activeStep) {
    document.querySelectorAll("#stepper .stepper__item").forEach((el) => {
      const step = Number(el.dataset.step);
      el.classList.toggle("is-active", step === activeStep);
      el.classList.toggle("is-done", step < activeStep);
    });
  }

  /* ------------------------------------------------------------------ init */
  document.addEventListener("DOMContentLoaded", () => {
    bindEvents();
    renderLangButtons();
    setStep(1);
    initIcons();
    loadHealth();
    if (typeof loadCurrentUser === "function") loadCurrentUser();
    if ("speechSynthesis" in window) {
      window.speechSynthesis.getVoices();
      window.speechSynthesis.addEventListener?.("voiceschanged", () => {
        window.speechSynthesis.getVoices();
      });
    }
  });

  async function loadHealth() {
    const ocrEl = $("#ocrStatus");
    try {
      const res = await fetch("/api/health");
      const data = await res.json();
      if (data.catalog_version) {
        $("#catalogVersion").textContent = data.catalog_version;
      }
      if (data.ocr?.available) {
        setStatus(ocrEl, "Prescription photo scanning is ready.");
      } else {
        setStatus(ocrEl, "Photo scanning is unavailable right now — type or paste your medicines on the right.");
      }
    } catch {
      setStatus(ocrEl, "Could not reach the server. Make sure the app is running.", true);
    }
  }

  /* --------------------------------------------------------------- events */
  function bindEvents() {
    $("#fileInput").addEventListener("change", handleUpload);
    const dropzone = $("#uploadDropzone");
    if (dropzone) {
      ["dragenter", "dragover"].forEach((evt) => {
        dropzone.addEventListener(evt, (e) => {
          e.preventDefault();
          dropzone.classList.add("is-dragover");
        });
      });
      ["dragleave", "drop"].forEach((evt) => {
        dropzone.addEventListener(evt, (e) => {
          e.preventDefault();
          dropzone.classList.remove("is-dragover");
        });
      });
      dropzone.addEventListener("drop", (e) => {
        const file = e.dataTransfer?.files?.[0];
        if (file) processUploadedFile(file);
      });
    }
    $("#parseTextBtn").addEventListener("click", parseManualText);
    $("#blankRowBtn").addEventListener("click", () => addBlankRow(true));
    document.querySelectorAll("[data-sample]").forEach((btn) => {
      btn.addEventListener("click", () => loadSamplePrescription(btn.dataset.sample));
    });
    $("#addRowBtn").addEventListener("click", () => addBlankRow(false));
    $("#acceptAllSuggestedBtn")?.addEventListener("click", acceptAllSuggested);
    $("#calculateBtn").addEventListener("click", calculateEstimate);
    $("#resetBtn").addEventListener("click", resetAll);

    $("#headerMapBtn")?.addEventListener("click", openStoreMap);
    $("#findStoreBtn")?.addEventListener("click", openStoreMap);
    $("#slipFindStoreBtn")?.addEventListener("click", () => {
      closeSlip();
      openStoreMap();
    });
    $("#closeMapBtn")?.addEventListener("click", closeStoreMap);
    $("#storeMapOverlay")?.addEventListener("click", (event) => {
      if (event.target === $("#storeMapOverlay")) closeStoreMap();
    });
    $("#mapLocateBtn")?.addEventListener("click", locateUserAndLoadStores);
    $("#mapSearchBtn")?.addEventListener("click", searchStoresByArea);
    $("#mapSearchInput")?.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        searchStoresByArea();
      }
    });

    $("#authHeaderBtn")?.addEventListener("click", openAuthModal);
    $("#closeAuthBtn")?.addEventListener("click", closeAuthModal);
    $("#authOverlay")?.addEventListener("click", (e) => {
      if (e.target === $("#authOverlay")) closeAuthModal();
    });
    $("#savedRxHeaderBtn")?.addEventListener("click", openSavedRxModal);
    $("#authOpenSavedBtn")?.addEventListener("click", () => {
      closeAuthModal();
      openSavedRxModal();
    });
    $("#closeSavedRxBtn")?.addEventListener("click", closeSavedRxModal);
    $("#savedRxOverlay")?.addEventListener("click", (e) => {
      if (e.target === $("#savedRxOverlay")) closeSavedRxModal();
    });
    $("#saveRxBtn")?.addEventListener("click", saveCurrentPrescription);
    $("#googleLoginBtn")?.addEventListener("click", handleGoogleSignIn);
    document.querySelectorAll("[data-auth-tab]").forEach((btn) => {
      btn.addEventListener("click", () => switchAuthTab(btn.dataset.authTab));
    });
    $("#toggleRegisterBtn")?.addEventListener("click", toggleRegisterMode);
    $("#emailAuthForm")?.addEventListener("submit", handleEmailAuthSubmit);
    $("#sendOtpBtn")?.addEventListener("click", handleSendOtp);
    $("#phoneAuthForm")?.addEventListener("submit", handleVerifyOtp);
    $("#authLogoutBtn")?.addEventListener("click", handleLogout);

    const body = $("#confirmBody");
    body.addEventListener("change", (event) => {
      const select = event.target.closest('select[data-field="strength"]');
      if (!select) return;
      const index = Number(select.dataset.index);
      if (!state.items[index]) return;
      state.items[index].strength = select.value;
      state.items[index].confirmed_code = "";
      state.items[index].confirmed_label = "";
      schedulePreview();
    });

    body.addEventListener("input", (event) => {
      const input = event.target.closest("[data-field]");
      if (!input || input.tagName === "SELECT") return;
      const index = Number(input.dataset.index);
      const field = input.dataset.field;
      if (!state.items[index]) return;
      state.items[index][field] = field === "quantity"
        ? Math.max(1, Math.min(10000, parseInt(input.value, 10) || 1))
        : input.value;
      if (field === "name") {
        state.items[index].confirmed_code = "";
        state.items[index].confirmed_label = "";
        scheduleAutocomplete(input, index);
      }
      schedulePreview();
    });

    body.addEventListener("focusin", (event) => {
      const input = event.target.closest('[data-field="name"]');
      if (!input) return;
      const index = Number(input.dataset.index);
      if (input.value.trim().length >= 2) {
        scheduleAutocomplete(input, index);
      }
    });

    body.addEventListener("keydown", handleAutocompleteKeydown);

    body.addEventListener("click", (event) => {
      const subBtn = event.target.closest("[data-show-subs]");
      if (subBtn) {
        const index = Number(subBtn.dataset.showSubs);
        const code = subBtn.dataset.code || "";
        loadSubstitutesForRow(index, code);
        return;
      }
      const useSubBtn = event.target.closest("[data-use-sub]");
      if (useSubBtn) {
        const index = Number(useSubBtn.dataset.useSub);
        if (state.items[index]) {
          state.items[index].name = useSubBtn.dataset.name || state.items[index].name;
          state.items[index].strength = useSubBtn.dataset.strength || state.items[index].strength;
          state.items[index].confirmed_code = useSubBtn.dataset.code || "";
          state.items[index].confirmed_label = useSubBtn.dataset.code || "";
          renderConfirmRows();
          setStatus($("#calcStatus"), "Substitute medicine selected. Calculate when ready.");
        }
        return;
      }
      const accept = event.target.closest("[data-accept]");
      if (accept) {
        const index = Number(accept.dataset.accept);
        if (state.items[index]) {
          state.items[index].confirmed_code = accept.dataset.code || "";
          state.items[index].confirmed_label = accept.dataset.code || "";
          renderConfirmRows();
          setStatus(
            $("#calcStatus"),
            "Match confirmed. You can calculate, or keep checking the other rows.",
          );
        }
        return;
      }
      const remove = event.target.closest("[data-remove]");
      if (!remove) return;
      closeAutocomplete();
      state.items.splice(Number(remove.dataset.remove), 1);
      renderConfirmRows();
      if (!state.items.length) {
        hide($("#step2"));
        setStep(1);
        setStatus($("#inputStatus"), "All rows removed. Add a medicine or paste a list.");
      }
    });

    const acDropdown = $("#autocompleteDropdown");
    acDropdown.addEventListener("mousedown", (event) => {
      event.preventDefault();
    });
    acDropdown.addEventListener("click", (event) => {
      const itemEl = event.target.closest("[data-ac-index]");
      if (!itemEl) return;
      applyAutocompleteChoice(Number(itemEl.dataset.acIndex));
    });

    document.addEventListener("click", (event) => {
      if (
        !event.target.closest("#autocompleteDropdown") &&
        !event.target.closest('[data-field="name"]')
      ) {
        closeAutocomplete();
      }
    });
    window.addEventListener("scroll", positionAutocomplete, { passive: true });
    window.addEventListener("resize", () => {
      positionAutocomplete();
      if (state.costChart) state.costChart.resize();
    }, { passive: true });

    $("#results").addEventListener("click", (event) => {
      const resSubBtn = event.target.closest("[data-result-subs]");
      if (resSubBtn) {
        const payloadIndex = Number(resSubBtn.dataset.resultSubs);
        const code = resSubBtn.dataset.code || "";
        const name = resSubBtn.dataset.name || "";
        const targetEl = document.querySelector(`[data-result-subs-box="${payloadIndex}"]`);
        loadSubstitutesIntoBox(targetEl, name, code, payloadIndex, true);
        return;
      }
      const useResSub = event.target.closest("[data-use-result-sub]");
      if (useResSub) {
        const payloadIndex = Number(useResSub.dataset.useResultSub);
        const index = state.calcIndexes[payloadIndex] ?? payloadIndex;
        if (!state.items[index]) return;
        state.items[index].name = useResSub.dataset.name || state.items[index].name;
        state.items[index].strength = useResSub.dataset.strength || state.items[index].strength;
        state.items[index].confirmed_code = useResSub.dataset.code || "";
        state.items[index].confirmed_label = useResSub.dataset.code || "";
        setStatus($("#calcStatus"), "Substitute selected. Recalculating…");
        calculateEstimate();
        return;
      }
      const accept = event.target.closest("[data-result-accept]");
      if (!accept) return;
      const payloadIndex = Number(accept.dataset.resultAccept);
      const index = state.calcIndexes[payloadIndex] ?? payloadIndex;
      if (!state.items[index]) return;
      state.items[index].confirmed_code = accept.dataset.code || "";
      state.items[index].confirmed_label = accept.dataset.code || "";
      setStatus($("#calcStatus"), "Suggestion confirmed. Recalculating…");
      calculateEstimate();
    });

    $("#saveFieldStudyBtn").addEventListener("click", saveFieldStudy);
    $("#privateBill").addEventListener("input", previewLiveComparison);

    document.addEventListener("click", (event) => {
      const voiceBtn = event.target.closest("[data-voice-gender]");
      if (voiceBtn) {
        state.voiceGender = voiceBtn.dataset.voiceGender || "female";
        document.querySelectorAll("[data-voice-gender]").forEach((btn) => {
          const active = btn.dataset.voiceGender === state.voiceGender;
          btn.classList.toggle("is-active", active);
          btn.setAttribute("aria-pressed", String(active));
        });
        return;
      }
      const langBtn = event.target.closest("[data-lang]");
      if (!langBtn) return;
      state.lang = langBtn.dataset.lang;
      updateLanguageUI();
    });

    $("#speakBtn").addEventListener("click", speakSummary);
    $("#stopSpeakBtn").addEventListener("click", () => stopSpeaking(true));
    $("#slipBtn").addEventListener("click", openSlip);

    $("#stickySpeakBtn").addEventListener("click", speakSummary);
    $("#stickyStopBtn").addEventListener("click", () => stopSpeaking(true));
    $("#stickySlipBtn").addEventListener("click", openSlip);

    $("#closeSlipBtn").addEventListener("click", closeSlip);
    $("#printSlipBtn").addEventListener("click", () => window.print());

    $("#slipOverlay").addEventListener("click", (event) => {
      if (event.target === $("#slipOverlay")) closeSlip();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        if ($("#storeMapOverlay")?.classList.contains("is-open")) closeStoreMap();
        if ($("#slipOverlay").classList.contains("is-open")) closeSlip();
        closeAutocomplete();
      }
    });
  }

  /* --------------------------------------------------- smart autocomplete */
  function scheduleAutocomplete(inputEl, rowIndex) {
    clearTimeout(state.acTimer);
    state.acInputEl = inputEl;
    state.acRowIndex = rowIndex;
    const q = inputEl.value.trim();
    if (q.length < 2) {
      closeAutocomplete();
      return;
    }
    state.acTimer = setTimeout(() => fetchAutocomplete(q), 170);
  }

  async function fetchAutocomplete(query) {
    try {
      const res = await fetch(`/api/catalog?q=${encodeURIComponent(query)}&limit=12`);
      if (!res.ok) return;
      const data = await res.json();
      if (!state.acInputEl || state.acInputEl.value.trim() !== query) return;
      state.acResults = data.items || [];
      state.acIndex = state.acResults.length ? 0 : -1;
      renderAutocomplete(query);
    } catch {
      /* autocomplete is a convenience; manual typing still works */
    }
  }

  function renderAutocomplete(query) {
    const dropdown = $("#autocompleteDropdown");
    if (!state.acResults.length) {
      dropdown.innerHTML = `<div class="ac-empty">No matching PMBJP product for “${esc(query)}”. You can still keep typing and verify with your pharmacist.</div>`;
      show(dropdown);
      positionAutocomplete();
      return;
    }

    const qLow = query.toLowerCase();
    dropdown.innerHTML = state.acResults.map((row, idx) => {
      const aliases = row.aliases || [];
      const sortedAliases = [...aliases].sort((a, b) => {
        const aHit = a.toLowerCase().includes(qLow) ? 0 : 1;
        const bHit = b.toLowerCase().includes(qLow) ? 0 : 1;
        return aHit - bHit || a.localeCompare(b);
      }).slice(0, 5);

      const aliasPills = sortedAliases.map((alias) => {
        const isHit = alias.toLowerCase().includes(qLow);
        return `<span class="ac-alias-pill${isHit ? " ac-alias-pill--match" : ""}">${esc(alias)}</span>`;
      }).join("");

      const extraCount = aliases.length > 5 ? `<span class="tiny">+${aliases.length - 5} more</span>` : "";

      return `
        <button type="button" class="ac-item${idx === state.acIndex ? " is-highlighted" : ""}"
                role="option" aria-selected="${idx === state.acIndex}" data-ac-index="${idx}">
          <span class="ac-item__top">
            <span class="ac-item__generic">${esc(row.generic_name)}</span>
            <span class="ac-item__meta">#${esc(row.drug_code)} · ₹${money.format(row.mrp)} / ${esc(row.pack_size)}</span>
          </span>
          <span class="ac-item__sub">
            ${row.strength ? `<span class="code-pill">${esc(row.strength)}</span>` : ""}
            ${aliasPills}
            ${extraCount}
          </span>
        </button>`;
    }).join("");

    show(dropdown);
    positionAutocomplete();
  }

  function positionAutocomplete() {
    const dropdown = $("#autocompleteDropdown");
    if (dropdown.classList.contains("is-hidden") || !state.acInputEl) return;
    if (!document.body.contains(state.acInputEl)) {
      closeAutocomplete();
      return;
    }
    const rect = state.acInputEl.getBoundingClientRect();
    const width = Math.min(Math.max(rect.width, 300), window.innerWidth - 16);
    const left = Math.max(8, Math.min(rect.left, window.innerWidth - width - 8));
    const spaceBelow = window.innerHeight - rect.bottom - 12;
    const spaceAbove = rect.top - 12;

    dropdown.style.width = `${width}px`;
    dropdown.style.left = `${left}px`;

    if (spaceBelow >= 200 || spaceBelow >= spaceAbove) {
      dropdown.style.top = `${rect.bottom + 4}px`;
      dropdown.style.bottom = "auto";
      dropdown.style.maxHeight = `${Math.max(150, Math.min(320, spaceBelow))}px`;
    } else {
      dropdown.style.top = "auto";
      dropdown.style.bottom = `${window.innerHeight - rect.top + 4}px`;
      dropdown.style.maxHeight = `${Math.max(150, Math.min(320, spaceAbove))}px`;
    }
  }

  function handleAutocompleteKeydown(event) {
    const dropdown = $("#autocompleteDropdown");
    if (dropdown.classList.contains("is-hidden") || !state.acResults.length) return;
    if (event.key === "ArrowDown") {
      event.preventDefault();
      state.acIndex = (state.acIndex + 1) % state.acResults.length;
      updateAutocompleteHighlight();
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      state.acIndex = (state.acIndex - 1 + state.acResults.length) % state.acResults.length;
      updateAutocompleteHighlight();
    } else if (event.key === "Enter" && state.acIndex >= 0) {
      event.preventDefault();
      applyAutocompleteChoice(state.acIndex);
    }
  }

  function updateAutocompleteHighlight() {
    const items = document.querySelectorAll("#autocompleteDropdown .ac-item");
    items.forEach((el, idx) => {
      const active = idx === state.acIndex;
      el.classList.toggle("is-highlighted", active);
      el.setAttribute("aria-selected", String(active));
      if (active) el.scrollIntoView({ block: "nearest" });
    });
  }

  function applyAutocompleteChoice(choiceIndex) {
    const row = state.acResults[choiceIndex];
    const rowIndex = state.acRowIndex;
    if (!row || rowIndex < 0 || !state.items[rowIndex]) return;

    const typed = (state.acInputEl?.value || "").trim().toLowerCase();
    const matchedAlias = (row.aliases || []).find((a) => a.toLowerCase().includes(typed));
    const chosenName = matchedAlias || row.generic_name;

    state.items[rowIndex].name = chosenName;
    state.items[rowIndex].strength = row.strength || "";
    state.items[rowIndex].confirmed_code = row.drug_code;
    state.items[rowIndex].confirmed_label = row.drug_code;

    closeAutocomplete();
    renderConfirmRows();
  }

  function closeAutocomplete() {
    clearTimeout(state.acTimer);
    hide($("#autocompleteDropdown"));
    state.acResults = [];
    state.acIndex = -1;
  }

  /* ----------------------------------------------------------- step 1 input */
  function loadSamplePrescription(key) {
    const preset = SAMPLE_PRESCRIPTIONS[key] || SAMPLE_PRESCRIPTIONS.diabetes_bp;
    $("#manualText").value = preset.text;
    parseText(
      preset.text,
      `Loaded “${preset.label}” sample. Verify items below.`,
    );
  }

  async function handleUpload(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    await processUploadedFile(file);
  }

  async function processUploadedFile(file) {
    const skeleton = $("#extractSkeleton");
    const fileLabel = $("#fileBtnLabel");
    show(skeleton);
    fileLabel?.classList.add("is-disabled");
    setStatus($("#inputStatus"), "Scanning prescription...");

    const form = new FormData();
    form.append("file", file);
    try {
      const res = await fetch("/api/extract", { method: "POST", body: form });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const hint = data.hint ? ` ${data.hint}` : "";
        setStatus($("#inputStatus"), `${data.detail || "The image could not be read."}${hint}`, true);
        return;
      }
      applyExtractedItems(data.items, "Review extracted medicines below before calculating prices.");
    } catch {
      setStatus($("#inputStatus"), "The image could not be processed. Type the medicines instead.", true);
    } finally {
      hide(skeleton);
      fileLabel?.classList.remove("is-disabled");
    }
  }

  function parseManualText() {
    const text = $("#manualText").value.trim();
    if (!text) {
      setStatus($("#inputStatus"), "Type or paste at least one medicine line first.", true);
      return;
    }
    parseText(text, "List extracted. Verify every item below.");
  }

  async function parseText(text, successMessage) {
    try {
      const res = await fetch("/api/extract-text", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setStatus($("#inputStatus"), data.detail || "That list could not be read.", true);
        return;
      }
      applyExtractedItems(data.items, successMessage);
    } catch {
      setStatus($("#inputStatus"), "Could not reach the server. Is the app still running?", true);
    }
  }

  function applyExtractedItems(items, message) {
    const rows = (items || []).map((item) => ({
      name: item.medicine_name || "",
      strength: item.strength || "",
      quantity: Math.max(1, parseInt(item.quantity, 10) || 1),
    })).filter((row) => row.name.trim());

    if (!rows.length) {
      setStatus(
        $("#inputStatus"),
        "No medicine lines were found. Type the names manually.",
        true,
      );
      return;
    }
    state.items = rows;
    renderConfirmRows();
    show($("#step2"));
    setStep(2);
    setStatus($("#inputStatus"), `${message} (${rows.length} item${rows.length === 1 ? "" : "s"} ready)`);
    $("#step2").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  /* --------------------------------------------------------- step 2 confirm */
  function addBlankRow(focus) {
    state.items.push({ name: "", strength: "", quantity: 1 });
    renderConfirmRows();
    show($("#step2"));
    setStep(2);
    if (focus) {
      const inputs = document.querySelectorAll('#confirmBody [data-field="name"]');
      inputs[inputs.length - 1]?.focus();
    }
  }

  function buildStrengthOptionsHTML(currentStrength, availableStrengths) {
    const cur = (currentStrength || "").trim();
    const list = [];
    const seen = new Set();
    const add = (val) => {
      const v = (val || "").trim();
      if (!v) return;
      const key = v.toLowerCase();
      if (!seen.has(key)) {
        seen.add(key);
        list.push(v);
      }
    };
    (availableStrengths || []).forEach(add);
    if (cur) add(cur);
    if (!availableStrengths || !availableStrengths.length) {
      DEFAULT_MG_OPTIONS.forEach(add);
    }
    const curLow = cur.toLowerCase();
    const opts = [`<option value="">Select mg (optional)</option>`];
    list.forEach((s) => {
      const selected = s.toLowerCase() === curLow ? " selected" : "";
      opts.push(`<option value="${esc(s)}"${selected}>${esc(s)}</option>`);
    });
    return opts.join("");
  }

  function renderConfirmRows() {
    $("#confirmBody").innerHTML = state.items.map((item, index) => `
      <div class="verify-row" data-row-index="${index}">
        <div class="verify-cell--name">
          <label class="field-label" for="name-${index}">Medicine name</label>
          <input id="name-${index}" class="cell-input" type="text"
                 data-field="name" data-index="${index}" autocomplete="off"
                 value="${esc(item.name)}" placeholder="Type brand or generic (e.g. Dolo 650, Glycomet GP1)" />
        </div>
        <div class="verify-cell--strength">
          <label class="field-label" for="strength-${index}">Strength (mg)</label>
          <select id="strength-${index}" class="cell-input" data-field="strength" data-index="${index}">
            ${buildStrengthOptionsHTML(item.strength, item.available_strengths)}
          </select>
        </div>
        <div class="verify-cell--qty">
          <label class="field-label" for="qty-${index}">Qty (units)</label>
          <input id="qty-${index}" class="cell-input" type="number" inputmode="numeric"
                 min="1" max="10000" step="1"
                 data-field="quantity" data-index="${index}"
                 value="${esc(item.quantity)}" />
        </div>
        <div class="verify-cell--match">
          <span class="field-label">PMBJP match check</span>
          <div class="suggest-slot" data-suggest="${index}" aria-live="polite">
            <span class="suggest-idle">Checking…</span>
          </div>
        </div>
        <div class="verify-cell--remove">
          <button type="button" class="btn-remove" data-remove="${index}"
                  aria-label="Remove row ${index + 1}">
            <span aria-hidden="true">✕</span>
            <span class="btn-remove__label">Remove</span>
          </button>
        </div>
      </div>`).join("");
    schedulePreview();
  }

  /* --------------------------------------------------- step 2 live matching */
  function schedulePreview() {
    clearTimeout(state.previewTimer);
    const items = state.items.map((item) => ({
      name: item.name || "",
      strength: item.strength || "",
      confirmed_code: item.confirmed_code || "",
    }));
    if (!items.some((item) => item.name.trim())) return;
    state.previewTimer = setTimeout(() => runPreview(items), 260);
  }

  async function runPreview(items) {
    try {
      const res = await fetch("/api/preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ items }),
      });
      if (!res.ok) return;
      const data = await res.json();
      state.previewRows = data.rows || [];
      state.previewRows.forEach((row) => {
        if (state.items[row.index] && Array.isArray(row.available_strengths)) {
          state.items[row.index].available_strengths = row.available_strengths;
          const sel = document.querySelector(`select[data-field="strength"][data-index="${row.index}"]`);
          if (sel && document.activeElement !== sel) {
            sel.innerHTML = buildStrengthOptionsHTML(state.items[row.index].strength, row.available_strengths);
          }
        }
        const slot = document.querySelector(`[data-suggest="${row.index}"]`);
        if (slot) slot.innerHTML = suggestionHTML(row);
      });
      const acceptAllBtn = $("#acceptAllSuggestedBtn");
      if (acceptAllBtn) {
        const fixableCount = state.previewRows.filter(
          (r) => r.status === "suggested" && r.best && !r.best.strength_warning && (r.best.confidence || 0) >= 75,
        ).length;
        if (fixableCount > 0) show(acceptAllBtn);
        else hide(acceptAllBtn);
      }
    } catch {
      /* the live check is a convenience; calculation still works */
    }
  }

  function acceptAllSuggested() {
    let applied = 0;
    (state.previewRows || []).forEach((row) => {
      if (
        row.status === "suggested" &&
        row.best &&
        !row.best.strength_warning &&
        (row.best.confidence || 0) >= 75 &&
        state.items[row.index]
      ) {
        state.items[row.index].confirmed_code = row.best.drug_code || "";
        state.items[row.index].confirmed_label = row.best.drug_code || "";
        applied += 1;
      }
    });
    if (applied > 0) {
      renderConfirmRows();
      setStatus(
        $("#calcStatus"),
        `Accepted ${applied} suggested typo fix${applied === 1 ? "" : "es"}. Review and calculate when ready.`,
      );
    }
  }

  async function loadSubstitutesForRow(index, drugCode) {
    const item = state.items[index];
    if (!item) return;
    const box = document.querySelector(`[data-subs-box="${index}"]`);
    if (!box) return;
    if (!box.classList.contains("is-hidden")) {
      hide(box);
      return;
    }
    await loadSubstitutesIntoBox(box, item.name, drugCode, index, false);
  }

  async function loadSubstitutesIntoBox(box, name, drugCode, index, isResult) {
    if (!box) return;
    show(box);
    box.innerHTML = '<span class="tiny">Finding PMBJP substitutes…</span>';
    try {
      const res = await fetch(
        `/api/substitutes?name=${encodeURIComponent(name || "")}&drug_code=${encodeURIComponent(drugCode || "")}&limit=6`,
      );
      const data = await res.json();
      const items = data.items || [];
      if (!items.length) {
        box.innerHTML = '<span class="tiny">No other PMBJP salt substitutes found.</span>';
        return;
      }
      box.innerHTML = `
        <div class="subs-list">
          ${items.map((sub) => `
            <div class="subs-item">
              <div>
                <strong>${esc(sub.generic_name)}</strong>
                <span class="code-pill">#${esc(sub.drug_code)}</span>
                <span class="tiny"> · ₹${money.format(sub.per_unit_rate)}/unit (Pack ₹${money.format(sub.mrp)}/${esc(sub.pack_size)})</span>
              </div>
              <button type="button" class="mini-btn"
                      ${isResult ? `data-use-result-sub="${esc(index)}"` : `data-use-sub="${esc(index)}"`}
                      data-code="${esc(sub.drug_code)}"
                      data-name="${esc(sub.generic_name)}"
                      data-strength="${esc(sub.extracted_strength || "")}">
                Use this
              </button>
            </div>`).join("")}
        </div>`;
    } catch {
      box.innerHTML = '<span class="tiny">Could not load substitutes right now.</span>';
    }
  }

  function suggestionHTML(row) {
    const best = row.best;
    const subsBtn = row.input_name
      ? `<button type="button" class="mini-btn mini-btn--ghost" data-show-subs="${row.index}" data-code="${esc(best?.drug_code || "")}">Substitutes</button>
         <div class="subs-box is-hidden" data-subs-box="${row.index}"></div>`
      : "";
    if (row.status === "matched" && best) {
      return `<span class="match-pill match-pill--exact">✓ Exact PMBJP match</span>
        <span class="suggest-detail">${esc(row.input_name)} → <strong>${esc(best.generic_name)}</strong>
        <span class="code-pill">#${esc(best.drug_code)}</span></span>
        ${subsBtn}`;
    }
    if (row.status === "confirmed" && best) {
      return `<span class="match-pill match-pill--confirmed">✓ Confirmed</span>
        <span class="suggest-detail">${esc(row.input_name)} → <strong>${esc(best.generic_name)}</strong>
        <span class="code-pill">#${esc(best.drug_code)}</span></span>
        ${subsBtn}`;
    }
    if (row.status === "suggested" && best) {
      return `<span class="match-pill match-pill--fuzzy">Suggested ${esc(best.confidence)}%</span>
        <span class="suggest-detail">${esc(row.input_name)} → <strong>${esc(best.generic_name)}</strong>
        <span class="code-pill">#${esc(best.drug_code)}</span></span>
        ${best.strength_warning
          ? `<span class="suggest-warn">⚠ Strength differs — verify before confirming</span>`
          : `<button type="button" class="mini-btn" data-accept="${row.index}"
                data-code="${esc(best.drug_code)}">Use this match</button>`}
        ${subsBtn}`;
    }
    if (row.status === "none") {
      return `<span class="match-pill match-pill--none">No close PMBJP match</span>
        <span class="suggest-detail">Will go to Bucket B for pharmacist verification</span>
        ${subsBtn}`;
    }
    return '<span class="suggest-idle">Type a medicine name to check</span>';
  }

  /* ------------------------------------------------------- step 3 calculate */
  async function calculateEstimate() {
    closeAutocomplete();
    const items = [];
    state.calcIndexes = [];
    state.items.forEach((item, index) => {
      const name = (item.name || "").trim();
      if (!name) return;
      items.push({
        name,
        strength: (item.strength || "").trim(),
        quantity: Math.max(1, Math.min(10000, parseInt(item.quantity, 10) || 1)),
        confirmed_code: item.confirmed_code || "",
      });
      state.calcIndexes.push(index);
    });

    if (!items.length) {
      setStatus($("#calcStatus"), "Add at least one medicine name before calculating.", true);
      return;
    }

    const button = $("#calculateBtn");
    button.disabled = true;
    setStatus($("#calcStatus"), "Calculating from confirmed items…");
    try {
      const res = await fetch("/api/calculate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ items, language_used: state.lang, record: true }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setStatus($("#calcStatus"), data.detail || "The estimate could not be calculated.", true);
        return;
      }
      state.result = data;
      state.baseReadouts = { ...(data.readouts || {}) };
      state.evaluationId = data.evaluation_id || null;
      show($("#results"));
      show($("#accessibility"));
      show($("#stickyBar"));
      document.body.classList.add("has-sticky-bar");
      setStep(3);
      renderResults(data);
      setStatus($("#calcStatus"), "Estimate ready below.");
      $("#results").scrollIntoView({ behavior: "smooth", block: "start" });
    } catch {
      setStatus($("#calcStatus"), "Could not reach the server. Is the app still running?", true);
    } finally {
      button.disabled = false;
    }
  }

  /* ---------------------------------------------------------- step 3 output */
  function unitRateLabel(row) {
    const rate = Number(row.per_unit_rate || 0);
    const formatted = rate < 0.1 ? rate.toFixed(3) : rate.toFixed(2);
    const unitWord = row.unit_type === "Strip" ? "tablet/cap" : (row.unit_type || "unit").toLowerCase();
    return `₹${formatted} / ${unitWord}`;
  }

  function extractActiveSalts(genericName) {
    const cleaned = String(genericName || "")
      .toLowerCase()
      .replace(/\d+(?:\.\d+)?\s*(?:mg|mcg|ml|gm|g|iu|%)/g, " ")
      .replace(/[^a-z\s]/g, " ");
    const tokens = cleaned.split(/\s+/).filter((tok) => tok.length >= 4 && !SALT_STOP_WORDS.has(tok));
    return [...new Set(tokens)];
  }

  function renderDuplicateSaltNotice(matchedRows) {
    const box = $("#duplicateSaltNotice");
    if (!box) return;
    const saltMap = new Map();
    (matchedRows || []).forEach((row) => {
      extractActiveSalts(row.generic_name).forEach((salt) => {
        if (!saltMap.has(salt)) saltMap.set(salt, []);
        saltMap.get(salt).push(row.input_name || row.generic_name);
      });
    });

    const duplicates = [...saltMap.entries()].filter(([, names]) => names.length >= 2);
    if (!duplicates.length) {
      hide(box);
      box.innerHTML = "";
      return;
    }

    const lines = duplicates.map(([salt, names]) => {
      const titleSalt = salt.charAt(0).toUpperCase() + salt.slice(1);
      return `<li><strong>${esc(titleSalt)}</strong> appears in ${names.map((n) => esc(n)).join(", ")}.</li>`;
    }).join("");

    box.innerHTML = `
      <i data-lucide="alert-circle" class="salt-notice__icon" aria-hidden="true"></i>
      <div>
        <strong>Duplicate Active Salt Notice (Advisory)</strong>
        <p>Two or more matched medicines share an active salt ingredient. Please check with your prescribing doctor or pharmacist before taking them together:</p>
        <ul>${lines}</ul>
      </div>`;
    show(box);
    initIcons();
  }

  function renderCostChart(privateVal, pmbjpVal) {
    const canvas = $("#costChart");
    const chartWrap = $("#chartWrap");
    const fallbackBars = $("#costBars");
    const subLabel = $("#chartSubLabel");

    const hasPrivate = Number.isFinite(privateVal) && privateVal > 0;
    const pVal = Number(pmbjpVal) || 0;
    const prVal = hasPrivate ? Number(privateVal) : 0;

    if (subLabel) {
      subLabel.textContent = hasPrivate
        ? `Private ₹${money.format(prVal)} vs. Jan Aushadhi ₹${money.format(pVal)}`
        : "Enter a private pharmacy bill above to populate the comparison bar";
    }

    if (window.Chart && canvas) {
      show(chartWrap);
      hide(fallbackBars);
      const dataValues = [prVal, pVal];
      if (state.costChart) {
        state.costChart.data.datasets[0].data = dataValues;
        state.costChart.update();
        return;
      }
      state.costChart = new window.Chart(canvas.getContext("2d"), {
        type: "bar",
        data: {
          labels: ["Private Bill", "Jan Aushadhi"],
          datasets: [{
            label: "Cost (₹)",
            data: dataValues,
            backgroundColor: ["#64748b", "#047857"],
            borderRadius: 8,
            barThickness: 28,
          }],
        },
        options: {
          indexAxis: "y",
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                label: (ctx) => ` ₹${money.format(ctx.parsed.x || 0)}`,
              },
            },
          },
          scales: {
            x: {
              beginAtZero: true,
              grid: { color: "#e2e8f0" },
              ticks: {
                maxTicksLimit: 5,
                color: "#475569",
                font: { family: "'JetBrains Mono', monospace", size: 11 },
                callback: (val) => `₹${val}`,
              },
            },
            y: {
              grid: { display: false },
              ticks: {
                color: "#0f172a",
                font: { family: "'Plus Jakarta Sans', sans-serif", weight: "700", size: 11 },
              },
            },
          },
        },
      });
      return;
    }

    // Fallback CSS bars if Chart.js CDN is unavailable offline
    hide(chartWrap);
    show(fallbackBars);
    const maxVal = Math.max(prVal, pVal, 1);
    $("#barPrivateLabel").textContent = hasPrivate ? `₹${money.format(prVal)}` : "—";
    $("#barPmbjpLabel").textContent = `₹${money.format(pVal)}`;
    $("#barPrivateFill").style.width = hasPrivate ? `${Math.max(4, (prVal / maxVal) * 100)}%` : "0%";
    $("#barPmbjpFill").style.width = pVal > 0 ? `${Math.max(4, (pVal / maxVal) * 100)}%` : "0%";
  }

  function onlineAppLinksHTML(queryName) {
    const q = encodeURIComponent((queryName || "").trim());
    if (!q) return "";
    return `
      <span class="online-compare-links">
        <span class="tiny">Compare online:</span>
        <a href="https://www.1mg.com/search/all?name=${q}" target="_blank" rel="noopener noreferrer">Tata 1mg</a>
        <a href="https://pharmeasy.in/search/all?name=${q}" target="_blank" rel="noopener noreferrer">PharmEasy</a>
        <a href="https://www.truemeds.in/search?q=${q}" target="_blank" rel="noopener noreferrer">Truemeds</a>
        <a href="https://www.netmeds.com/catalogsearch/result/${q}/all" target="_blank" rel="noopener noreferrer">Netmeds</a>
        <a href="https://www.apollopharmacy.in/search-medicines/${q}" target="_blank" rel="noopener noreferrer">Apollo</a>
        <a href="https://www.medplusmart.com/searchAll/${q}" target="_blank" rel="noopener noreferrer">MedPlus</a>
        <a href="https://healthplus.flipkart.com/search?q=${q}" target="_blank" rel="noopener noreferrer">Flipkart Health+</a>
        <a href="https://www.zeelabpharmacy.com/search?q=${q}" target="_blank" rel="noopener noreferrer">Zeelab</a>
        <a href="https://www.davaindia.com/search?q=${q}" target="_blank" rel="noopener noreferrer">DavaIndia</a>
        <a href="https://www.google.com/search?q=Plazza+medicine+${q}" target="_blank" rel="noopener noreferrer">Plazza</a>
      </span>`;
  }

  function renderResults(data) {
    $("#resultMeta").textContent =
      `Catalogue ${data.catalog_version} · ${data.matched_count} of ${data.total_items} matched ` +
      `(${data.match_rate_pct}% catalogue match) · ` +
      `${data.unmatched_count} excluded pending pharmacist check.`;

    $("#matchedBody").innerHTML = data.matched.map((row) => `
      <tr>
        <td data-label="Medicine & Generic Salt">
          <span class="brand-input">${esc(row.input_name)}</span>
          <span class="brand-arrow" aria-hidden="true">→</span>
          <strong>${esc(row.generic_name)}</strong>
          <span class="cell-sub">
            ${row.matched_brand ? `Brand map: ${esc(row.matched_brand)} · ` : ""}
            ${row.match_method === "human_confirmed" ? "Confirmed by you" : "Exact PMBJP match"}
            ${row.approx_private_subtotal ? ` · Est. Branded/Online MRP: ₹${money.format(row.approx_private_subtotal)} (after ~15% online disc: ₹${money.format(row.approx_private_subtotal * 0.85)})` : ""}
            · <button type="button" class="mini-btn mini-btn--ghost" data-result-subs="${esc(row.input_index)}"
                      data-code="${esc(row.drug_code)}" data-name="${esc(row.generic_name)}">Substitutes</button>
          </span>
          ${onlineAppLinksHTML(row.matched_brand || row.input_name || row.generic_name)}
          <div class="subs-box is-hidden" data-result-subs-box="${esc(row.input_index)}"></div>
        </td>
        <td data-label="PMBJP Code">
          <span class="code-pill">PMBJP #${esc(row.drug_code)}</span>
        </td>
        <td data-label="Pack & Per-Unit Rate">
          <div>${esc(row.unit_type)} × ${esc(row.pack_size)} · <span class="mono">MRP ₹${money.format(row.mrp)}</span></div>
          <span class="rate-pill">${esc(unitRateLabel(row))}</span>
        </td>
        <td class="num mono" data-label="Qty">${esc(row.requested_qty)}</td>
        <td class="num mono" data-label="Packs">
          ${esc(row.packs_needed)}
          <span class="cell-sub">${row.packs_needed} × ₹${money.format(row.mrp)}</span>
        </td>
        <td class="num mono" data-label="Line Cost"><strong>₹${money.format(row.line_subtotal)}</strong></td>
      </tr>`).join("") || `<tr><td colspan="6">No matched items in Bucket A.</td></tr>`;

    $("#totalValue").textContent = `₹${money.format(data.total)}`;
    $("#totalNote").textContent =
      `${data.matched_count} matched item(s) · ${data.unmatched_count} excluded · ${data.catalog_version}`;

    renderDuplicateSaltNotice(data.matched);

    const list = $("#unmatchedList");
    if (!data.unmatched.length) {
      list.innerHTML = '<p class="unmatched-empty">All items matched a PMBJP product. Confirm final dispensing with your pharmacist.</p>';
    } else {
      list.innerHTML = data.unmatched.map((row) => `
        <article class="unmatched-card">
          <div class="unmatched-card__head">
            <strong>${esc(row.input_name)}</strong>
            <span class="tiny">Quantity ${esc(row.requested_qty)} · excluded from total</span>
          </div>
          <p class="reason">${esc(row.reason)}</p>
          ${onlineAppLinksHTML(row.input_name)}
          ${row.candidates.length
            ? `<p class="cand">Possible PMBJP products: ${row.candidates
                .map((c) => `${esc(c.generic_name)} (#${esc(c.drug_code)})`)
                .join("; ")}</p>`
            : ""}
          ${(row.suggestions || []).length
            ? `<div class="cand cand--action">
                Closest match:
                <strong>${esc(row.suggestions[0].generic_name)}</strong>
                <span class="code-pill">#${esc(row.suggestions[0].drug_code)}</span>
                · ${esc(row.suggestions[0].confidence)}% similarity
                ${row.suggestions[0].strength_warning
                  ? `<span class="suggest-warn">⚠ ${esc(row.suggestions[0].strength_warning)}</span>`
                  : `<button type="button" class="mini-btn" data-result-accept="${esc(row.input_index)}"
                        data-code="${esc(row.suggestions[0].drug_code)}">Use this match</button>`}
              </div>`
            : ""}
        </article>`).join("");
    }

    $("#fieldStudyStatus").textContent = "";
    $("#privateBill").value = "";
    state.autoSavings =
      data.savings && data.savings.private_mrp_total !== null && data.savings.private_mrp_total !== undefined
        ? { ...data.savings, is_estimated_private_mrp: Boolean(data.is_estimated_private_mrp ?? data.savings.is_estimated_private_mrp) }
        : null;
    updateSavingsUI(state.autoSavings);

    $("#catalogVersion").textContent = data.catalog_version;
    state.lang = state.lang || "en";
    updateLanguageUI();
    prefetchTTS();
  }

  /* --------------------------------------------------------- field study */
  function previewLiveComparison() {
    if (!state.result) return;
    const raw = $("#privateBill").value.trim();
    if (!raw) {
      updateSavingsUI(state.autoSavings);
      return;
    }
    const val = parseFloat(raw);
    if (!Number.isFinite(val) || val <= 0) {
      updateSavingsUI(state.autoSavings);
      return;
    }
    const pmbjpTotal = Number(state.result.total) || 0;
    const diff = val - pmbjpTotal;
    const pct = (diff / val) * 100;
    updateSavingsUI({
      private_mrp_total: val,
      estimated_savings_amt: diff,
      savings_pct: pct,
      is_estimated_private_mrp: false,
    });
  }

  async function saveFieldStudy() {
    if (!state.result) {
      setStatus($("#fieldStudyStatus"), "Calculate an estimate first.", true);
      return;
    }
    const value = parseFloat($("#privateBill").value);
    if (!Number.isFinite(value) || value <= 0) {
      setStatus($("#fieldStudyStatus"), "Enter the private pharmacy bill in rupees (> 0).", true);
      return;
    }
    if (!state.evaluationId) {
      setStatus($("#fieldStudyStatus"), "Press Confirm & Calculate Savings once, then record the bill.", true);
      return;
    }
    const button = $("#saveFieldStudyBtn");
    button.disabled = true;
    setStatus($("#fieldStudyStatus"), "Updating savings comparison…");
    try {
      const res = await fetch(`/api/evaluation/${state.evaluationId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ private_mrp_total: value }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setStatus($("#fieldStudyStatus"), data.detail || "The bill could not be saved.", true);
        return;
      }
      state.result.savings = data.savings || null;
      state.privateTotal = value;
      updateSavingsUI(state.result.savings);
      setStatus(
        $("#fieldStudyStatus"),
        "Savings comparison updated.",
      );
    } catch {
      setStatus($("#fieldStudyStatus"), "Could not reach the server. Is the app still running?", true);
    } finally {
      button.disabled = false;
    }
  }

  function spokenAmt(val) {
    const rounded = Math.round((Number(val) || 0) * 100) / 100;
    return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(2);
  }

  function syncReadoutsWithSavings(savings) {
    if (!state.result) return;
    const count = Number(state.result.matched_count || 0);
    const total = Number(state.result.total || 0);
    const priv = Number(savings?.private_mrp_total || 0);
    const saved = Number(savings?.estimated_savings_amt || 0);

    if (!count || !savings || priv <= 0 || saved <= 0) {
      if (state.baseReadouts) {
        state.result.readouts = { ...state.baseReadouts };
      }
    } else {
      const enNoun = count === 1 ? "medicine" : "medicines";
      const hiNoun = count === 1 ? "दवाई" : "दवाइयों";
      const knNoun = count === 1 ? "ಔಷಧಿಗೆ" : "ಔಷಧಿಗಳಿಗೆ";
      const tStr = spokenAmt(total);
      const pStr = spokenAmt(priv);
      const sStr = spokenAmt(saved);
      state.result.readouts = {
        en: `Your Jan Aushadhi estimated total for ${count} ${enNoun} is ${tStr} rupees, saving about ${sStr} rupees compared to your ${pStr} rupee medical shop bill. Please check with your doctor or pharmacist before switching any medicine.`,
        hi: `${count} ${hiNoun} के लिए जन औषधि का अनुमानित खर्च ${tStr} रुपये है, जिससे मेडिकल शॉप के ${pStr} रुपये के बिल की तुलना में लगभग ${sStr} रुपये की बचत होती है। कोई भी दवाई बदलने से पहले कृपया अपने डॉक्टर या फ़ार्मासिस्ट से ज़रूर पूछ लें।`,
        kn: `${count} ${knNoun} ಜನ್ ಔಷಧಿ ಅಂದಾಜು ಬೆಲೆ ${tStr} ರೂಪಾಯಿ ಆಗುತ್ತದೆ, ಅಂದರೆ ಮೆಡಿಕಲ್ ಶಾಪ್ ಬಿಲ್ ${pStr} ರೂಪಾಯಿಗಿಂತ ಸುಮಾರು ${sStr} ರೂಪಾಯಿ ಉಳಿತಾಯವಾಗುತ್ತದೆ. ಯಾವುದೇ ಔಷಧಿ ಬದಲಾಯಿಸುವ ಮುನ್ನ ದಯವಿಟ್ಟು ನಿಮ್ಮ ಡಾಕ್ಟರ್ ಅಥವಾ ಫಾರ್ಮಸಿಸ್ಟ್ ಹತ್ತಿರ ಕೇಳಿ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ.`,
      };
    }

    const summary = $("#summaryText");
    if (summary) {
      summary.textContent = state.result.readouts?.[state.lang] || "";
    }
  }

  function updateSavingsUI(savings) {
    const band = $("#savingsBand");
    const pill = $("#savingsHeadlinePill");
    const sourceLabel = $("#privateSourceLabel");
    const sourceBadge = $("#privateSourceBadge");
    const savingsPrivLabel = $("#savingsPrivateLabel");
    const pmbjpTotal = Number(state.result?.total || 0);

    if (!savings || savings.private_mrp_total === null || savings.private_mrp_total === undefined) {
      band.classList.add("is-hidden");
      pill.classList.add("is-hidden");
      if (sourceLabel) sourceLabel.textContent = "Private Pharmacy Bill";
      if (sourceBadge) hide(sourceBadge);
      $("#comparePrivateVal").textContent = "Enter bill below";
      renderCostChart(0, pmbjpTotal);
      syncReadoutsWithSavings(null);
      return;
    }

    const isEstimated = Boolean(savings.is_estimated_private_mrp);
    const privateVal = Number(savings.private_mrp_total) || 0;
    const amount = Number(savings.estimated_savings_amt) || 0;
    const pct = Number(savings.savings_pct) || 0;
    const monthly = amount;
    const annual = amount * 12;

    if (sourceLabel) {
      sourceLabel.textContent = isEstimated
        ? "Estimated branded retail MRP"
        : "Entered private pharmacy bill";
    }
    if (sourceBadge) {
      sourceBadge.textContent = isEstimated
        ? "Estimated branded retail MRP (enter actual bill to override)"
        : "Entered private pharmacy bill";
      sourceBadge.classList.toggle("is-manual", !isEstimated);
      show(sourceBadge);
    }
    if (savingsPrivLabel) {
      savingsPrivLabel.textContent = isEstimated ? "Est. Retail MRP" : "Private Bill";
    }

    $("#comparePrivateVal").textContent = `₹${money.format(privateVal)}`;
    renderCostChart(privateVal, pmbjpTotal);
    syncReadoutsWithSavings(savings);

    const sign = amount < 0 ? "−" : "";
    $("#savingsPrivate").textContent = `₹${money.format(privateVal)}`;
    $("#savingsAmount").textContent = `${sign}₹${money.format(Math.abs(amount))}`;
    $("#savingsMonthly").textContent = `${sign}₹${money.format(Math.abs(monthly))}`;
    $("#savingsAnnual").textContent = `${sign}₹${money.format(Math.abs(annual))}`;
    $("#savingsPct").textContent = `${pct.toFixed(1)}%`;

    $("#savingsPctBadge").textContent = `${pct.toFixed(1)}% (₹${money.format(Math.abs(amount))})`;
    pill.classList.toggle("is-negative", amount < 0);
    pill.classList.remove("is-hidden");

    band.classList.toggle("savings-band--negative", amount < 0);
    band.classList.remove("is-hidden");
  }

  async function recordLanguage() {
    if (!state.evaluationId || !state.result) return;
    try {
      await fetch(`/api/evaluation/${state.evaluationId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ language_used: state.lang }),
      });
    } catch {
      /* logging is best-effort and must never block the readout */
    }
  }

  /* --------------------------------------------------- step 3 accessibility */
  function renderLangButtons() {
    const container = $("#langButtons");
    container.innerHTML = [
      { code: "en", label: "English", native: "Read in English" },
      { code: "hi", label: "हिंदी", native: "Hindi" },
      { code: "kn", label: "ಕನ್ನಡ", native: "Kannada" },
    ].map((lang) => `
      <button type="button" class="lang-btn" data-lang="${lang.code}"
              aria-pressed="${lang.code === state.lang}" lang="${lang.code}">
        <strong>${lang.label}</strong><span>${lang.native}</span>
      </button>`).join("");
  }

  function updateLanguageUI() {
    document.documentElement.lang = state.lang || "en";
    document.querySelectorAll("[data-lang]").forEach((button) => {
      const active = button.dataset.lang === state.lang;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-pressed", String(active));
    });

    const dict = UI_TRANSLATIONS[state.lang] || UI_TRANSLATIONS.en;
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.dataset.i18n;
      if (dict[key]) el.textContent = dict[key];
    });

    document.querySelectorAll("[data-store-finder-label]").forEach((el) => {
      el.textContent =
        state.result?.store_finder_labels?.[state.lang] ||
        STORE_FINDER_FALLBACK[state.lang] ||
        STORE_FINDER_FALLBACK.en;
    });

    const summary = $("#summaryText");
    if (state.result) {
      summary.textContent = state.result.readouts?.[state.lang] || "";
      summary.setAttribute("lang", state.lang);
      const disclaimerEl = $("#resultDisclaimer");
      if (disclaimerEl) {
        const disclaimerText = state.result.disclaimers?.[state.lang] || state.result.disclaimers?.en || "";
        disclaimerEl.innerHTML =
          `<strong>${esc(LANG_LABELS[state.lang])}</strong>` +
          esc(disclaimerText);
      }
      const footerEl = $("#footerDisclaimer");
      if (footerEl) footerEl.textContent = state.result.disclaimers?.en || "";
      recordLanguage();
      prefetchTTS();
    }
  }

  function ttsCacheKey(lang, gender, text) {
    return `${lang}:${gender}:${text}`;
  }

  function prefetchTTS() {
    if (!state.result) return;
    const lang = state.lang || "en";
    const gender = state.voiceGender || "female";
    const text = state.result.readouts?.[lang];
    if (!text) return;
    const key = ttsCacheKey(lang, gender, text);
    if (state.ttsCache.has(key) || state.ttsPrefetch.has(key)) return;
    const p = fetch("/api/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, lang, voice_gender: gender }),
    })
      .then((res) => (res.ok ? res.blob() : null))
      .then((blob) => {
        if (blob && blob.size) state.ttsCache.set(key, blob);
        return blob;
      })
      .catch(() => null)
      .finally(() => {
        state.ttsPrefetch.delete(key);
      });
    state.ttsPrefetch.set(key, p);
  }

  function setSpeakingActive(active) {
    if (active) show($("#stickyStopBtn"));
    else hide($("#stickyStopBtn"));
  }

  async function playAudioBlob(blob, reqId) {
    if (reqId !== state.ttsRequestId || !blob || !blob.size) return false;
    state.audioUrl = URL.createObjectURL(blob);
    state.audio = new Audio(state.audioUrl);
    state.audio.addEventListener("ended", () => {
      if (reqId !== state.ttsRequestId) return;
      setSpeakingActive(false);
      setStatus($("#ttsStatus"), "Finished reading.");
    });
    state.audio.addEventListener("error", () => {
      if (reqId !== state.ttsRequestId) return;
      browserSpeak(state.result?.readouts?.[state.lang] || "", "Switching to browser Indian voice.", reqId);
    });
    await state.audio.play();
    if (reqId !== state.ttsRequestId) {
      state.audio?.pause();
      return false;
    }
    const accentLabel = state.voiceGender === "male" ? "Indian Male" : "Indian Female";
    setStatus($("#ttsStatus"), `Playing summary in ${LANG_LABELS[state.lang]} (${accentLabel} voice).`);
    return true;
  }

  async function speakSummary() {
    if (!state.result) {
      setStatus($("#ttsStatus"), "Calculate an estimate first.", true);
      return;
    }
    const text = state.result.readouts?.[state.lang];
    if (!text) {
      setStatus($("#ttsStatus"), "No summary text is available for this language.", true);
      return;
    }

    stopSpeaking(false);
    const reqId = state.ttsRequestId;
    const gender = state.voiceGender || "female";
    const key = ttsCacheKey(state.lang, gender, text);

    // 1) Instant playback if already pre-fetched or cached
    const cachedBlob = state.ttsCache.get(key);
    if (cachedBlob) {
      setSpeakingActive(true);
      await playAudioBlob(cachedBlob, reqId);
      return;
    }

    // 2) Instant local Indian browser voice if available (0 ms wait!)
    if ("speechSynthesis" in window) {
      const voices = window.speechSynthesis.getVoices();
      const localIndian = pickIndianBrowserVoice(voices, state.lang);
      if (localIndian && (localIndian.lang || "").replace("_", "-").toLowerCase() === (VOICE_LOCALE[state.lang] || "en-IN").toLowerCase()) {
        setSpeakingActive(true);
        browserSpeak(text, "", reqId);
        prefetchTTS();
        return;
      }
    }

    // 3) Reuse in-flight prefetch or fetch neural Indian voice from /api/tts
    const controller = new AbortController();
    state.ttsAbort = controller;
    setStatus($("#ttsStatus"), "Preparing audio summary…");
    setSpeakingActive(true);
    try {
      let blob = null;
      if (state.ttsPrefetch.has(key)) {
        blob = await state.ttsPrefetch.get(key);
      } else {
        const res = await fetch("/api/tts", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          signal: controller.signal,
          body: JSON.stringify({ text, lang: state.lang, voice_gender: gender }),
        });
        if (reqId !== state.ttsRequestId) return;
        if (res.ok) {
          blob = await res.blob();
          if (blob && blob.size) state.ttsCache.set(key, blob);
        }
      }
      if (reqId !== state.ttsRequestId) return;
      if (blob && blob.size) {
        await playAudioBlob(blob, reqId);
        return;
      }
      browserSpeak(text, "Using browser Indian voice.", reqId);
    } catch (err) {
      if (err?.name === "AbortError" || reqId !== state.ttsRequestId) return;
      browserSpeak(text, "Using browser Indian voice.", reqId);
    }
  }

  function pickIndianBrowserVoice(voices, langCode) {
    const targetLocale = (VOICE_LOCALE[langCode] || "en-IN").toLowerCase();
    const normLang = (v) => (v.lang || "").replace("_", "-").toLowerCase();

    const exact = voices.filter((v) => normLang(v) === targetLocale);
    if (exact.length) {
      const genderHint = state.voiceGender === "male"
        ? /prabhat|ravi|madhur|gagan|hemant|rishi|male/i
        : /neerja|heera|swara|sapna|veena|lekha|kalpana|female/i;
      return exact.find((v) => genderHint.test(v.name)) || exact[0];
    }

    const indianNamed = voices.find(
      (v) =>
        normLang(v).endsWith("-in") ||
        /india|neerja|prabhat|ravi|heera|swara|madhur|sapna|gagan|veena|rishi|lekha|google हिन्दी/i.test(v.name),
    );
    if (langCode === "en" && indianNamed) return indianNamed;

    return voices.find((v) => normLang(v).startsWith(langCode)) || null;
  }

  function browserSpeak(text, reason, reqId = state.ttsRequestId) {
    if (reqId !== state.ttsRequestId) return;
    if (!("speechSynthesis" in window)) {
      setSpeakingActive(false);
      setStatus(
        $("#ttsStatus"),
        `${reason || "Offline."} Browser speech is unsupported here; read the summary on screen.`,
        true,
      );
      return;
    }
    try {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = VOICE_LOCALE[state.lang] || "en-IN";
      utterance.rate = 0.94;
      const voices = window.speechSynthesis.getVoices();
      const chosen = pickIndianBrowserVoice(voices, state.lang);
      if (chosen) {
        utterance.voice = chosen;
        utterance.lang = chosen.lang || utterance.lang;
      } else if (voices.length > 0 && state.lang === "kn") {
        setSpeakingActive(false);
        setStatus(
          $("#ttsStatus"),
          "Offline and this device lacks a local Kannada voice. Please read the Kannada summary above.",
          true,
        );
        return;
      }
      utterance.onend = () => {
        setSpeakingActive(false);
        setStatus($("#ttsStatus"), "Finished reading.");
      };
      window.speechSynthesis.speak(utterance);
      const prefix = reason ? `${reason} ` : "";
      const voiceInfo = chosen ? ` · ${chosen.name}` : "";
      setStatus($("#ttsStatus"), `${prefix}Playing (${LANG_LABELS[state.lang]}${voiceInfo}).`);
    } catch (err) {
      console.error("Browser speechSynthesis failed:", err);
      setSpeakingActive(false);
      setStatus($("#ttsStatus"), "Browser blocked audio playback. Please read the summary on screen.", true);
    }
  }

  function stopSpeaking(updateMessage = true) {
    state.ttsRequestId += 1;
    if (state.ttsAbort) {
      state.ttsAbort.abort();
      state.ttsAbort = null;
    }
    if (state.audio) {
      state.audio.pause();
      state.audio = null;
    }
    if (state.audioUrl) {
      URL.revokeObjectURL(state.audioUrl);
      state.audioUrl = null;
    }
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    setSpeakingActive(false);
    if (updateMessage) setStatus($("#ttsStatus"), "Stopped.");
  }

  /* -------------------------------------------------------- counter slip */
  function openSlip() {
    if (!state.result) {
      setStatus($("#ttsStatus"), "Calculate an estimate before generating a slip.", true);
      return;
    }
    $("#slipContent").innerHTML = slipHTML(state.result);
    const overlay = $("#slipOverlay");
    overlay.classList.add("is-open");
    overlay.setAttribute("aria-hidden", "false");
    $("#closeSlipBtn").focus();
  }

  function closeSlip() {
    const overlay = $("#slipOverlay");
    overlay.classList.remove("is-open");
    overlay.setAttribute("aria-hidden", "true");
  }

  function slipHTML(data) {
    const rows = data.matched.map((row) => `
      <tr>
        <td class="mono">#${esc(row.drug_code)}</td>
        <td>${esc(row.generic_name)}</td>
        <td class="num mono">${esc(row.requested_qty)}</td>
        <td class="num mono">${esc(row.packs_needed)}</td>
        <td class="num mono">₹${money.format(row.line_subtotal)}</td>
      </tr>`).join("");

    const unmatched = data.unmatched.length
      ? `<p class="slip__notice"><strong>Not included (needs verification):</strong> ${data.unmatched
          .map((row) => esc(row.input_name))
          .join(", ")}</p>`
      : "";

    const localDisclaimer = data.disclaimers?.[state.lang] || "";
    const englishDisclaimer = data.disclaimers?.en || "";
    const extra = state.lang !== "en" && localDisclaimer
      ? `<p lang="${state.lang}">${esc(localDisclaimer)}</p>`
      : "";

    return `
      <div class="slip">
        <div class="slip__brand">
          <h2 id="slipTitle">Jan Aushadhi · PMBJP Counter Slip</h2>
          <p>Estimated generic medicine list</p>
        </div>
        <div class="slip__meta">
          <span>Catalogue: <strong class="mono">${esc(data.catalog_version)}</strong></span>
          <span>Items included: <strong class="mono">${esc(data.matched_count)}</strong></span>
          <span>Created: ${esc(new Date().toLocaleString("en-IN"))}</span>
        </div>
        <table>
          <thead>
            <tr>
              <th scope="col">Code</th>
              <th scope="col">PMBJP generic name</th>
              <th scope="col" class="num">Qty</th>
              <th scope="col" class="num">Packs</th>
              <th scope="col" class="num">Est. cost</th>
            </tr>
          </thead>
          <tbody>${rows || '<tr><td colspan="5">No matched items.</td></tr>'}</tbody>
        </table>
        <div class="slip__total">
          <span>Estimated PMBJP total</span>
          <span>₹${money.format(data.total)}</span>
        </div>
        ${unmatched}
        <p class="slip__notice">
          Prices are indicative PMBJP MRPs for the catalogue version above. Actual stock, price and
          pack may differ at the store; please confirm with your Jan Aushadhi pharmacist.
        </p>
        <p class="slip__footer">
          Jan Aushadhi Seva · PMBJP Price &amp; Store Finder
        </p>
      </div>`;
  }

  /* ---------------------------------------------- Jan Aushadhi Store Map */
  function openStoreMap() {
    const overlay = $("#storeMapOverlay");
    if (!overlay) return;
    overlay.classList.add("is-open");
    overlay.setAttribute("aria-hidden", "false");
    initIcons();
    setTimeout(() => {
      if (state.leafletMap) state.leafletMap.invalidateSize();
    }, 120);
    if (!$("#storeList").children.length) {
      locateUserAndLoadStores();
    }
  }

  function closeStoreMap() {
    const overlay = $("#storeMapOverlay");
    if (!overlay) return;
    overlay.classList.remove("is-open");
    overlay.setAttribute("aria-hidden", "true");
  }

  function locateUserAndLoadStores() {
    const statusEl = $("#mapStatus");
    if (!("geolocation" in navigator)) {
      setStatus(statusEl, "Location is not supported in this browser. Enter a city or PIN code above.", true);
      return;
    }
    setStatus(statusEl, "Detecting your location to find nearest Jan Aushadhi stores…");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        fetchNearbyStores(pos.coords.latitude, pos.coords.longitude);
      },
      () => {
        setStatus(
          statusEl,
          "Location permission declined. Enter your city, area, or 6-digit PIN code above to search.",
          true,
        );
      },
      { enableHighAccuracy: false, timeout: 8000, maximumAge: 120000 },
    );
  }

  function haversineKm(lat1, lon1, lat2, lon2) {
    const r = 6371.0;
    const toRad = (d) => (d * Math.PI) / 180;
    const p1 = toRad(lat1);
    const p2 = toRad(lat2);
    const dp = toRad(lat2 - lat1);
    const dl = toRad(lon2 - lon1);
    const a =
      Math.sin(dp / 2) ** 2 +
      Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
    return Math.round(2 * r * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a)) * 100) / 100;
  }
  function renderStoreResults(data) {
    const statusEl = $("#mapStatus");
    const listEl = $("#storeList") || $("#mapStoreList");
    const lat = data?.lat != null ? Number(data.lat) : NaN;
    const lon = data?.lon != null ? Number(data.lon) : NaN;
    const hasCoords = !Number.isNaN(lat) && !Number.isNaN(lon);
    const stores = Array.isArray(data?.stores) ? data.stores : [];
    const gmapsUrl =
      data?.google_maps_url ||
      (hasCoords
        ? `https://www.google.com/maps/search/Jan+Aushadhi+Kendra/@${lat.toFixed(6)},${lon.toFixed(6)},14z`
        : "https://www.google.com/maps/search/Jan+Aushadhi+Kendra+near+me");

    const headerGmapsLink = $("#mapGoogleLink");
    if (headerGmapsLink) headerGmapsLink.href = gmapsUrl;

    if (typeof window.L !== "undefined" && hasCoords) {
      const mapEl = $("#storeMapCanvas") || $("#storeMap") || $("#map");
      if (mapEl) {
        if (!state.leafletMap) {
          state.leafletMap = window.L.map(mapEl).setView([lat, lon], 13);
          window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
            attribution: "&copy; OpenStreetMap contributors",
          }).addTo(state.leafletMap);
        } else {
          state.leafletMap.setView([lat, lon], 13);
        }
        if (state.leafletLayer) {
          state.leafletLayer.clearLayers();
        } else {
          state.leafletLayer = window.L.layerGroup().addTo(state.leafletMap);
        }
        window.L.circleMarker([lat, lon], {
          radius: 7,
          color: "#2563eb",
          fillColor: "#3b82f6",
          fillOpacity: 0.9,
        })
          .bindPopup("Search location")
          .addTo(state.leafletLayer);

        stores.forEach((s) => {
          const sLat = Number(s.lat);
          const sLon = Number(s.lon);
          if (Number.isNaN(sLat) || Number.isNaN(sLon)) return;
          window.L.marker([sLat, sLon])
            .bindPopup(`<strong>${esc(s.name || "Pharmacy")}</strong>${s.address ? `<br>${esc(s.address)}` : ""}`)
            .addTo(state.leafletLayer);
        });
        setTimeout(() => state.leafletMap?.invalidateSize?.(), 150);
      }
    }

    if (stores.length === 0) {
      setStatus(
        statusEl,
        data?.reason || "Live map directory is busy right now. Use Open in Google Maps above.",
        true,
      );
      if (listEl) {
        listEl.innerHTML = `
          <article class="store-item">
            <div class="store-item__top">
              <strong>Open Google Maps for Jan Aushadhi Kendras</strong>
            </div>
            <p class="store-item__addr">Google Maps has the most complete directory of PMBJP Jan Aushadhi stores in India.</p>
            <div class="store-item__actions">
              <a class="btn btn-primary btn-sm" href="${esc(gmapsUrl)}" target="_blank" rel="noopener noreferrer">Open Google Maps</a>
            </div>
          </article>
        `;
      }
      return;
    }

    const locSuffix = data?.location_label ? ` near ${data.location_label}` : "";
    setStatus(statusEl, `Found ${stores.length} nearby store${stores.length === 1 ? "" : "s"}${locSuffix}.`);
    if (listEl) {
      listEl.innerHTML = stores
        .map((s) => {
          const dist = s.distance_km != null ? `${Number(s.distance_km).toFixed(1)} km` : "";
          const sLat = Number(s.lat);
          const sLon = Number(s.lon);
          const dirUrl =
            s.directions_url ||
            (!Number.isNaN(sLat) && !Number.isNaN(sLon)
              ? `https://www.google.com/maps/dir/?api=1&destination=${sLat},${sLon}`
              : gmapsUrl);
          const pmbjpClass = s.is_jan_aushadhi ? " store-item--pmbjp" : "";
          const badge = s.category || (s.is_jan_aushadhi ? "Jan Aushadhi / Generic Store" : "Pharmacy / Medical Store");
          return `
            <article class="store-item${pmbjpClass}">
              <div class="store-item__top">
                <strong>${esc(s.name || "Pharmacy")}</strong>
                ${dist ? `<span class="store-item__dist">${esc(dist)}</span>` : ""}
              </div>
              <span class="store-item__badge">${esc(badge)}</span>
              ${s.address ? `<p class="store-item__addr">${esc(s.address)}</p>` : ""}
              <div class="store-item__actions">
                <a class="btn btn-secondary btn-sm" href="${esc(dirUrl)}" target="_blank" rel="noopener noreferrer">Directions</a>
              </div>
            </article>
          `;
        })
        .join("");
    }
  }

  async function fetchNearbyStores(lat, lon) {
    const statusEl = $("#mapStatus");
    const radiusM = 8000;
    const gmapsUrl = `https://www.google.com/maps/search/Jan+Aushadhi+Kendra/@${Number(lat).toFixed(6)},${Number(lon).toFixed(6)},14z`;
    const janAushadhiRe = /(?:jan\s*aushadhi|janaushadhi|pmbjp|bppi|pradhan\s*mantri|generic\s*med)/i;

    setStatus(statusEl, "Searching for nearby Jan Aushadhi Kendras and pharmacies…");

    const overpassQuery =
      `[out:json][timeout:15];(` +
      `node["amenity"="pharmacy"](around:${radiusM},${lat},${lon});` +
      `way["amenity"="pharmacy"](around:${radiusM},${lat},${lon});` +
      `node["shop"="chemist"](around:${radiusM},${lat},${lon});` +
      `);out center 150;`;

    const fetchNominatimStores = async (query, delta = 0.08) => {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 7000);
      try {
        const viewbox = `${(Number(lon) - delta).toFixed(4)},${(Number(lat) + delta).toFixed(4)},${(Number(lon) + delta).toFixed(4)},${(Number(lat) - delta).toFixed(4)}`;
        const nomUrl =
          `https://nominatim.openstreetmap.org/search?` +
          new URLSearchParams({
            q: query,
            format: "json",
            countrycodes: "in",
            bounded: "1",
            viewbox,
            limit: "20",
          });
        const res = await fetch(nomUrl, {
          headers: { Accept: "application/json" },
          signal: controller.signal,
        });
        if (!res.ok) return [];
        const rows = await res.json().catch(() => null);
        if (!Array.isArray(rows)) return [];
        return rows
          .map((r) => {
            const sLat = Number(r.lat);
            const sLon = Number(r.lon);
            if (Number.isNaN(sLat) || Number.isNaN(sLon)) return null;
            const rawName = String(r.name || r.display_name?.split(",")[0] || "Pharmacy").trim();
            const isJanAushadhi = janAushadhiRe.test(String(r.display_name || rawName)) || /jan\s*aushadhi/i.test(query);
            return {
              name: rawName,
              lat: sLat,
              lon: sLon,
              distance_km: haversineKm(Number(lat), Number(lon), sLat, sLon),
              address: String(r.display_name || "Address not listed on OpenStreetMap"),
              is_jan_aushadhi: isJanAushadhi,
              category: isJanAushadhi ? "Jan Aushadhi / Generic Store" : "Pharmacy / Medical Store",
              directions_url: `https://www.google.com/maps/dir/?api=1&destination=${sLat.toFixed(6)},${sLon.toFixed(6)}`,
            };
          })
          .filter(Boolean);
      } catch {
        return [];
      } finally {
        clearTimeout(timer);
      }
    };

    const mergeAndSortStores = (lists) => {
      const seen = new Set();
      const merged = [];
      for (const list of lists) {
        for (const s of list) {
          const key = `${String(s.name || "").toLowerCase()}:${Number(s.lat).toFixed(4)}:${Number(s.lon).toFixed(4)}`;
          if (seen.has(key)) continue;
          seen.add(key);
          merged.push(s);
        }
      }
      merged.sort(
        (a, b) =>
          (a.is_jan_aushadhi ? 0 : 1) - (b.is_jan_aushadhi ? 0 : 1) ||
          a.distance_km - b.distance_km ||
          a.name.localeCompare(b.name),
      );
      return merged.slice(0, 30);
    };

    // Kick off Nominatim "jan aushadhi" lookup in parallel so Kendras appear even if Overpass caps at 150 pharmacies
    const janAushadhiPromise = fetchNominatimStores("jan aushadhi", 0.09);

    const endpoints = [
      "https://overpass-api.de/api/interpreter",
      "https://overpass.private.coffee/api/interpreter",
      "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
      "https://overpass.kumi.systems/api/interpreter",
    ];

    // 1. Try Overpass directly from the browser (avoids Render IPv6/network blocks)
    for (const endpoint of endpoints) {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 15000);
      try {
        const res = await fetch(endpoint, {
          method: "POST",
          headers: {
            "Content-Type": "application/x-www-form-urlencoded",
            Accept: "application/json",
          },
          body: new URLSearchParams({ data: overpassQuery }),
          signal: controller.signal,
        });
        if (!res.ok) continue;

        const raw = await res.text();
        if (!raw.trim()) continue;
        const json = JSON.parse(raw);
        const elements = Array.isArray(json?.elements) ? json.elements : [];

        const seen = new Set();
        const stores = [];
        for (const el of elements) {
          const tags = el.tags || {};
          const center = el.center || {};
          const sLat = el.lat != null ? Number(el.lat) : center.lat != null ? Number(center.lat) : null;
          const sLon = el.lon != null ? Number(el.lon) : center.lon != null ? Number(center.lon) : null;
          if (sLat == null || sLon == null || Number.isNaN(sLat) || Number.isNaN(sLon)) continue;

          const name = String(tags.name || tags.operator || tags.brand || "Medical Store / Pharmacy").trim();
          const dedupeKey = `${name.toLowerCase()}:${sLat.toFixed(4)}:${sLon.toFixed(4)}`;
          if (seen.has(dedupeKey)) continue;
          seen.add(dedupeKey);

          const addrParts = [
            tags["addr:housename"],
            tags["addr:street"],
            tags["addr:suburb"] || tags["addr:neighbourhood"],
            tags["addr:city"] || tags["addr:town"],
            tags["addr:postcode"],
          ].filter((p) => p && String(p).trim());

          const combinedText = [tags.name, tags.operator, tags.brand, tags.description]
            .map((v) => String(v || ""))
            .join(" ");
          const isJanAushadhi = janAushadhiRe.test(combinedText);

          stores.push({
            name,
            lat: sLat,
            lon: sLon,
            distance_km: haversineKm(Number(lat), Number(lon), sLat, sLon),
            address: addrParts.length ? addrParts.join(", ") : "Address not listed on OpenStreetMap",
            phone: tags.phone || tags["contact:phone"] || "",
            opening_hours: tags.opening_hours || "",
            is_jan_aushadhi: isJanAushadhi,
            category: isJanAushadhi ? "Jan Aushadhi / Generic Store" : "Pharmacy / Medical Store",
            directions_url: `https://www.google.com/maps/dir/?api=1&destination=${sLat.toFixed(6)},${sLon.toFixed(6)}`,
          });
        }

        const janStores = await janAushadhiPromise;
        const mergedStores = mergeAndSortStores([janStores, stores]);

        renderStoreResults({
          lat: Number(lat),
          lon: Number(lon),
          stores: mergedStores,
          fallback: false,
          google_maps_url: gmapsUrl,
        });
        return;
      } catch {
        // Try next Overpass mirror
      } finally {
        clearTimeout(timer);
      }
    }

    // 2. Fallback to Nominatim bounded search if all Overpass mirrors are busy
    try {
      const [janStores, pharmacyStores] = await Promise.all([
        janAushadhiPromise,
        fetchNominatimStores("pharmacy", 0.06),
      ]);
      const mergedStores = mergeAndSortStores([janStores, pharmacyStores]);
      if (mergedStores.length > 0) {
        renderStoreResults({
          lat: Number(lat),
          lon: Number(lon),
          stores: mergedStores,
          fallback: false,
          google_maps_url: gmapsUrl,
        });
        return;
      }
    } catch {
      // Fall back to backend endpoint
    }

    // 3. Fallback to your backend endpoint if browser Overpass & Nominatim are unreachable
    try {
      const res = await fetch(
        `/api/stores/nearby?lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}&radius=${radiusM}`,
      );
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      renderStoreResults(data);
    } catch {
      renderStoreResults({
        lat: Number(lat),
        lon: Number(lon),
        stores: [],
        fallback: true,
        reason: "Could not load live store directory. Use Open in Google Maps above.",
        google_maps_url: gmapsUrl,
      });
    }
  }

 async function searchStoresByArea() {
    const q = ($("#mapSearchInput")?.value || "").trim();
    const statusEl = $("#mapStatus");
    if (!q) {
      setStatus(statusEl, "Enter a city, area, or PIN code first.", true);
      return;
    }
    const gmapsFallbackUrl = `https://www.google.com/maps/search/Jan+Aushadhi+Kendra+near+${encodeURIComponent(q)}`;
    setStatus(statusEl, `Searching near “${q}”…`);

    // 1. Geocode directly from the browser via OpenStreetMap Nominatim
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 8000);
    try {
      const url =
        `https://nominatim.openstreetmap.org/search?` +
        new URLSearchParams({
          q,
          format: "json",
          countrycodes: "in",
          limit: "1",
        });
      const res = await fetch(url, {
        headers: { Accept: "application/json" },
        signal: controller.signal,
      });
      if (res.ok) {
        const rows = await res.json().catch(() => null);
        if (Array.isArray(rows) && rows.length > 0) {
          const lat = Number(rows[0].lat);
          const lon = Number(rows[0].lon);
          if (!Number.isNaN(lat) && !Number.isNaN(lon)) {
            await fetchNearbyStores(lat, lon);
            return;
          }
        }
        if (Array.isArray(rows)) {
          renderStoreResults({
            lat: null,
            lon: null,
            stores: [],
            fallback: true,
            reason: `Could not find “${q}” in India. Try a city name or 6-digit PIN code.`,
            google_maps_url: gmapsFallbackUrl,
          });
          return;
        }
      }
    } catch {
      // Fall back to backend if Nominatim is unreachable or returned non-JSON
    } finally {
      clearTimeout(timer);
    }

    // 2. Fallback to backend search
    try {
      const res = await fetch(`/api/stores/search?q=${encodeURIComponent(q)}&radius=8000`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      renderStoreResults(data);
    } catch {
      renderStoreResults({
        lat: null,
        lon: null,
        stores: [],
        fallback: true,
        reason: "Could not search that area right now. Use Open in Google Maps above.",
        google_maps_url: gmapsFallbackUrl,
      });
    }
  }

  function initFirebaseIfConfigured() {
    if (!state.firebaseConfig || !window.firebase || state.firebaseAuth) return;
    try {
      if (!window.firebase.apps.length) {
        window.firebase.initializeApp(state.firebaseConfig);
      }
      state.firebaseAuth = window.firebase.auth();
    } catch (err) {
      console.warn("Firebase init skipped:", err);
    }
  }

  async function completeFirebaseSession(firebaseUser) {
    const idToken = await firebaseUser.getIdToken();
    const res = await fetch("/api/auth/firebase", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id_token: idToken }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || "Firebase session verification failed.");
    }
    state.user = data.user;
    renderAuthHeader();
    closeAuthModal();
  }

  async function handleGoogleSignIn() {
    initFirebaseIfConfigured();
    if (state.firebaseAuth) {
      setStatus($("#authStatus"), "Opening Google sign-in…");
      try {
        const provider = new window.firebase.auth.GoogleAuthProvider();
        const cred = await state.firebaseAuth.signInWithPopup(provider);
        await completeFirebaseSession(cred.user);
      } catch (err) {
        setStatus($("#authStatus"), err?.message || "Google sign-in cancelled.", true);
      }
      return;
    }
    if (!state.googleConfigured) {
      setStatus(
        $("#authStatus"),
        "Attach firebase-config.json in the project folder to enable Google & SMS OTP login, or use Email / Demo OTP below.",
        true,
      );
      return;
    }
    window.location.href = "/api/auth/google/start";
  }

  function renderAuthHeader() {
    const label = $("#authHeaderLabel");
    const savedBtn = $("#savedRxHeaderBtn");
    if (state.user) {
      if (label) label.textContent = state.user.name || "Account";
      if (savedBtn) show(savedBtn);
    } else {
      if (label) label.textContent = "Sign In";
      if (savedBtn) hide(savedBtn);
    }
  }

  function openAuthModal() {
    const overlay = $("#authOverlay");
    if (!overlay) return;
    if (state.user) {
      hide($("#authFormsView"));
      show($("#authSignedInView"));
      $("#authProfileName").textContent = state.user.name || "User";
      $("#authProfileMeta").textContent = [state.user.email, state.user.phone].filter(Boolean).join(" · ");
    } else {
      show($("#authFormsView"));
      hide($("#authSignedInView"));
      setStatus($("#authStatus"), "");
    }
    overlay.classList.add("is-open");
    overlay.setAttribute("aria-hidden", "false");
  }

  function closeAuthModal() {
    const overlay = $("#authOverlay");
    if (!overlay) return;
    overlay.classList.remove("is-open");
    overlay.setAttribute("aria-hidden", "true");
  }

  function switchAuthTab(tab) {
    document.querySelectorAll("[data-auth-tab]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.authTab === tab);
    });
    if (tab === "phone") {
      hide($("#emailAuthForm"));
      show($("#phoneAuthForm"));
    } else {
      show($("#emailAuthForm"));
      hide($("#phoneAuthForm"));
    }
    setStatus($("#authStatus"), "");
  }

  function toggleRegisterMode() {
    state.isRegisterMode = !state.isRegisterMode;
    if (state.isRegisterMode) {
      show($("#emailNameGroup"));
      show($("#emailPhoneGroup"));
      $("#emailSubmitBtn").textContent = "Create Account";
      $("#toggleRegisterBtn").textContent = "Already have an account? Sign In";
    } else {
      hide($("#emailNameGroup"));
      hide($("#emailPhoneGroup"));
      $("#emailSubmitBtn").textContent = "Sign In";
      $("#toggleRegisterBtn").textContent = "New user? Create account";
    }
    setStatus($("#authStatus"), "");
  }

  async function handleEmailAuthSubmit(event) {
    event.preventDefault();
    const email = ($("#authEmail").value || "").trim();
    const password = $("#authPassword").value || "";
    const name = ($("#authName").value || "").trim();

    initFirebaseIfConfigured();
    if (state.firebaseAuth) {
      setStatus($("#authStatus"), "Signing in via Firebase…");
      try {
        let cred;
        if (state.isRegisterMode) {
          cred = await state.firebaseAuth.createUserWithEmailAndPassword(email, password);
          if (name && cred.user?.updateProfile) {
            await cred.user.updateProfile({ displayName: name });
          }
        } else {
          cred = await state.firebaseAuth.signInWithEmailAndPassword(email, password);
        }
        await completeFirebaseSession(cred.user);
      } catch (err) {
        setStatus($("#authStatus"), err?.message || "Firebase authentication failed.", true);
      }
      return;
    }

    const endpoint = state.isRegisterMode ? "/api/auth/register" : "/api/auth/login";
    const body = state.isRegisterMode
      ? {
          name,
          email,
          password,
          phone: ($("#authRegPhone").value || "").trim(),
        }
      : { email, password };
    setStatus($("#authStatus"), "Please wait…");
    try {
      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setStatus($("#authStatus"), data.detail || "Authentication failed.", true);
        return;
      }
      state.user = data.user;
      renderAuthHeader();
      closeAuthModal();
    } catch {
      setStatus($("#authStatus"), "Could not reach server.", true);
    }
  }

  function normalizeIndianPhone(raw) {
    const digits = String(raw || "").replace(/\D/g, "");
    if (digits.length === 10) return `+91${digits}`;
    if (digits.length === 12 && digits.startsWith("91")) return `+${digits}`;
    return digits.length >= 10 ? `+${digits}` : "";
  }

  async function handleSendOtp() {
    const phone = ($("#authPhone").value || "").trim();
    initFirebaseIfConfigured();
    if (state.firebaseAuth) {
      const e164 = normalizeIndianPhone(phone);
      if (!e164) {
        setStatus($("#authStatus"), "Enter a valid 10-digit Indian mobile number.", true);
        return;
      }
      setStatus($("#authStatus"), "Sending Firebase SMS OTP…");
      try {
        if (!state.fbRecaptcha) {
          state.fbRecaptcha = new window.firebase.auth.RecaptchaVerifier("recaptchaContainer", {
            size: "invisible",
          });
        }
        state.fbConfirmation = await state.firebaseAuth.signInWithPhoneNumber(e164, state.fbRecaptcha);
        show($("#otpStepGroup"));
        show($("#verifyOtpBtn"));
        setStatus($("#authStatus"), `SMS OTP sent to ${e164}.`);
      } catch (err) {
        setStatus($("#authStatus"), err?.message || "Could not send Firebase SMS OTP.", true);
      }
      return;
    }

    setStatus($("#authStatus"), "Sending OTP…");
    try {
      const res = await fetch("/api/auth/phone/send-otp", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ phone }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setStatus($("#authStatus"), data.detail || "Could not send OTP.", true);
        return;
      }
      show($("#otpStepGroup"));
      show($("#verifyOtpBtn"));
      const otpHint = data.demo_otp ? ` Demo OTP: ${data.demo_otp}` : "";
      setStatus($("#authStatus"), `OTP sent to ${data.phone}.${otpHint}`);
    } catch {
      setStatus($("#authStatus"), "Could not send OTP.", true);
    }
  }

  async function handleVerifyOtp(event) {
    event.preventDefault();
    const phone = ($("#authPhone").value || "").trim();
    const otp = ($("#authOtp").value || "").trim();
    const name = ($("#authOtpName").value || "").trim();

    if (state.firebaseAuth && state.fbConfirmation) {
      setStatus($("#authStatus"), "Verifying Firebase OTP…");
      try {
        const cred = await state.fbConfirmation.confirm(otp);
        if (name && cred.user?.updateProfile) {
          await cred.user.updateProfile({ displayName: name });
        }
        await completeFirebaseSession(cred.user);
      } catch (err) {
        setStatus($("#authStatus"), err?.message || "Invalid Firebase OTP.", true);
      }
      return;
    }

    setStatus($("#authStatus"), "Verifying OTP…");
    try {
      const res = await fetch("/api/auth/phone/verify-otp", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ phone, otp, name }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setStatus($("#authStatus"), data.detail || "OTP verification failed.", true);
        return;
      }
      state.user = data.user;
      renderAuthHeader();
      closeAuthModal();
    } catch {
      setStatus($("#authStatus"), "Verification failed.", true);
    }
  }

  async function handleLogout() {
    if (state.firebaseAuth) {
      await state.firebaseAuth.signOut().catch(() => {});
    }
    await fetch("/api/auth/logout", { method: "POST" }).catch(() => {});
    state.user = null;
    renderAuthHeader();
    closeAuthModal();
  }

  async function saveCurrentPrescription() {
    if (!state.user) {
      openAuthModal();
      setStatus($("#authStatus"), "Sign in to save this prescription to your account.");
      return;
    }
    if (!state.result || !state.items.length) return;
    const title = `Rx (${state.result.matched_count || state.items.length} items) · ₹${money.format(state.result.total || 0)}`;
    try {
      const res = await fetch("/api/prescriptions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title,
          items: state.items.filter((i) => (i.name || "").trim()).map((i) => ({
            name: i.name,
            strength: i.strength || "",
            quantity: i.quantity || 1,
            confirmed_code: i.confirmed_code || "",
          })),
          pmbjp_total: state.result.total || 0,
          private_total: state.privateTotal || state.result.estimated_private_total || null,
        }),
      });
      if (res.ok) {
        setStatus($("#calcStatus"), "Prescription saved to your account.");
      }
    } catch {
      /* ignore */
    }
  }

  async function openSavedRxModal() {
    const overlay = $("#savedRxOverlay");
    const listEl = $("#savedRxList");
    if (!overlay || !listEl) return;
    overlay.classList.add("is-open");
    overlay.setAttribute("aria-hidden", "false");
    listEl.innerHTML = '<p class="tiny">Loading saved prescriptions…</p>';
    try {
      const res = await fetch("/api/prescriptions");
      const data = await res.json();
      const items = data.items || [];
      if (!items.length) {
        listEl.innerHTML = '<p class="tiny">No saved prescriptions yet. Calculate an estimate and click Save Prescription.</p>';
        return;
      }
      listEl.innerHTML = items.map((rx) => `
        <article class="store-item">
          <div class="store-item__top">
            <strong>${esc(rx.title)}</strong>
            <span class="tiny">${esc(new Date(rx.created_at).toLocaleDateString("en-IN"))}</span>
          </div>
          <p class="store-item__addr">${rx.items.map((i) => esc(i.name)).join(", ")}</p>
          <div class="store-item__actions">
            <button type="button" class="btn btn-primary btn-sm" data-load-rx="${rx.id}">Load</button>
            <button type="button" class="btn btn-ghost btn-sm" data-del-rx="${rx.id}">Delete</button>
          </div>
        </article>`).join("");
      listEl.querySelectorAll("[data-load-rx]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const rx = items.find((x) => x.id === Number(btn.dataset.loadRx));
          if (!rx) return;
          state.items = rx.items.map((i) => ({ ...i }));
          renderConfirmRows();
          show($("#step2"));
          setStep(2);
          closeSavedRxModal();
          $("#step2").scrollIntoView({ behavior: "smooth", block: "start" });
        });
      });
      listEl.querySelectorAll("[data-del-rx]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          await fetch(`/api/prescriptions/${btn.dataset.delRx}`, { method: "DELETE" });
          openSavedRxModal();
        });
      });
    } catch {
      listEl.innerHTML = '<p class="tiny">Could not load saved prescriptions.</p>';
    }
  }

  function closeSavedRxModal() {
    const overlay = $("#savedRxOverlay");
    if (!overlay) return;
    overlay.classList.remove("is-open");
    overlay.setAttribute("aria-hidden", "true");
  }

  /* ------------------------------------------------------------ start over */
  function resetAll() {
    closeAutocomplete();
    stopSpeaking(false);
    setStatus($("#ttsStatus"), "");
    state.items = [];
    state.result = null;
    state.lang = "en";
    state.evaluationId = null;
    state.privateTotal = null;
    state.autoSavings = null;
    clearTimeout(state.previewTimer);
    state.calcIndexes = [];
    $("#privateBill").value = "";
    $("#fieldStudyStatus").textContent = "";
    if (state.costChart) {
      state.costChart.destroy();
      state.costChart = null;
    }
    updateSavingsUI(null);
    hide($("#duplicateSaltNotice"));
    $("#duplicateSaltNotice").innerHTML = "";
    $("#confirmBody").innerHTML = "";
    $("#manualText").value = "";
    $("#matchedBody").innerHTML = "";
    $("#unmatchedList").innerHTML = "";
    $("#summaryText").textContent = "";
    $("#totalValue").textContent = "₹0.00";
    setStatus($("#calcStatus"), "");
    setStatus($("#inputStatus"), "");
    hide($("#step2"));
    hide($("#results"));
    hide($("#accessibility"));
    hide($("#stickyBar"));
    document.body.classList.remove("has-sticky-bar");
    setStep(1);
    renderLangButtons();
    $("#step1").scrollIntoView({ behavior: "smooth", block: "start" });
  }
})();

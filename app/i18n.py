"""Vernacular summary templates and mandatory disclaimers (en / hi / kn)."""

from __future__ import annotations

LANGUAGES = [
    {"code": "en", "label": "English", "native": "English", "browser_voice": "en-IN"},
    {"code": "kn", "label": "Kannada", "native": "ಕನ್ನಡ", "browser_voice": "kn-IN"},
    {"code": "hi", "label": "Hindi", "native": "हिंदी", "browser_voice": "hi-IN"},
]

STORE_FINDER_LABELS = {
    "en": "Find Nearest Jan Aushadhi Store",
    "kn": "ಹತ್ತಿರದ ಜನ್ ಔಷಧಿ ಅಂಗಡಿ ಹುಡುಕಿ",
    "hi": "नज़दीकी जन औषधि केंद्र खोजें",
}

DISCLAIMERS = {
    "en": (
        "This is an educational cost-estimation tool, not medical advice. It does not "
        "recommend, replace or substitute any medicine. Final dispensing and any "
        "substitution decision rest solely with the prescribing doctor and a licensed "
        "pharmacist."
    ),
    "hi": (
        "यह सिर्फ़ खर्च का अंदाज़ा बताने वाला टूल है, डॉक्टर की सलाह नहीं। यह किसी भी "
        "दवा की सिफ़ारिश नहीं करता और न ही दवा बदलने को कहता है। दवा देने या बदलने का "
        "आखिरी फ़ैसला सिर्फ़ आपके डॉक्टर और लाइसेंस प्राप्त फ़ार्मासिस्ट का होता है।"
    ),
    "kn": (
        "ಇದು ವೆಚ್ಚದ ಅಂದಾಜು ತಿಳಿಸುವ ಮಾಹಿತಿ ಸಾಧನ ಮಾತ್ರ, ಡಾಕ್ಟರ್ ಸಲಹೆ ಅಲ್ಲ. ಇದು ಯಾವುದೇ "
        "ಔಷಧಿಯನ್ನು ಶಿಫಾರಸು ಮಾಡುವುದಿಲ್ಲ ಅಥವಾ ಬದಲಾಯಿಸುವುದಿಲ್ಲ. ಔಷಧಿ ಕೊಡುವ ಮತ್ತು ಬದಲಾವಣೆ "
        "ಮಾಡುವ ಅಂತಿಮ ನಿರ್ಧಾರ ನಿಮ್ಮ ಡಾಕ್ಟರ್ ಮತ್ತು ಲೈಸೆನ್ಸ್ ಇರುವ ಫಾರ್ಮಸಿಸ್ಟ್ ಅವರದ್ದೇ ಆಗಿರುತ್ತದೆ."
    ),
}

_SUMMARY_TOTAL = {
    "en": "Your Jan Aushadhi estimated total for {count} {noun} is {total} rupees.",
    "hi": "{count} {noun} के लिए जन औषधि का अनुमानित खर्च {total} रुपये है।",
    "kn": "{count} {noun} ಜನ್ ಔಷಧಿ ಅಂದಾಜು ಬೆಲೆ {total} ರೂಪಾಯಿ ಆಗುತ್ತದೆ.",
}

_SUMMARY_WITH_SAVINGS = {
    "en": (
        "Your Jan Aushadhi estimated total for {count} {noun} is {total} rupees, "
        "saving about {saved} rupees compared to your {private} rupee medical shop bill."
    ),
    "hi": (
        "{count} {noun} के लिए जन औषधि का अनुमानित खर्च {total} रुपये है, "
        "जिससे मेडिकल शॉप के {private} रुपये के बिल की तुलना में लगभग {saved} रुपये की बचत होती है।"
    ),
    "kn": (
        "{count} {noun} ಜನ್ ಔಷಧಿ ಅಂದಾಜು ಬೆಲೆ {total} ರೂಪಾಯಿ ಆಗುತ್ತದೆ, "
        "ಅಂದರೆ ಮೆಡಿಕಲ್ ಶಾಪ್ ಬಿಲ್ {private} ರೂಪಾಯಿಗಿಂತ ಸುಮಾರು {saved} ರೂಪಾಯಿ ಉಳಿತಾಯವಾಗುತ್ತದೆ."
    ),
}

_SUMMARY_EMPTY = {
    "en": "No medicines matched the Jan Aushadhi list, so the estimated total is zero.",
    "hi": "कोई भी दवाई जन औषधि लिस्ट से मेल नहीं खाई, इसलिए अनुमानित खर्च शून्य है।",
    "kn": "ಯಾವುದೇ ಔಷಧಿ ಜನ್ ಔಷಧಿ ಪಟ್ಟಿಯಲ್ಲಿ ಸಿಗಲಿಲ್ಲ, ಹಾಗಾಗಿ ಅಂದಾಜು ಬೆಲೆ ಸೊನ್ನೆ ಇದೆ.",
}

_REMINDER = {
    "en": "Please check with your doctor or pharmacist before switching any medicine.",
    "hi": "कोई भी दवाई बदलने से पहले कृपया अपने डॉक्टर या फ़ार्मासिस्ट से ज़रूर पूछ लें।",
    "kn": "ಯಾವುದೇ ಔಷಧಿ ಬದಲಾಯಿಸುವ ಮುನ್ನ ದಯವಿಟ್ಟು ನಿಮ್ಮ ಡಾಕ್ಟರ್ ಅಥವಾ ಫಾರ್ಮಸಿಸ್ಟ್ ಹತ್ತಿರ ಕೇಳಿ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ.",
}


_NOUNS = {
    "en": ("medicine", "medicines"),
    "hi": ("दवाई", "दवाइयों"),
    "kn": ("ಔಷಧಿಗೆ", "ಔಷಧಿಗಳಿಗೆ"),
}


def _spoken_amount(value: float) -> str:
    rounded = round(float(value), 2)
    if rounded.is_integer():
        return str(int(rounded))
    return f"{rounded:.2f}"


def build_readout(result: dict, lang: str = "en", savings: dict | None = None) -> str:
    """Build a concise 2-sentence natural spoken summary from a calculation result."""
    lang = lang if lang in _SUMMARY_TOTAL else "en"
    matched = result.get("matched", [])
    total = float(result.get("total", 0))
    count = len(matched)
    singular, plural = _NOUNS[lang]
    noun = singular if count == 1 else plural

    if not matched:
        sentence1 = _SUMMARY_EMPTY[lang]
    else:
        private_val = (savings or {}).get("private_mrp_total")
        saved_val = (savings or {}).get("estimated_savings_amt")
        if (
            private_val is not None
            and saved_val is not None
            and float(private_val) > 0
            and float(saved_val) > 0
        ):
            sentence1 = _SUMMARY_WITH_SAVINGS[lang].format(
                count=count,
                noun=noun,
                total=_spoken_amount(total),
                private=_spoken_amount(float(private_val)),
                saved=_spoken_amount(float(saved_val)),
            )
        else:
            sentence1 = _SUMMARY_TOTAL[lang].format(
                count=count,
                noun=noun,
                total=_spoken_amount(total),
            )

    return f"{sentence1} {_REMINDER[lang]}"


def build_readouts(result: dict, savings: dict | None = None) -> dict[str, str]:
    return {code: build_readout(result, code, savings=savings) for code in ("en", "hi", "kn")}

"""Voice (BF7–BF9, BNF3, BNF8, BNF9), all on CPU, audio never written to disk and never sent to a cloud service.

- Speech to text: faster-whisper, two passes. The multilingual `small` model detects the language and transcribes
  fr, en, de, tr; when it hears Arabic, the audio is run again through the Tunisian derja model.
- Text to speech: Piper, one voice per language (fr, en, ar, de, tr). Tunisian, Algerian and Libyan are read with the
  Arabic voice and the answer carries a notice; on the demo laptop, `AFI_TTS_TN=xtts` reads Tunisian with a derja XTTS-v2 voice
  on the GPU instead (demo only, non-commercial licence; `XttsTunisianTTS`). Figures and units are spelled out with `num2words` first, so « 3 000 m² » is
  said « trois mille mètres carrés ».
- Engines are injected: the tests and `AFI_VOICE_FAKE=1` use the fakes; a missing engine raises `VoiceUnavailable`, which the
  routes turn into a text-only answer (BNF4).
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import struct
import threading
import wave
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from ..tools._text import DIALECTS  # no voice of their own: read with the Arabic voice, with a notice

ARABIC_FAMILY = DIALECTS | {"ar"}
VOICE_LANGS = ("fr", "en", "ar", "de", "tr")
ARABIC_NOTICE = {"fr": "lu en arabe standard", "en": "read in Modern Standard Arabic", "ar": "قراءة بالعربية الفصحى"}


class VoiceUnavailable(RuntimeError):
    """The engine is missing or failed: answer in text, never with a raw error."""


# ------------------------------------------------------------------------------------------- spoken text

_UNITS = {
    "fr": {"m²": "mètres carrés", "m2": "mètres carrés", "km": "kilomètres", "dt": "dinars", "tnd": "dinars", "dinars": "dinars", "%": "pour cent", "ha": "hectares"},
    "en": {"m²": "square metres", "m2": "square metres", "km": "kilometres", "dt": "dinars", "tnd": "dinars", "dinars": "dinars", "%": "percent", "ha": "hectares"},
    "ar": {"m²": "متر مربع", "m2": "متر مربع", "km": "كيلومتر", "dt": "دينار", "tnd": "دينار", "dinars": "دينار", "%": "بالمائة", "ha": "هكتار"},
    "de": {"m²": "Quadratmeter", "m2": "Quadratmeter", "km": "Kilometer", "dt": "Dinar", "tnd": "Dinar", "dinars": "Dinar", "%": "Prozent", "ha": "Hektar"},
    "tr": {"m²": "metrekare", "m2": "metrekare", "km": "kilometre", "dt": "dinar", "tnd": "dinar", "dinars": "dinar", "%": "yüzde", "ha": "hektar"},
}
_UNIT_ALONE = {"fr": "mètre carré", "en": "square metre", "ar": "متر مربع", "de": "Quadratmeter", "tr": "metrekare"}
_M2_ALONE = re.compile(r"(?<![\w²])m[²2](?![\w])")
_NUM = re.compile(r"(?<![\w.])(\d{1,3}(?:[   ]\d{3})+|\d+)(?:[.,](\d+))?\s*(m²|m2|km|dt|tnd|dinars|%|ha)?(?![\w])", re.I)
_TAG = re.compile(r"\[\[(?P<kind>[A-Z]+):(?P<val>[^\]]*)\]\]")


def speakable(text: str, lang: str, zone_names: dict[str, str] | None = None) -> str:
    """Text a voice can read: tags removed (a zone tag becomes the zone's name), numbers and units spelled out in the voice's language."""
    from num2words import num2words

    vlang, _ = voice_lang(lang)
    names = zone_names or {}

    def tag(m: re.Match) -> str:
        return names.get(m.group("val"), "") if m.group("kind") == "ZONE" else ""

    def num(m: re.Match) -> str:
        whole = int(re.sub(r"\D", "", m.group(1)))
        unit = _UNITS[vlang].get((m.group(3) or "").lower())
        try:
            if m.group(2):
                words = f"{num2words(whole, lang=vlang)} {'virgule' if vlang == 'fr' else 'point' if vlang == 'en' else ','} {' '.join(num2words(int(d), lang=vlang) for d in m.group(2))}"
            else:
                words = num2words(whole, lang=vlang)
        except NotImplementedError:
            words = m.group(0)
        return f"{words} {unit}" if unit else words

    out = _TAG.sub(tag, text)
    out = _NUM.sub(num, out)
    out = _M2_ALONE.sub(_UNIT_ALONE[vlang], out)  # « le m² » after the figure has been spelled out
    return re.sub(r"[*_#`>|]+", " ", re.sub(r"\s+", " ", out)).strip()


_ARABIC_LETTER = re.compile("[\u0600-\u06ff]")
_LATIN_LETTER = re.compile("[A-Za-zÀ-ÿ]")


def text_lang(text: str, ui_lang: str = "fr") -> str:
    """The language to read a text in when it is not given: Arabic script means Arabic (we cannot tell derja from MSA here,
    so it gets the notice), otherwise the interface language."""
    return "tn" if len(_ARABIC_LETTER.findall(text)) > len(_LATIN_LETTER.findall(text)) else ui_lang


def voice_lang(lang: str, ui_lang: str = "fr") -> tuple[str, str | None]:
    """The voice used for a language, and the notice (in the interface language) when it is not the visitor's own."""
    if lang in DIALECTS:
        return "ar", ARABIC_NOTICE.get(ui_lang if ui_lang in ARABIC_NOTICE else "ar" if ui_lang in ARABIC_FAMILY else "fr")
    return (lang if lang in VOICE_LANGS else "fr"), None


# ------------------------------------------------------------------------------------------------ engines


@dataclass
class Transcript:
    texte: str
    lang: str
    modele: str
    duree_audio_s: float | None = None


class STT(Protocol):
    def transcribe(self, audio: bytes, lang_hint: str | None = None) -> Transcript: ...


class TTS(Protocol):
    def synthesize(self, text: str, lang: str) -> bytes: ...


def silent_wav(seconds: float, rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack("<h", 0) * int(rate * seconds))
    return buf.getvalue()


class FakeSTT:
    """Tests and offline development: the « audio » is the UTF-8 transcript itself, or a canned line when it is real audio."""

    def __init__(self, canned: str = "نحب أرض باش نحل معصرة زيت قريب من نابل", lang: str = "tn") -> None:
        self.canned, self.lang = canned, lang

    def transcribe(self, audio: bytes, lang_hint: str | None = None) -> Transcript:
        try:
            text = audio.decode("utf-8").strip()
        except UnicodeDecodeError:
            text = ""
        return Transcript(text or self.canned, lang_hint or self.lang, "fake")


class FakeTTS:
    def synthesize(self, text: str, lang: str) -> bytes:
        return silent_wav(min(30.0, 0.06 * max(1, len(text))))


class FailingEngine:
    def transcribe(self, audio: bytes, lang_hint: str | None = None):
        raise VoiceUnavailable("stt down")

    def synthesize(self, text: str, lang: str):
        raise VoiceUnavailable("tts down")


class FasterWhisperSTT:
    """Two passes (SPEC « Voice »). Models load on first use and stay in memory; the audio is read from memory, never saved."""

    def __init__(self, multilingual: str | None = None, derja: str | None = None) -> None:
        self.multilingual = multilingual or os.environ.get("AFI_STT_MODEL", "small")
        self.derja = derja or os.environ.get("AFI_STT_DERJA_MODEL", "TheBiggyBang/whisper-small-tunisian-derja-ct2")
        self._models: dict[str, object] = {}

    def _model(self, name: str):
        if name not in self._models:
            try:
                from faster_whisper import WhisperModel
            except ImportError as e:  # the `voice` extra is not installed
                raise VoiceUnavailable("faster-whisper is not installed (uv sync --extra voice)") from e
            self._models[name] = WhisperModel(name, device="cpu", compute_type="int8")
        return self._models[name]

    def transcribe(self, audio: bytes, lang_hint: str | None = None) -> Transcript:
        try:
            hint = None if lang_hint in (None, "", "tn", "dz", "ly") else lang_hint
            segments, info = self._model(self.multilingual).transcribe(io.BytesIO(audio), language=hint, vad_filter=True, beam_size=1)
            text, lang = " ".join(s.text.strip() for s in segments).strip(), info.language
            model = self.multilingual
            if lang == "ar" or lang_hint in ("ar", "tn"):
                segments, _ = self._model(self.derja).transcribe(io.BytesIO(audio), language="ar", vad_filter=True, beam_size=1)
                text, lang, model = " ".join(s.text.strip() for s in segments).strip(), "ar", self.derja
            return Transcript(text, lang, model, getattr(info, "duration", None))
        except VoiceUnavailable:
            raise
        except Exception as e:
            raise VoiceUnavailable(f"stt failed: {type(e).__name__}") from e


STT_LANGS = ("ar", "fr", "en", "de", "tr")  # what Whisper may pick; anything else heard is most likely derja
AR_MIN = 0.05          # Arabic at least this likely: derja (Whisper often hears derja mixed with French as French)
ARABIC_SHARE = 0.3     # French or English heard: derja if LinTO writes at least this share of its words in Arabic letters
SURE = 0.99            # French or English this certain is taken as is (derja mixed with French never went above 0.988 on the test clips)
LINTO_SURE = 0.95      # Arabic heard: LinTO's mean word confidence this high is derja (MSA clips: at most 0.926)
LATIN_SURE = 0.8       # a Latin language at least this likely, and Whisper's own words confident, is that language (real Tunisian speakers:
LATIN_LP = -0.7        # French 0.94-0.99 at -0.2..-0.5; derja mixed with French at -0.84..-1.0; docs/evaluations/stt.md « Real voices »)
MSA_LP = -0.42         # otherwise Whisper small in Arabic this sure of its words (mean token log-prob) is MSA (FLEURS ar: all ≥ -0.413)
_ARABIC_WORD = re.compile("[\u0600-\u06ff]")
LATIN = ("fr", "en", "de", "tr")
LATIN_CLEAR = -0.4     # Whisper this sure of its own words in the Latin language it heard best is that language, even under latin_sure
                       # (QA 29/11: a Tunisian's French at -0.19..-0.25 heard 0.73-0.76; derja mixed with French -0.84..-1.0)
LOOPING = 2.4          # Whisper's own compression-ratio bar for a looping output (it used to re-decode at higher temperatures)
LATIN_TRY = 0.03       # Arabic heard but neither Arabic engine sure: a Latin language at least this likely is tried too (QA 29/11: a
                       # Tunisian's plain French heard as Arabic 0.80 and 0.93, written by LinTO in Arabic letters)
DEFAULTS = {"latin_sure": LATIN_SURE, "latin_lp": LATIN_LP, "msa_lp": MSA_LP, "linto_sure": LINTO_SURE}


def calibrate(samples: list[dict]) -> dict:
    """Session thresholds from a few known sentences read by this speaker: {lang, p (language probabilities), lp (Whisper's mean
    log-prob in the Latin language it heard), linto_conf, war_lp (Whisper in Arabic)}. Only what the samples justify is moved:
    the Latin bar just under this speaker's own French or English, never so low that their derja would pass; the MSA bar only when
    a derja sample shows the two apart. Bounded, so a bad recording never opens the routing wide."""
    cal: dict = {}
    latin = [x for x in samples if x["lang"] in LATIN]
    derja = [x for x in samples if x["lang"] == "tn"]
    msa = [x for x in samples if x["lang"] == "ar"]
    if latin:
        sure = max(0.5, min(LATIN_SURE, min(x["p"].get(x["lang"], 0.0) for x in latin) - 0.05))
        own_lp = min(x["lp"] for x in latin)
        lp = max(-1.2, min(LATIN_LP, own_lp - 0.1))
        for d in derja:  # this speaker's derja must not pass as French or English
            heard = max((v for k, v in d["p"].items() if k in LATIN), default=0.0)
            if heard >= sure and d["lp"] >= lp:
                lp = d["lp"] + 0.05
        if lp <= own_lp:  # still separable: keep it; otherwise the defaults stay
            cal["latin_sure"], cal["latin_lp"] = round(sure, 3), round(lp, 3)
    if msa and derja:
        m, d = min(x["war_lp"] for x in msa), max(x["war_lp"] for x in derja)
        if m > d:
            cal["msa_lp"] = round((m + d) / 2, 3)
    return cal


def _preload_cuda_dlls() -> None:
    """Windows: the pip wheels nvidia-cublas-cu12 / nvidia-cudnn-cu12 are not on the DLL search path; load them by full path."""
    if os.name != "nt":
        return
    import ctypes
    import glob
    import site
    for dll in ("cublasLt64_12", "cublas64_12", "cudnn64_9"):
        for p in glob.glob(os.path.join(site.getsitepackages()[-1], "nvidia", "*", "bin", dll + ".dll")):
            ctypes.WinDLL(p)


def decode_16k(audio: bytes) -> bytes:
    """Any recording (webm/opus from the browser, wav…) to 16 kHz mono 16-bit PCM, in memory."""
    import av

    c = av.open(io.BytesIO(audio))
    rs = av.AudioResampler(format="s16", layout="mono", rate=16000)
    out = b"".join(bytes(f.planes[0])[: f.samples * 2] for fr in c.decode(audio=0) for f in rs.resample(fr))
    return out + b"".join(bytes(f.planes[0])[: f.samples * 2] for f in rs.resample(None))


class RoutedSTT:
    """Language first, then the engine that fits (measured on held-out LinTO Tunisian test clips: word error 26 % against
    52 % for Whisper small + the derja Whisper, at 0.6 s instead of 3.7 s). LinTO (Linagora, Kaldi, Apache-2.0) for derja and
    derja mixed with French or English; Whisper in Arabic for Modern Standard Arabic (LinTO, a derja model, made 74 % word
    errors on it, Whisper small 25 %); Whisper for French, English, German, Turkish. MSA and derja both sound Arabic to the
    detection: LinTO sure of its words means derja, else Whisper sure of its Arabic words means MSA (docs/evaluations/stt.md).
    The four steps are injected, so the routing is tested without models."""

    def __init__(self, detect=None, linto=None, whisper=None, decode=None, whisper_ar=None, whisper_lp=None):
        self.detect = detect or self._detect
        self.linto = linto or self._linto
        self.whisper = whisper or self._whisper
        self.whisper_ar = whisper_ar or self._whisper_ar
        self.whisper_lp = whisper_lp or self._whisper_ar  # (text, mean log-prob) in a given language
        self.decode = decode or decode_16k
        self._w = self._v = None
        self._last = threading.local()  # per request thread: the last clip and its speech

    # real engines, loaded on first use
    def _whisper_model(self):
        if self._w is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as e:
                raise VoiceUnavailable("faster-whisper is not installed (uv sync --extra voice)") from e
            memo: dict = {}
            lock = threading.Lock()

            class SharedEncoder(WhisperModel):
                """Detection and the transcriptions after it encode the same 30 s window: later passes reuse the encoder
                output and only decode (the encoder is ~1.5 s of a ~2.5 s pass on CPU; docs/evaluations/stt.md). Keyed by the
                window's content, so any thread may reuse it; the last 4 windows are kept (~5 MB each)."""

                def encode(self, features):
                    import numpy as np

                    key = hashlib.blake2b(np.ascontiguousarray(features).tobytes(), digest_size=16).digest()
                    with lock:
                        if key in memo:
                            return memo[key]
                    enc = super().encode(features)
                    with lock:
                        memo[key] = enc
                        while len(memo) > 4:
                            memo.pop(next(iter(memo)))
                    return enc

            threads = int(os.environ.get("AFI_STT_THREADS", 0)) or max(4, (os.cpu_count() or 8) // 2)
            device = os.environ.get("AFI_STT_DEVICE", "cpu")  # the demo laptop's GPU runs large-v3-turbo fast; AFI's server is CPU only
            if device == "cuda":
                _preload_cuda_dlls()
            self._w = SharedEncoder(os.environ.get("AFI_STT_MODEL", "small"), device=device, compute_type="int8" if device == "cpu" else "float16",
                                    cpu_threads=threads)
        return self._w

    @staticmethod
    def _f32(pcm: bytes):
        import numpy as np

        return np.frombuffer(pcm, np.int16).astype(np.float32) / 32768

    def _speech(self, pcm: bytes):
        """The clip with silences cut (Silero VAD), once per clip: detection and transcription hear the same audio."""
        if getattr(self._last, "pcm", None) is not pcm:
            import numpy as np
            from faster_whisper.vad import collect_chunks, get_speech_timestamps

            audio = self._f32(pcm)
            speech = np.concatenate(collect_chunks(audio, get_speech_timestamps(audio))[0]) if len(audio) else audio
            self._last.pcm, self._last.speech = pcm, speech if len(speech) else audio
        return self._last.speech

    def _detect(self, pcm: bytes) -> dict:
        """Language probabilities from the first 30 s window, encoded exactly as the transcription will encode it."""
        from faster_whisper.audio import pad_or_trim

        m = self._whisper_model()
        f = m.feature_extractor(self._speech(pcm))
        window = pad_or_trim(f[:, : max(1, min(m.feature_extractor.nb_max_frames, f.shape[-1] - 1))])
        d = {tok[2:-2]: p for tok, p in m.model.detect_language(m.encode(window))[0]}
        return {k: d.get(k, 0.0) for k in STT_LANGS}

    def _whisper(self, pcm: bytes, lang: str) -> str:
        return self._whisper_ar(pcm, lang)[0]

    def _whisper_ar(self, pcm: bytes, lang: str = "ar") -> tuple[str, float]:
        """Text and mean token log-probability (-9 when nothing is heard), as `bench_conf.py` measures it."""
        speech = self._speech(pcm)
        # a dictation, decoded once: no temperature fallback (a looping output was re-decoded up to 6 times, 10-14 s on CPU) and no
        # more words than the audio can hold (~12 tokens a second); QA 29/11 on the team's own recordings
        segs = list(self._whisper_model().transcribe(speech, language=lang, beam_size=1, vad_filter=False, temperature=0.0,
                                                     condition_on_previous_text=False, without_timestamps=True,
                                                     max_new_tokens=min(400, 24 + int(12 * len(speech) / 16000)))[0])
        n = sum(len(x.tokens) for x in segs)
        lp = sum(x.avg_logprob * len(x.tokens) for x in segs) / n if n else -9.0
        if any(x.compression_ratio > LOOPING for x in segs):  # a decode that repeats itself is sure of the loop, not of the words: unsure
            lp = -9.0
        return " ".join(x.text.strip() for x in segs).strip(), lp

    def _linto(self, pcm: bytes) -> tuple[str, float]:
        """Text and mean word confidence (0 when no word), as `bench_conf.py` measures it."""
        if self._v is None:
            path = os.environ.get("AFI_STT_LINTO_MODEL", "models/linto-asr-ar-tn")
            try:
                from vosk import Model, SetLogLevel
            except ImportError as e:
                raise VoiceUnavailable("vosk is not installed (uv sync --extra voice)") from e
            if not Path(path).exists():
                raise VoiceUnavailable(f"no LinTO model at {path} (see INSTALL.md)")
            SetLogLevel(-1)
            self._v = Model(path)
        import json as _json

        from vosk import KaldiRecognizer

        rec = KaldiRecognizer(self._v, 16000)
        rec.SetWords(True)
        rec.AcceptWaveform(pcm)
        out = _json.loads(rec.FinalResult())
        words = out.get("result", [])
        return out.get("text", ""), (sum(w["conf"] for w in words) / len(words) if words else 0.0)

    def features(self, audio: bytes, lang: str) -> dict:
        """How the engines hear one known sentence of this speaker (voice calibration): language probabilities, Whisper's text and
        confidence in the Latin language it heard (or the stated one), LinTO's confidence, Whisper's confidence in Arabic."""
        pcm = self.decode(audio)
        p = self.detect(pcm)
        latin = lang if lang in LATIN else max(LATIN, key=lambda k: p.get(k, 0.0))
        text, lp = self.whisper_lp(pcm, latin)
        ltext, lconf = self.linto(pcm)
        atext, alp = self.whisper_ar(pcm)
        heard = text if lang in LATIN else (atext if lang == "ar" else ltext)
        return {"lang": lang, "p": {k: round(v, 3) for k, v in p.items()}, "lp": round(lp, 3), "linto_conf": round(lconf, 3),
                "war_lp": round(alp, 3), "texte": heard}

    def transcribe(self, audio: bytes, lang_hint: str | None = None, cal: dict | None = None) -> Transcript:
        try:
            return self.transcribe_pcm(self.decode(audio), lang_hint, cal)
        except VoiceUnavailable:
            raise
        except Exception as e:
            raise VoiceUnavailable(f"stt failed: {type(e).__name__}") from e

    def transcribe_pcm(self, pcm: bytes, lang_hint: str | None = None, cal: dict | None = None) -> Transcript:
        """The routing itself, on 16 kHz mono PCM (the evaluation scripts call it directly). `cal`: this speaker's thresholds."""
        t = {**DEFAULTS, **(cal or {})}
        try:
            p = self.detect(pcm)
            best = max(p, key=p.get)
            hint_ar = lang_hint in ARABIC_FAMILY and not (best in ("de", "tr") and p[best] >= 0.5)
            if hint_ar and lang_hint in DIALECTS:
                return Transcript(self.linto(pcm)[0], "tn", "linto (interface en dialecte)")
            if hint_ar or p.get("ar", 0) >= AR_MIN or p[best] < 0.1:
                return self._arabic(pcm, p.get("ar", 0), t, p)
            if best in ("de", "tr") or p[best] >= SURE:
                return Transcript(self.whisper(pcm, best), best, f"whisper ({best} {p[best]:.2f})")
            # a Tunisian speaking French or English: Whisper fairly sure of the language and sure of its words, or less sure of the
            # language but very sure of its words
            text, lp = self.whisper_lp(pcm, best)
            if lp >= (t["latin_lp"] if p[best] >= t["latin_sure"] else LATIN_CLEAR):
                return Transcript(text, best, f"whisper ({best} {p[best]:.2f}, {lp:.2f})")
            derja = self.linto(pcm)[0]  # French or English heard: derja mixed with them, or the language itself?
            words = derja.split()
            if words and sum(1 for w in words if _ARABIC_WORD.search(w)) / len(words) >= ARABIC_SHARE:
                return Transcript(derja, "tn", f"linto (derja mêlé de {best})")
            return Transcript(self.whisper(pcm, best), best, f"whisper ({best} {p[best]:.2f})")
        except VoiceUnavailable:
            raise
        except Exception as e:
            raise VoiceUnavailable(f"stt failed: {type(e).__name__}") from e

    def _arabic(self, pcm: bytes, p_ar: float, t: dict | None = None, p: dict | None = None) -> Transcript:
        """Derja or MSA. LinTO sure of its words: derja (Whisper's pass is not waited for). Else Whisper small in Arabic sure
        of its words: MSA. Neither sure, and a Latin language somewhat likely: Whisper in that language, if it is sure of its words
        (the bar that tells a Tunisian's French from derja mixed with French) and surer than in Arabic. Otherwise derja, LinTO's text."""
        # Alongside LinTO when a slot is free (the MSA clip waits for the longer of the two, not the sum); otherwise in turn, and only
        # if needed: background passes are bounded, so many dictations at once never pile up unread Whisper work.
        msa_pass = _PASSES.submit(self._bounded_ar, pcm) if _SLOTS.acquire(blocking=False) else None
        latin = max(LATIN, key=lambda k: (p or {}).get(k, 0.0))
        try_latin = (p or {}).get(latin, 0.0) >= LATIN_TRY  # French heard as Arabic: its pass runs alongside too, when a slot is free
        lat_pass = _PASSES.submit(self._bounded_lp, pcm, latin) if try_latin and _SLOTS.acquire(blocking=False) else None
        t = t or DEFAULTS
        derja, conf = self.linto(pcm)
        if conf >= t["linto_sure"]:
            for job in (msa_pass, lat_pass):
                if job is not None and job.cancel():  # not started: never runs, so its slot is freed here
                    _SLOTS.release()  # already running: it finishes once and frees its own slot, still within the bound
            return Transcript(derja, "tn", f"linto (arabe {p_ar:.2f}, sûr {conf:.2f})")
        msa, lp = msa_pass.result() if msa_pass is not None else self.whisper_ar(pcm)
        if lp >= t["msa_lp"]:
            if lat_pass is not None and lat_pass.cancel():
                _SLOTS.release()
            return Transcript(msa, "ar", f"whisper ar (arabe standard, {lp:.2f})")
        if try_latin:
            text, llp = lat_pass.result() if lat_pass is not None else self.whisper_lp(pcm, latin)
            if text and llp >= t["latin_lp"] and llp > lp:
                return Transcript(text, latin, f"whisper ({latin} {p[latin]:.2f}, {llp:.2f}; entendu arabe {p_ar:.2f}, linto {conf:.2f})")
        return Transcript(derja, "tn", f"linto (arabe {p_ar:.2f}, {conf:.2f} / {lp:.2f})")

    def _bounded_ar(self, pcm: bytes):
        try:
            return self.whisper_ar(pcm)
        finally:
            _SLOTS.release()

    def _bounded_lp(self, pcm: bytes, lang: str):
        try:
            return self.whisper_lp(pcm, lang)
        finally:
            _SLOTS.release()


_PASSES = ThreadPoolExecutor(max_workers=2, thread_name_prefix="stt-ar")
_SLOTS = threading.BoundedSemaphore(2)  # at most 2 background passes (Arabic, or the French try), running or queued


class PiperTTS:
    """One Piper voice per language, from `AFI_PIPER_VOICES_DIR/<lang>.onnx`."""

    def __init__(self, voices_dir: str | None = None) -> None:
        self.dir = Path(voices_dir or os.environ.get("AFI_PIPER_VOICES_DIR", "voices"))
        self._voices: dict[str, object] = {}

    def synthesize(self, text: str, lang: str) -> bytes:
        vl, _ = voice_lang(lang)
        try:
            if vl not in self._voices:
                from piper import PiperVoice

                path = self.dir / f"{vl}.onnx"
                if not path.exists():
                    raise VoiceUnavailable(f"no Piper voice at {path}")
                self._voices[vl] = PiperVoice.load(str(path))
            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                self._voices[vl].synthesize_wav(text, w)  # type: ignore[attr-defined]
            return buf.getvalue()
        except VoiceUnavailable:
            raise
        except ImportError as e:
            raise VoiceUnavailable("piper-tts is not installed (uv sync --extra voice)") from e
        except Exception as e:
            raise VoiceUnavailable(f"tts failed: {type(e).__name__}") from e


_SENTENCE_END = re.compile(r"(?<=[.!?؟؛\n])\s+")


def split_for_tts(text: str, limit: int = 160) -> list[str]:
    """Sentences, then words, so no piece is longer than `limit` characters (XTTS cuts Arabic at 166)."""
    parts: list[str] = []
    for sentence in _SENTENCE_END.split(text):
        cur = ""
        for word in sentence.split():
            if cur and len(cur) + 1 + len(word) > limit:
                parts.append(cur)
                cur = ""
            cur = f"{cur} {word}" if cur else word[:limit]
        if cur:
            parts.append(cur)
    return parts


def _wav16(samples, rate: int) -> bytes:
    import numpy as np

    pcm = (np.clip(np.asarray(samples, dtype=np.float32), -1, 1) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


class XttsTunisianTTS:
    """A Tunisian voice for `tn` answers: XTTS-v2 fine-tuned on derja (`Mui17/tunisian-xtts-v1`), on the demo laptop's GPU.
    DEMO ONLY: the base weights are under the Coqui Public Model License (non-commercial, outputs included); never shipped to
    AFI (docs/licences-product.md). XTTS clones a voice: `AFI_XTTS_SPEAKER_WAV` is a 6-10 s Tunisian clip (LinTO, CC-BY 4.0;
    INSTALL.md). The model and the speaker are loaded once; any failure is a `VoiceUnavailable` and the route reads Piper Arabic."""

    RATE = 24000

    def __init__(self, model_dir: str | None = None, speaker_wav: str | None = None, device: str | None = None, model=None) -> None:
        self.dir = Path(model_dir or os.environ.get("AFI_XTTS_MODEL_DIR", "models/tunisian-xtts-v1"))
        self.speaker_wav = speaker_wav or os.environ.get("AFI_XTTS_SPEAKER_WAV", str(self.dir / "ref.wav"))
        self.device = device or os.environ.get("AFI_XTTS_DEVICE", "cuda")
        self._model, self._latents = model, None
        self._lock = threading.Lock()  # one model on one GPU: one answer at a time

    def _load(self):
        ckpt = self.dir / "model.pth"
        if not ckpt.exists() or not Path(self.speaker_wav).exists():
            raise VoiceUnavailable(f"no Tunisian XTTS model or speaker clip under {self.dir} (see INSTALL.md)")
        try:
            from TTS.tts.configs.xtts_config import XttsConfig
            from TTS.tts.models.xtts import Xtts
        except ImportError as e:
            raise VoiceUnavailable("coqui-tts is not installed (see INSTALL.md)") from e
        cfg = XttsConfig()
        cfg.load_json(str(self.dir / "config.json"))
        m = Xtts.init_from_config(cfg)
        m.load_checkpoint(cfg, checkpoint_path=str(ckpt), vocab_path=str(self.dir / "vocab.json"), use_deepspeed=False, eval=True)
        return m.to(self.device)

    def synthesize(self, text: str, lang: str) -> bytes:
        try:
            with self._lock:
                if self._model is None:
                    self._model = self._load()
                if self._latents is None:
                    self._latents = self._model.get_conditioning_latents(audio_path=self.speaker_wav)
                gpt, speaker = self._latents
                import numpy as np

                wavs = [np.asarray(self._model.inference(part, "ar", gpt, speaker)["wav"], dtype=np.float32).reshape(-1)
                        for part in split_for_tts(text)]
            if not wavs:
                raise VoiceUnavailable("nothing to read")
            return _wav16(np.concatenate(wavs), self.RATE)
        except VoiceUnavailable:
            raise
        except Exception as e:  # CUDA out of memory, a bad checkpoint…: the Arabic voice reads instead (BNF4)
            raise VoiceUnavailable(f"xtts failed: {type(e).__name__}") from e


def tn_engine():
    """The Tunisian voice when `AFI_TTS_TN=xtts` (demo laptop only) and speech is not switched off; otherwise None."""
    from dalila import settings

    if os.environ.get("AFI_TTS_TN") != "xtts" or settings.effective()["tts"] == "off":
        return None
    if "tts_tn:xtts" not in _ENGINES:
        _ENGINES["tts_tn:xtts"] = XttsTunisianTTS()
    return _ENGINES["tts_tn:xtts"]


_ENGINES: dict[str, object] = {}


def engine(kind: str):
    """The engine the settings name (`stt`: faster-whisper | fake | off, `tts`: piper | fake | off); built once, reused."""
    from dalila import settings

    name = settings.effective()[kind]
    if name == "off":
        return FailingEngine()
    key = f"{kind}:{name}"
    if key not in _ENGINES:
        _ENGINES[key] = {"stt:fake": FakeSTT, "tts:fake": FakeTTS, "stt:routed": RoutedSTT, "stt:faster-whisper": FasterWhisperSTT, "tts:piper": PiperTTS}[key]()
    return _ENGINES[key]


def default_engines() -> tuple[STT, TTS]:
    if os.environ.get("AFI_VOICE_FAKE") == "1":
        return FakeSTT(), FakeTTS()
    return RoutedSTT(), PiperTTS()

# Lizenzen fremder Bestandteile

Dieses Repo enthält keinen fremden Code. Die folgenden Pakete und Modelle werden erst beim Bauen oder Benutzen geladen
und behalten ihre eigene Lizenz. Genannt sind die direkten Abhängigkeiten (Stand Dezember 2026), keine Rechtsberatung.

| Teil | Bestandteile | Lizenz |
|---|---|---|
| Backend | Django, gunicorn, argon2-cffi, django-ninja | BSD-3-Clause, MIT |
| Backend | psycopg | LGPL-3.0 |
| Frontend | Next.js, React | MIT |
| Tests | pytest, pytest-cov, PyYAML, Vitest, pytest-django, NumPy | MIT, BSD |
| Aussprache (Profil `speech`) | FastAPI, uvicorn, python-multipart, PyTorch, transformers, huggingface_hub, faster-whisper | MIT, BSD-3-Clause, Apache-2.0 |
| Aussprache | Modell `facebook/wav2vec2-xlsr-53-espeak-cv-ft` | Apache-2.0 |
| Audio (Profil `kokoro`) | Paket `kokoro`, Modell `hexgrad/Kokoro-82M` | Apache-2.0 |
| Audio (Profil `kokoro`) | `phonemizer-fork`, von Kokoro mitgebracht | **GPL-3.0** |
| Audio (Profil `kokoro`) | `num2words`, von Kokoro mitgebracht | LGPL |
| Audio, nur mit `WITH_PIPER=1` | `piper-tts` | **GPL-3.0** |
| Audio | Piper-Stimmen | je Stimme verschieden, siehe deren Modellkarte |

**Wann GPL eine Rolle spielt:** Beim Benutzen auf dem eigenen Rechner oder Server ändert sich nichts. Wer aber ein fertig
gebautes Image mit Kokoro oder Piper **weitergibt**, muss die Bedingungen der GPL für das Image beachten. Das normale
Backend- und das Frontend-Image kommen ohne GPL-Pakete aus Python und npm aus; das Backend-Image enthält außerdem
`ffmpeg` aus Debian, das GPL-Teile mitbringt.

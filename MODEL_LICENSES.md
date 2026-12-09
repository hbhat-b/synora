# Model and component license inventory

Verify every entry against the upstream source before commercial distribution. This inventory
is an engineering record, not legal advice.

| Component | Used for | License | Obligations and notes |
|---|---|---|---|
| Maya 2 Native (`maya3`, weights `maya-research/maya2-native`) | Preferred TTS, voice cloning (GPU runtime) | Apache-2.0 (code and weights per model card) | Preserve NOTICE; cite per model card. Upstream components below carry their own licenses. Model card intended-use guidance: clone only consented voices, disclose synthetic speech. Built-in voices are synthetic personas and must not be presented as real people. |
| ↳ Qwen3-1.7B-Base | Maya backbone | Apache-2.0 | Preserve notices. |
| ↳ Kyutai Mimi codec | Maya audio codec | CC-BY-4.0 | Attribution required when redistributing. |
| ↳ SpeechBrain ECAPA-TDNN | Maya speaker embedding | Apache-2.0 | Preserve notices. |
| Kokoro-82M (`hexgrad/Kokoro-82M`) | Lightweight CPU TTS | Apache-2.0 | Preserve notices. |
| kokoro-onnx | ONNX runtime wrapper for Kokoro | MIT | Used where PyTorch cannot load. |
| misaki / phonemizer | Kokoro grapheme-to-phoneme | Apache-2.0 / GPL-3.0 (phonemizer) | Review GPL implications before distributing binaries that bundle phonemizer. |
| eSpeak NG | Phonemization fallback (system library) | GPL-3.0 | Installed as an OS package and loaded dynamically; legal review required before redistribution. |
| faster-whisper | Speech-to-text | MIT | — |
| OpenAI Whisper weights (CTranslate2 conversions) | Speech-to-text | MIT | — |
| WhisperX | Forced alignment (isolated runtime) | BSD-2-Clause | Alignment models (wav2vec2 variants) have per-language licenses; check each. |
| pyannote.audio | Optional diarization | MIT (code) | Pretrained pipelines are gated on Hugging Face and require accepting their terms and a token. Not enabled by default. |
| sentence-transformers | Semantic matching | Apache-2.0 | — |
| `paraphrase-multilingual-MiniLM-L12-v2` | Multilingual embeddings | Apache-2.0 | — |
| PySceneDetect | Scene detection | BSD-3-Clause | — |
| OpenCV | Frame analysis, inpainting | Apache-2.0 | — |
| FFmpeg / FFprobe | Media processing | LGPL-2.1+ or GPL depending on build | Distribution images must document the build configuration (`ffmpeg -buildconf`). Ubuntu packages are GPL builds. |
| PyTorch | Inference runtime | BSD-3-Clause | — |
| ONNX Runtime | Inference runtime | MIT | — |

## Voice assets
- Built-in voices come from the model packages above and inherit their licenses.
- Cloned voices are user content. Synora stores an explicit consent record per voice profile and
  blocks generation after revocation. Operators remain responsible for the lawful use of voices.

# Roadmap (SRS section 3.7)

## Done (first iteration of Phase 1)
Text, PDF, DOCX ingestion (FR-1, 2 without OCR, 5) · regex, entropy, NER, fusion (FR-6, 7, 8, 10) ·
placeholders and vault (FR-11 to 14) · review (FR-15, 17, 18; FR-16 except free-text editing) · Ollama and copy-paste (FR-19, 20, 22 to 24) ·
restoration (FR-26 to 29) · audit records (FR-30, 31) · starter evaluation harness.

## Next
| Task | Where | Suggested owner (Table P.2) |
|---|---|---|
| Audio: faster-whisper, 16 kHz mono, microphone button (FR-3) | ingestion/audio.py | Member 2 |
| OCR for images and scanned PDF pages (FR-2, 4) | ingestion/ocr.py | Member 2 |
| AST detector with tree-sitter (FR-9) | detection/ast_detector.py | Member 3 |
| Address recognition and Indian names, tune thresholds | detection/ | Member 3 |
| OpenAI adapter with egress allow-list (FR-21, CI-2) | backends/openai.py | Member 4 |
| Grow dataset from 26 to 300+ cases (VR-1) | evaluation/ | Member 4 |
| Settings panel: thresholds, backend, exception list (UI-6) | frontend | Member 1 |
| Free-text editing of the redacted prompt, rescanned before sending (FR-16) | pipeline.py, ReviewPanel.tsx | Member 3 |
| Session statistics view (FR-32, API already exists) | frontend | Member 1 |

## Still to verify
FR-25 and VR-5 (network capture), PR-1 to PR-7 (performance), VR-3 (restoration rate per model),
VR-6 (attack tests), Docker deployment.

import time
from pathlib import Path

from faster_whisper import WhisperModel

from kaelix_brain.domain.stt import SttConfig, TranscriptionResult
from kaelix_brain.domain.vad import SpeechSegment


class FasterWhisperAdapter:
    """Adaptador STT local en CPU usando faster-whisper (CTranslate2)."""

    def __init__(
        self,
        models_dir: Path,
        config: SttConfig | None = None,
    ) -> None:
        self._config = config or SttConfig()
        models_dir.mkdir(parents=True, exist_ok=True)
        self._model = WhisperModel(
            self._config.model_size,
            device=self._config.device,
            compute_type=self._config.compute_type,
            cpu_threads=self._config.cpu_threads,
            download_root=str(models_dir),
        )

    def transcribe(self, segment: SpeechSegment) -> TranscriptionResult:
        start = time.perf_counter()
        segments, info = self._model.transcribe(
            segment.audio,
            language=self._config.language,
            beam_size=self._config.beam_size,
            vad_filter=False,
            without_timestamps=True,
            condition_on_previous_text=False,
            initial_prompt=self._config.initial_prompt,
        )
        text = " ".join(s.text.strip() for s in segments).strip()
        latency_ms = (time.perf_counter() - start) * 1000.0
        return TranscriptionResult(
            text=text,
            language=info.language or self._config.language,
            latency_ms=latency_ms,
            audio_duration_ms=segment.duration_ms,
        )

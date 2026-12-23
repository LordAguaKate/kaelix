from pathlib import Path

import numpy as np
import onnxruntime as ort
from numpy.typing import NDArray


class SileroVadAdapter:
    """Adaptador de Silero VAD v5 ejecutado en CPU vía ONNX Runtime."""

    _CONTEXT_SAMPLES = 64
    _CHUNK_SAMPLES = 512

    def __init__(self, model_path: Path, sample_rate: int = 16_000) -> None:
        if sample_rate != 16_000:
            raise ValueError("SileroVadAdapter soporta únicamente 16 000 Hz en esta fase.")
        if not model_path.exists():
            raise FileNotFoundError(f"Modelo VAD no encontrado: {model_path}")

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        opts.inter_op_num_threads = 1

        self._session = ort.InferenceSession(
            str(model_path),
            sess_options=opts,
            providers=["CPUExecutionProvider"],
        )
        self._sr = np.array(sample_rate, dtype=np.int64)
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros((1, self._CONTEXT_SAMPLES), dtype=np.float32)

    def speech_probability(self, samples: NDArray[np.float32]) -> float:
        if samples.shape != (self._CHUNK_SAMPLES,):
            raise ValueError(f"Se esperaban {self._CHUNK_SAMPLES} muestras, llegó {samples.shape}")

        chunk = samples.astype(np.float32, copy=False).reshape(1, self._CHUNK_SAMPLES)
        model_input = np.concatenate((self._context, chunk), axis=1)

        outputs = self._session.run(
            None,
            {"input": model_input, "state": self._state, "sr": self._sr},
        )
        prob_tensor = np.asarray(outputs[0], dtype=np.float32)
        self._state = np.asarray(outputs[1], dtype=np.float32)
        self._context = model_input[:, -self._CONTEXT_SAMPLES :]
        return float(prob_tensor[0, 0])

    def reset(self) -> None:
        self._state.fill(0.0)
        self._context.fill(0.0)

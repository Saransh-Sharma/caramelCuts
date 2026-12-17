"""Offline neural ratings. None of these models are required by the speech engine."""
from pathlib import Path
import os
import sys

CACHE = Path(__file__).resolve().parents[2] / ".cache/raters"
for key, suffix in (("XDG_CACHE_HOME",""), ("HF_HOME","hf"), ("TORCH_HOME","torch"), ("NUMBA_CACHE_DIR","numba"), ("TIKTOKEN_CACHE_DIR","tiktoken"), ("MPLCONFIGDIR","matplotlib")):
    os.environ[key] = str(CACHE / suffix)
os.environ["HF_HUB_OFFLINE"] = "1"

import numpy as np
import torch
import mlx_whisper
from speechbrain.lobes.features import Fbank
from speechbrain.lobes.models.ECAPA_TDNN import ECAPA_TDNN
from speechbrain.processing.features import InputNormalization

sys.path.insert(0, str(CACHE / "utmos"))
from speechmos.utmos22.strong.model import UTMOS22Strong


class Raters:
    def __init__(self, threads=3):
        torch.set_num_threads(threads)
        self.fbank = Fbank(n_mels=80).eval()
        self.norm = InputNormalization(norm_type="sentence", std_norm=False).eval()
        self.speaker = ECAPA_TDNN(input_size=80, channels=[1024,1024,1024,1024,3072],
            kernel_sizes=[5,3,3,3,1], dilations=[1,2,3,4,1], attention_channels=128, lin_neurons=192)
        self.mos = UTMOS22Strong()
        for model, name in ((self.speaker, "ecapa/embedding_model.ckpt"), (self.mos, "utmos/utmos22_strong_step7459_v1.pt")):
            model.load_state_dict(torch.load(CACHE / name, map_location="cpu", weights_only=True))
            model.eval()

    @torch.inference_mode()
    def rate(self, x16):
        text = mlx_whisper.transcribe(x16, path_or_hf_repo=str(CACHE / "whisper"),
            language="en", task="transcribe", temperature=0.0, condition_on_previous_text=False,
            verbose=None)["text"].strip()
        wave = torch.from_numpy(np.ascontiguousarray(x16)).unsqueeze(0)
        # Cap attention work on very long clips. Weight the results by segment duration.
        parts = torch.chunk(wave, max(1, int(np.ceil(wave.numel() / (20 * 16000)))), dim=1)
        vectors, mos = [], []
        for part in parts:
            duration_weight = part.numel() / wave.numel()
            features = self.norm(self.fbank(part), torch.ones(1))
            embedding = self.speaker(features, torch.ones(1)).flatten()
            vectors.append(torch.nn.functional.normalize(embedding, dim=0) * duration_weight)
            mos.append(float(self.mos(part, sr=16000).item()) * duration_weight)
        vector = torch.nn.functional.normalize(torch.stack(vectors).sum(0), dim=0).numpy()
        if not np.isfinite(vector).all() or not np.isfinite(mos).all():
            raise RuntimeError("Non-finite rater output")
        return dict(transcript=text, utmos=sum(mos), embedding=vector.tolist())

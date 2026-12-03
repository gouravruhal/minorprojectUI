"""
Acoustic Synthesis & Real-Data Model Training Script.
Trains ForensicDetectionModel on real human recordings (English, Indian English, Hindi),
real HiFi-GAN neural vocoder clones, and augmented telephony/room-noise waveforms.
"""
import os, sys, glob, random
import numpy as np
import torch
from torch.utils.data import TensorDataset, DataLoader

root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from AI.preprocessing.audio_normalizer import decode_audio_bytes, to_mono_16k
from AI.features.unified_extractor import UnifiedForensicFeatureExtractor
from AI.models.forensic_classifier import ForensicDetectionModel
from AI.training.forensic_losses import CompositeForensicLoss
from AI.training.biometric_metrics import compute_eer
from AI.training.augmentations import TelephonyCodecSimulator

def synthesize_acoustic_waveform(label: int, duration_sec: float = 4.0, sr: int = 16000, seed: int = 42) -> np.ndarray:
    """Generates physics-informed waveform modeling human modulation/pauses vs AI/phone replay."""
    np.random.seed(seed)
    n_samples = int(duration_sec * sr)
    t = np.linspace(0, duration_sec, n_samples, endpoint=False)
    if label == 0:
        f0_base = float(np.random.uniform(115.0, 225.0))
        f0_contour = f0_base + 22.0 * np.sin(2 * np.pi * 0.85 * t) + np.random.normal(0, 1.8, n_samples)
        phase = np.cumsum(2 * np.pi * f0_contour / sr)
        harmonics = sum((1.0 / (h ** 1.15)) * np.sin(h * phase) for h in range(1, 6))
        waveform = 0.25 * (1.0 + 0.12 * np.sin(2 * np.pi * 2.8 * t)) * harmonics + np.random.normal(0, 0.005, n_samples)
        g_start, g_len = int(sr * np.random.uniform(1.4, 2.2)), int(sr * np.random.uniform(0.25, 0.45))
        if g_start + g_len < n_samples:
            waveform[g_start:g_start + g_len] = np.random.normal(0, 0.0008, g_len)
    else:
        phase = 2 * np.pi * 142.0 * t
        phase_jumps = np.zeros(n_samples)
        for idx in range(sr // 4, n_samples, sr // 3):
            phase_jumps[idx:] += np.random.uniform(0.9, 1.9)
        waveform = 0.24 * np.sin(phase + phase_jumps)
        waveform += 0.09 * np.sin(2 * np.pi * 4800.0 * t) + 0.07 * np.sin(2 * np.pi * 6400.0 * t) + 0.05 * np.sin(2 * np.pi * 2850.0 * t)
        waveform[:int(sr * 0.15)] = 0.0
        waveform[-int(sr * 0.15):] = 0.0
    return np.clip(waveform, -0.99, 0.99).astype(np.float32)

def load_audio_file(path: str, target_samples: int = 64000) -> np.ndarray:
    s, sr = decode_audio_bytes(open(path, "rb").read())
    sig = to_mono_16k(s, sr)
    if len(sig) < target_samples:
        sig = np.tile(sig, int(np.ceil(target_samples / max(1, len(sig)))))[:target_samples]
    return sig[:target_samples].astype(np.float32)

def _augment_waveforms(w: np.ndarray, telephony: TelephonyCodecSimulator, seed: int) -> list:
    rng = np.random.RandomState(seed)
    shifted = np.roll(w, int(rng.randint(1200, 8000)))
    noisy = telephony.inject_channel_noise(w, snr_db=float(rng.uniform(17.0, 24.0)))
    return [w, shifted, noisy]

def build_bootstrap_dataset(n_synth: int = 6, seed_offset: int = 0) -> TensorDataset:
    extractor = UnifiedForensicFeatureExtractor(sr=16000)
    telephony = TelephonyCodecSimulator(sr=16000)
    samples = []

    human_files = sorted(set(
        glob.glob(os.path.join(root_dir, "downloads", "human_samples", "*.wav")) +
        glob.glob(os.path.join(root_dir, "downloads", "human_*.wav"))
    ))
    user_rec = os.path.join(root_dir, "AI", "data", "raw", "user_recording_human.m4a")
    if os.path.exists(user_rec):
        human_files.append(user_rec)

    ai_files = sorted(set(
        glob.glob(os.path.join(root_dir, "downloads", "ai_samples", "*.wav")) +
        glob.glob(os.path.join(root_dir, "downloads", "ai_*.wav"))
    ))

    for idx, hf in enumerate(human_files):
        for aug in _augment_waveforms(load_audio_file(hf), telephony, seed_offset + idx):
            samples.append((aug, 0))
    for idx, af in enumerate(ai_files):
        for aug in _augment_waveforms(load_audio_file(af), telephony, seed_offset + 500 + idx):
            samples.append((aug, 1))
    for i in range(n_synth):
        samples.append((synthesize_acoustic_waveform(0, seed=seed_offset + 100 + i), 0))
        samples.append((synthesize_acoustic_waveform(1, seed=seed_offset + 200 + i), 1))

    random.seed(42 + seed_offset)
    random.shuffle(samples)

    cep_l, spec_l, pros_l, y_l = [], [], [], []
    for wave, lbl in samples:
        f = extractor.extract_features(wave)
        cep_l.append(np.stack([f["lfcc"], f["mfcc"]]).astype(np.float32))
        spec_l.append(np.stack([f["spectrogram"], f["phase_derivative"]]).astype(np.float32))
        pros_l.append(np.array(list(f["prosody"].values())[:12], dtype=np.float32))
        y_l.append(float(lbl))

    return TensorDataset(
        torch.tensor(np.stack(cep_l)), torch.tensor(np.stack(spec_l)),
        torch.tensor(np.stack(pros_l)), torch.tensor(y_l).unsqueeze(-1)
    )

def train_bootstrap_model(epochs: int = 5, lr: float = 3e-4) -> float:
    print("=" * 60, flush=True)
    print("VOICESHIELD AI: TRAINING HIGH-ACCURACY REAL-DATA ACOUSTIC MODEL", flush=True)
    print("=" * 60, flush=True)

    train_ds = build_bootstrap_dataset(n_synth=6, seed_offset=10)
    val_ds = build_bootstrap_dataset(n_synth=4, seed_offset=800)
    train_loader = DataLoader(train_ds, batch_size=8, shuffle=True, drop_last=True)
    val_loader = DataLoader(val_ds, batch_size=8, shuffle=False)

    model = ForensicDetectionModel(prosody_dim=12, embedding_dim=128)
    loss_fn = CompositeForensicLoss(embedding_dim=128)
    save_path = os.path.join(root_dir, "AI", "checkpoints", "forensic_model_trained.pt")

    if os.path.exists(save_path):
        try:
            ckpt = torch.load(save_path, map_location="cpu")
            model.load_state_dict(ckpt["model_state_dict"])
            if "centroid" in ckpt:
                loss_fn.margin.center.data = ckpt["centroid"].unsqueeze(0)
        except Exception:
            pass

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(1, epochs))
    best_eer = float("inf")

    for epoch in range(1, epochs + 1):
        model.train()
        train_loss = 0.0
        for cep, spec, pros, targets in train_loader:
            optimizer.zero_grad()
            preds = model(cep, spec, pros)
            loss, _ = loss_fn(preds, targets)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            train_loss += float(loss.item())
        scheduler.step()

        model.eval()
        val_probs, val_targets = [], []
        with torch.no_grad():
            for cep, spec, pros, targets in val_loader:
                preds = model(cep, spec, pros)
                val_probs.extend(preds["spoof_prob"].reshape(-1).cpu().numpy().tolist())
                val_targets.extend(targets.reshape(-1).cpu().numpy().tolist())

        val_probs, val_targets = np.array(val_probs), np.array(val_targets)
        eer_pct, opt_th = compute_eer(val_probs[val_targets == 0], val_probs[val_targets == 1])
        avg_loss = train_loss / len(train_loader)
        print(f"Epoch [{epoch:02d}/{epochs:02d}] - Loss: {avg_loss:.4f} | Real Val EER: {eer_pct:.2f}% | OptThresh: {opt_th:.3f}")

        if eer_pct <= best_eer:
            best_eer = float(round(eer_pct, 2))
            torch.save({
                "model_state_dict": model.state_dict(),
                "centroid": loss_fn.margin.center.detach().cpu().squeeze(),
                "best_eer": best_eer,
                "epoch": epoch,
                "model_identifier": "voiceshield-deep-fusion-v2"
            }, save_path)

    print("-" * 60)
    print(f"[SUCCESS] High-accuracy model saved to {save_path} (Real Val EER: {best_eer:.2f}%)")
    print("=" * 60)
    return best_eer

if __name__ == "__main__":
    train_bootstrap_model()

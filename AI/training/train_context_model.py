"""
Training & Evaluation Pipeline for VoiceShield AI Bilingual Context Classifier.
Trains ensemble NLP classifier across English, Devanagari Hindi, and Mixed Hinglish,
evaluates held-out CV metrics AND unseen bilingual generalization accuracy.
"""
import json
import os
import sys
import random
from typing import List, Tuple
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score

root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from AI.models.context_classifier import TrainedContextClassifier
from AI.training.context_corpus_data import (
    ENGLISH_SCAM, HINDI_DEVANAGARI_SCAM, HINGLISH_MIXED_SCAM,
    ENGLISH_SAFE, HINDI_DEVANAGARI_SAFE, HINGLISH_MIXED_SAFE,
    UNSEEN_EVAL_CASES
)

EN_PREF = ["", "hello ", "listen ", "hey sir ", "please ", "urgently "]
EN_SUF = ["", " ok", " please confirm", " right away", " now"]
HI_PREF = ["", "नमस्ते ", "सुनो ", "भाई ", "सर ", "कृपया "]
HI_SUF = ["", " अभी", " ठीक है", " जल्दी", " धन्यवाद"]

def _augment_group(templates: List[str], label: int, prefixes: List[str], suffixes: List[str], rng: random.Random, copies: int = 8) -> Tuple[List[str], List[int]]:
    texts, labels = [], []
    for tpl in templates:
        texts.append(tpl)
        labels.append(label)
        words = tpl.split()
        for _ in range(copies):
            p = rng.choice(prefixes)
            s = rng.choice(suffixes)
            if len(words) > 6 and rng.random() < 0.45:
                drop_i = rng.randrange(len(words))
                body = " ".join(w for idx, w in enumerate(words) if idx != drop_i)
            else:
                body = tpl
            texts.append(f"{p}{body}{s}".strip())
            labels.append(label)
    return texts, labels

def build_context_dataset(seed: int = 42) -> Tuple[List[str], List[int]]:
    """Constructs balanced English + Hindi Devanagari + Hinglish dataset."""
    rng = random.Random(seed)
    all_t, all_l = [], []
    groups = [
        (ENGLISH_SCAM, 1, EN_PREF, EN_SUF),
        (HINDI_DEVANAGARI_SCAM, 1, HI_PREF, HI_SUF),
        (HINGLISH_MIXED_SCAM, 1, EN_PREF + HI_PREF[:3], EN_SUF + HI_SUF[:3]),
        (ENGLISH_SAFE, 0, EN_PREF[:4], EN_SUF[:3]),
        (HINDI_DEVANAGARI_SAFE, 0, HI_PREF[:4], HI_SUF[:3]),
        (HINGLISH_MIXED_SAFE, 0, EN_PREF[:3] + HI_PREF[:3], ["", " ok", " ठीक है"])
    ]
    for templates, lbl, pref, suf in groups:
        t, l = _augment_group(templates, lbl, pref, suf, rng, copies=9)
        all_t.extend(t)
        all_l.extend(l)

    # Generate mixed Hinglish sentence-pair combinations for cross-lingual switching
    for _ in range(30):
        s_en = rng.choice(ENGLISH_SCAM).split()[:6]
        s_hi = rng.choice(HINDI_DEVANAGARI_SCAM).split()[:6]
        all_t.append(" ".join(s_en + s_hi))
        all_l.append(1)

        b_en = rng.choice(ENGLISH_SAFE).split()[:6]
        b_hi = rng.choice(HINDI_DEVANAGARI_SAFE).split()[:6]
        all_t.append(" ".join(b_en + b_hi))
        all_l.append(0)

    return all_t, all_l

def train_context_model() -> dict:
    print("=" * 60)
    print("VoiceShield AI: Training Bilingual Context Model (EN + HI + Mixed)")
    print("=" * 60)

    texts, labels = build_context_dataset(seed=42)
    X_train, X_val, y_train, y_val = train_test_split(
        texts, labels, test_size=0.20, stratify=labels, random_state=42
    )

    clf = TrainedContextClassifier()
    clf.fit(X_train, y_train)

    y_probs = [clf.predict_proba(x) for x in X_val]
    y_pred = [1 if p >= 0.5 else 0 for p in y_probs]

    # Evaluate completely unseen bilingual benchmark
    unseen_preds = [1 if clf.predict_proba(u_txt) >= 0.5 else 0 for u_txt, _ in UNSEEN_EVAL_CASES]
    unseen_labels = [u_lbl for _, u_lbl in UNSEEN_EVAL_CASES]
    unseen_acc = round(float(accuracy_score(unseen_labels, unseen_preds)), 4)

    metrics = {
        "train_samples": len(X_train),
        "val_samples": len(X_val),
        "accuracy": round(float(accuracy_score(y_val, y_pred)), 4),
        "precision": round(float(precision_score(y_val, y_pred)), 4),
        "recall": round(float(recall_score(y_val, y_pred)), 4),
        "f1_score": round(float(f1_score(y_val, y_pred)), 4),
        "roc_auc": round(float(roc_auc_score(y_val, y_probs)), 4),
        "unseen_bilingual_accuracy": unseen_acc
    }

    ckpt_path = os.path.join(root_dir, "AI", "checkpoints", "context_classifier_trained.joblib")
    report_path = os.path.join(root_dir, "AI", "models", "context_model_report.json")
    clf.save(ckpt_path)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    print(f"Validation & Unseen Metrics: {metrics}")
    print(f"[SAVED] Bilingual Context Checkpoint -> {ckpt_path}")
    print("=" * 60)
    return metrics

if __name__ == "__main__":
    train_context_model()

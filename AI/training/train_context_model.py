"""
Multi-Dataset, Multi-Model 3-Class Context Training Pipeline.
Loads real Hugging Face datasets (BothBosu/scam-dialogue & ucirvine/sms_spam)
combined with Bilingual EN/Hindi Devanagari/Hinglish 3-Class corpora:
Class 0 = SAFE | Class 1 = SUSPICIOUS (Money / Manipulation) | Class 2 = ALERT (Criminal / Threat / OTP Theft).
"""
import json
import os
import sys
import random
import re
from typing import List, Tuple
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, f1_score, classification_report

root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from AI.models.context_classifier import TrainedContextClassifier
from AI.training.context_corpus_data import (
    SAFE_UTTERANCES, SUSPICIOUS_MONEY_MANIPULATION, ALERT_CRIMINAL_THREAT_FRAUD, UNSEEN_3CLASS_EVAL
)

CRIMINAL_MARKERS = re.compile(
    r"(social security|ssn|arrest|police|warrant|jail|fraud|steal|password|pin|otp|cvv|account number|frozen|suspend|compromised|illegal)",
    re.IGNORECASE
)

def _load_huggingface_datasets(max_scam_rows: int = 900, max_sms_rows: int = 500) -> Tuple[List[str], List[int]]:
    """Loads real public scam/fraud & conversational datasets from Hugging Face Hub."""
    texts, labels = [], []
    try:
        from datasets import load_dataset
        scam_ds = load_dataset("BothBosu/scam-dialogue", split="train")
        for idx, row in enumerate(scam_ds):
            if idx >= max_scam_rows:
                break
            dlg = str(row.get("dialogue", "")).replace("caller:", " ").replace("receiver:", " ").strip()
            lbl = int(row.get("label", 0))
            if lbl == 0:
                texts.append(dlg[:450])
                labels.append(0)
            else:
                cls_lbl = 2 if CRIMINAL_MARKERS.search(dlg) else 1
                texts.append(dlg[:450])
                labels.append(cls_lbl)

        sms_ds = load_dataset("ucirvine/sms_spam", split="train")
        ham_cnt, spam_cnt = 0, 0
        for row in sms_ds:
            msg = str(row.get("sms", "")).strip()
            lbl = int(row.get("label", 0))
            if lbl == 0 and ham_cnt < max_sms_rows // 2:
                texts.append(msg[:280])
                labels.append(0)
                ham_cnt += 1
            elif lbl == 1 and spam_cnt < max_sms_rows // 2:
                cls_lbl = 2 if CRIMINAL_MARKERS.search(msg) else 1
                texts.append(msg[:280])
                labels.append(cls_lbl)
                spam_cnt += 1
            if ham_cnt >= max_sms_rows // 2 and spam_cnt >= max_sms_rows // 2:
                break
    except Exception as e:
        print(f"[WARN] HF dataset load fallback (offline mode): {e}")
    return texts, labels

def _augment_bilingual(templates: List[str], label: int, copies: int, rng: random.Random) -> Tuple[List[str], List[int]]:
    prefixes = ["", "hello ", "listen ", "hey ", "please ", "सुनो ", "भाई "]
    suffixes = ["", " ok", " right now", " please", " जल्दी", " अभी"]
    texts, labels = [], []
    for tpl in templates:
        texts.append(tpl)
        labels.append(label)
        words = tpl.split()
        for _ in range(copies):
            p = rng.choice(prefixes)
            s = rng.choice(suffixes) if label > 0 else ""
            if len(words) > 6 and rng.random() < 0.45:
                drop_i = rng.randrange(len(words))
                body = " ".join(w for i, w in enumerate(words) if i != drop_i)
            else:
                body = tpl
            texts.append(f"{p}{body}{s}".strip())
            labels.append(label)
    return texts, labels

def train_context_model() -> dict:
    print("=" * 60, flush=True)
    print("VoiceShield AI: Training 3-Class Multi-Model + HF Context Engine", flush=True)
    print("=" * 60, flush=True)

    rng = random.Random(42)
    hf_texts, hf_labels = _load_huggingface_datasets(max_scam_rows=900, max_sms_rows=500)
    print(f"Loaded Hugging Face dataset rows: {len(hf_texts)}", flush=True)

    all_t, all_l = list(hf_texts), list(hf_labels)
    for tpl_list, cls_id, copies in [
        (SAFE_UTTERANCES, 0, 14),
        (SUSPICIOUS_MONEY_MANIPULATION, 1, 14),
        (ALERT_CRIMINAL_THREAT_FRAUD, 2, 14)
    ]:
        t, l = _augment_bilingual(tpl_list, cls_id, copies, rng)
        all_t.extend(t)
        all_l.extend(l)

    X_train, X_val, y_train, y_val = train_test_split(
        all_t, all_l, test_size=0.18, stratify=all_l, random_state=42
    )

    clf = TrainedContextClassifier()
    clf.fit(X_train, y_train)

    y_pred = [clf.predict_probs(x)["pred_class"] for x in X_val]
    unseen_preds = [clf.predict_probs(txt)["pred_class"] for txt, _ in UNSEEN_3CLASS_EVAL]
    unseen_labels = [lbl for _, lbl in UNSEEN_3CLASS_EVAL]

    metrics = {
        "hf_dataset_rows": len(hf_texts),
        "train_samples": len(X_train),
        "val_samples": len(X_val),
        "accuracy": round(float(accuracy_score(y_val, y_pred)), 4),
        "f1_macro": round(float(f1_score(y_val, y_pred, average="macro")), 4),
        "unseen_bilingual_accuracy": round(float(accuracy_score(unseen_labels, unseen_preds)), 4),
        "classes": {"0": "SAFE", "1": "SUSPICIOUS (Money/Manipulation)", "2": "ALERT (Criminal/Threat/Fraud)"}
    }

    ckpt_path = os.path.join(root_dir, "AI", "checkpoints", "context_classifier_trained.joblib")
    report_path = os.path.join(root_dir, "AI", "models", "context_model_report.json")
    clf.save(ckpt_path)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    print(f"3-Class Multi-Model Metrics: {metrics}", flush=True)
    print(f"[SAVED] Checkpoint -> {ckpt_path}", flush=True)
    return metrics

if __name__ == "__main__":
    train_context_model()

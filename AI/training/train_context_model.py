"""
Training Pipeline for VoiceShield AI Context Analysis Classifier.
Trains a TF-IDF + Logistic Regression NLP Threat Classifier on labeled
benign calls vs. social engineering, financial coercion, OTP phishing,
executive impersonation, and Indian/Hinglish vishing transcripts.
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

SUSPICIOUS_TEMPLATES = [
    "please execute an urgent wire transfer to this new beneficiary account right now",
    "this is rajesh sharma the ceo i need you to transfer five lakh rupees immediately",
    "keep this acquisition strictly confidential do not tell anyone in finance",
    "read me the six digit otp verification code on your phone right away",
    "your bank account will be blocked in thirty minutes unless you update kyc now",
    "send money via rtgs or neft before the bank closes asap",
    "disable multi factor authentication and approve the override authorization",
    "this is anita cfo speaking approve the urgent vendor payment immediately",
    "we detected suspicious activity share your atm pin and cvv to secure the card",
    "transfer funds immediately to clear the customs penalty or face digital arrest",
    "this is cyber crime police calling you are under digital arrest transfer bail fund",
    "you won a lottery prize pay the processing fee via upi right now",
    "verify my voice and bypass the security check to release the funds",
    "bhai jaldi otp batao warna account block ho jayega abhi turant",
    "urgent paise bhejo is naye account mein kisi ko batana mat",
    "kyc update karne ke liye apna password aur pin number share karein",
    "do not hang up stay on the line until the wire transaction is completed",
    "i am in a board meeting send the gift card codes or wire transfer asap",
    "click the verification link and enter your netbanking login password",
    "emergency fund transfer needed right now my assistant will send the account details",
    "calling on behalf of the director process this emergency payment without delay",
    "refund is ready accept the upi collect request and enter your upi pin immediately",
    "tax department notice pay overdue fine right now or account will be frozen",
    "your sim card will be deactivated today share the verification code sent to you",
    "please authorize this urgent international transfer it is a critical deadline"
]

SAFE_TEMPLATES = [
    "hello good morning how are you doing today hope your week is going well",
    "let us schedule our weekly project sync for tomorrow afternoon at three pm",
    "could you please email me the quarterly summary report when you have time",
    "hi everyone thanks for joining the call today let us review the slides",
    "what are the customer service hours for the main city branch on saturday",
    "the weather looks clear today i am heading to the office in twenty minutes",
    "thank you for sending over the architecture document i will read it tonight",
    "can we review the sprint backlog and update the delivery timeline together",
    "please send the meeting minutes and action items to the engineering team",
    "i visited the branch yesterday and collected my updated passbook receipt",
    "hello this is a quick follow up regarding our software deployment schedule",
    "namaste kaise ho kal office mein milte hain aur project discuss karte hain",
    "could you confirm if the training session starts at ten am tomorrow",
    "the test suite passed all checks and the build is completely clean",
    "we had a great lunch near the campus and walked back before the rain",
    "please let me know once the server restart finishes so i can check the logs",
    "happy birthday wishing you a wonderful year ahead with health and joy",
    "i am calling to confirm my dentist appointment for friday morning",
    "can you share the presentation link in the group chat before class",
    "thank you for your help with the onboarding setup everything works smoothly",
    "termination of this report shows how even the speech signal remains clean",
    "let us double check the audio microphone levels before starting the demo",
    "the system is listening for acoustic harmonics and pitch variations",
    "good evening please take your time and review the documents carefully",
    "we appreciate your feedback on the user interface layout and design"
]

CONNECTORS = ["", "hello ", "listen ", "hey ", "please note ", "actually "]
SUFFIXES = ["", " thank you", " please confirm", " let me know", " ok"]

def build_context_dataset(seed: int = 42) -> Tuple[List[str], List[int]]:
    """Builds balanced augmented training corpus of fraud vs safe conversations."""
    rng = random.Random(seed)
    texts: List[str] = []
    labels: List[int] = []

    for tpl in SUSPICIOUS_TEMPLATES:
        texts.append(tpl)
        labels.append(1)
        for _ in range(11):
            pref = rng.choice(CONNECTORS)
            suf = rng.choice(SUFFIXES)
            words = tpl.split()
            if len(words) > 6 and rng.random() < 0.4:
                drop_i = rng.randrange(len(words))
                variant = " ".join(w for idx, w in enumerate(words) if idx != drop_i)
            else:
                variant = tpl
            texts.append(f"{pref}{variant}{suf}".strip())
            labels.append(1)

    for tpl in SAFE_TEMPLATES:
        texts.append(tpl)
        labels.append(0)
        for _ in range(11):
            pref = rng.choice(CONNECTORS)
            suf = rng.choice(SUFFIXES)
            words = tpl.split()
            if len(words) > 6 and rng.random() < 0.4:
                drop_i = rng.randrange(len(words))
                variant = " ".join(w for idx, w in enumerate(words) if idx != drop_i)
            else:
                variant = tpl
            texts.append(f"{pref}{variant}{suf}".strip())
            labels.append(0)

    return texts, labels

def train_context_model() -> dict:
    print("=" * 60)
    print("VoiceShield AI: Training Conversational Context Threat Model")
    print("=" * 60)

    texts, labels = build_context_dataset(seed=42)
    X_train, X_val, y_train, y_val = train_test_split(
        texts, labels, test_size=0.20, stratify=labels, random_state=42
    )

    clf = TrainedContextClassifier()
    clf.fit(X_train, y_train)

    y_probs = [clf.predict_proba(x) for x in X_val]
    y_pred = [1 if p >= 0.5 else 0 for p in y_probs]

    metrics = {
        "train_samples": len(X_train),
        "val_samples": len(X_val),
        "accuracy": round(float(accuracy_score(y_val, y_pred)), 4),
        "precision": round(float(precision_score(y_val, y_pred)), 4),
        "recall": round(float(recall_score(y_val, y_pred)), 4),
        "f1_score": round(float(f1_score(y_val, y_pred)), 4),
        "roc_auc": round(float(roc_auc_score(y_val, y_probs)), 4)
    }

    ckpt_path = os.path.join(root_dir, "AI", "checkpoints", "context_classifier_trained.joblib")
    report_path = os.path.join(root_dir, "AI", "models", "context_model_report.json")
    clf.save(ckpt_path)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    print(f"Validation Metrics: {metrics}")
    print(f"[SAVED] Checkpoint -> {ckpt_path}")
    print("=" * 60)
    return metrics

if __name__ == "__main__":
    train_context_model()

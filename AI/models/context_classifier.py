"""
Multi-Model 3-Class Conversational Context Classifier.
Class 0 = SAFE | Class 1 = SUSPICIOUS (Money / Manipulation) | Class 2 = ALERT (Criminal / Threat / Fraud).
Combines LogisticRegression, Calibrated LinearSVC, and Neural MLP over Unicode EN/HI TF-IDF.
"""
import os
import re
from typing import Dict, List, Tuple
import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import VotingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

UNICODE_CLEAN_RE = re.compile(r"[^a-zA-Z0-9\u0900-\u097F\s']")
WORD_TOKEN_RE = r"[a-zA-Z0-9\u0900-\u097F']{2,}"

class TrainedContextClassifier:
    """3-Class Multi-Model Ensemble (LR + SVM + Neural MLP) for Bilingual Context Analysis."""

    def __init__(self):
        self.pipeline = self._build_pipeline()
        self.is_trained = False
        self.classes_ = [0, 1, 2]
        self._feature_names = None

    def _build_pipeline(self) -> Pipeline:
        features = FeatureUnion([
            ("word_tfidf", TfidfVectorizer(
                lowercase=True, token_pattern=WORD_TOKEN_RE,
                ngram_range=(1, 3), max_features=12000, sublinear_tf=True, strip_accents=None
            )),
            ("char_tfidf", TfidfVectorizer(
                lowercase=True, analyzer="char_wb",
                ngram_range=(2, 5), max_features=9000, sublinear_tf=True, strip_accents=None
            ))
        ])
        lr = LogisticRegression(C=3.0, max_iter=1500, class_weight="balanced", random_state=42)
        svc = CalibratedClassifierCV(
            LinearSVC(C=1.5, class_weight="balanced", random_state=42), cv=3, method="sigmoid"
        )
        mlp = MLPClassifier(
            hidden_layer_sizes=(128, 64), max_iter=35, early_stopping=True,
            n_iter_no_change=5, alpha=1e-3, random_state=42
        )
        ensemble = VotingClassifier(
            estimators=[("lr", lr), ("svc", svc), ("mlp", mlp)],
            voting="soft", weights=[0.40, 0.35, 0.25]
        )
        return Pipeline([("features", features), ("clf", ensemble)])

    @staticmethod
    def preprocess_text(text: str) -> str:
        """Preserves Latin alphanumeric AND Devanagari Hindi Unicode block (\u0900-\u097F)."""
        if not text:
            return ""
        cleaned = UNICODE_CLEAN_RE.sub(" ", text.lower())
        return re.sub(r"\s+", " ", cleaned).strip()

    def fit(self, texts: List[str], labels: List[int]) -> "TrainedContextClassifier":
        processed = [self.preprocess_text(t) for t in texts]
        self.pipeline.fit(processed, labels)
        self.is_trained = True
        self._feature_names = None
        return self

    def predict_probs(self, text: str) -> Dict[str, float]:
        """Returns 3-class probabilities: p_safe, p_suspicious (money/manip), p_alert (criminal)."""
        cleaned = self.preprocess_text(text)
        if not cleaned or not self.is_trained:
            return {"p_safe": 1.0, "p_suspicious": 0.0, "p_alert": 0.0, "pred_class": 0}
        probs = self.pipeline.predict_proba([cleaned])[0]
        p_safe = float(probs[0])
        p_susp = float(probs[1]) if len(probs) > 1 else 0.0
        p_alert = float(probs[2]) if len(probs) > 2 else 0.0
        pred_cls = int(np.argmax(probs))
        return {
            "p_safe": p_safe,
            "p_suspicious": p_susp,
            "p_alert": p_alert,
            "pred_class": pred_cls
        }

    def predict_proba(self, text: str) -> float:
        """Backwards-compatible threat probability (P(SUSPICIOUS) + P(ALERT))."""
        p = self.predict_probs(text)
        return float(np.clip(p["p_suspicious"] + p["p_alert"], 0.0, 1.0))

    def explain_tokens(
        self, text: str, top_k: int = 5, precomputed_probs: Dict[str, float] = None
    ) -> List[Tuple[str, float, int]]:
        """Extracts top contributing English/Hindi tokens for SUSPICIOUS (1) or ALERT (2)."""
        cleaned = self.preprocess_text(text)
        if not cleaned or not self.is_trained:
            return []
        vec_union = self.pipeline.named_steps["features"]
        clf = self.pipeline.named_steps["clf"]
        lr_est = clf.named_estimators_.get("lr") if hasattr(clf, "named_estimators_") else None
        if lr_est is None or not hasattr(lr_est, "coef_"):
            return []

        X = vec_union.transform([cleaned])
        coefs = lr_est.coef_
        if self._feature_names is None:
            self._feature_names = vec_union.get_feature_names_out()
        names = self._feature_names
        p_dict = precomputed_probs if precomputed_probs is not None else self.predict_probs(cleaned)
        target_cls = 2 if p_dict["p_alert"] >= p_dict["p_suspicious"] else 1
        row_coef = coefs[target_cls] if coefs.shape[0] > target_cls else coefs[0]

        scored = []
        for idx in X.nonzero()[1]:
            w = float(X[0, idx] * row_coef[idx])
            if w > 0.04 and names[idx].startswith("word_tfidf__"):
                tok = names[idx].replace("word_tfidf__", "").strip()
                if len(tok) >= 2:
                    scored.append((tok, round(w, 3), target_cls))

        scored.sort(key=lambda x: x[1], reverse=True)
        seen, unique = set(), []
        for tok, w, cls in scored:
            if tok not in seen:
                seen.add(tok)
                unique.append((tok, w, cls))
            if len(unique) >= top_k:
                break
        return unique

    def save(self, path: str):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        joblib.dump({"pipeline": self.pipeline, "is_trained": self.is_trained}, path)

    def load(self, path: str) -> bool:
        if not os.path.exists(path):
            return False
        data = joblib.load(path)
        self.pipeline = data["pipeline"]
        self.is_trained = bool(data.get("is_trained", True))
        try:
            self._feature_names = self.pipeline.named_steps["features"].get_feature_names_out()
        except Exception:
            self._feature_names = None
        return True

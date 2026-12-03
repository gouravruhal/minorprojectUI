"""
Trained Bilingual Conversational Context & Social Engineering Classifier.
Combines Unicode-safe Word (English + Hindi Devanagari) & Character N-Gram TF-IDF
with an Ensemble (LogisticRegression + Calibrated LinearSVC) to classify threats cleanly.
"""
import os
import re
from typing import List, Tuple
import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import VotingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

UNICODE_CLEAN_RE = re.compile(r"[^a-zA-Z0-9\u0900-\u097F\s']")
WORD_TOKEN_RE = r"[a-zA-Z0-9\u0900-\u097F']{2,}"

class TrainedContextClassifier:
    """Trained bilingual (English + Hindi + Hinglish) NLP threat classifier."""

    def __init__(self):
        self.pipeline = self._build_pipeline()
        self.is_trained = False
        self.classes_ = [0, 1]

    def _build_pipeline(self) -> Pipeline:
        features = FeatureUnion([
            ("word_tfidf", TfidfVectorizer(
                lowercase=True,
                token_pattern=WORD_TOKEN_RE,
                ngram_range=(1, 3),
                max_features=8000,
                sublinear_tf=True,
                strip_accents=None
            )),
            ("char_tfidf", TfidfVectorizer(
                lowercase=True,
                analyzer="char_wb",
                ngram_range=(2, 5),
                max_features=7000,
                sublinear_tf=True,
                strip_accents=None
            ))
        ])
        lr = LogisticRegression(C=3.0, max_iter=1200, class_weight="balanced", random_state=42)
        svc = CalibratedClassifierCV(
            LinearSVC(C=1.5, class_weight="balanced", random_state=42), cv=3, method="sigmoid"
        )
        ensemble = VotingClassifier(
            estimators=[("lr", lr), ("svc", svc)], voting="soft", weights=[0.55, 0.45]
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
        return self

    def predict_proba(self, text: str) -> float:
        """Returns calibrated suspicious/fraud probability in [0.0, 1.0]."""
        cleaned = self.preprocess_text(text)
        if not cleaned or not self.is_trained:
            return 0.0
        probs = self.pipeline.predict_proba([cleaned])[0]
        return float(np.clip(probs[1], 0.0, 1.0))

    def explain_tokens(self, text: str, top_k: int = 5) -> List[Tuple[str, float]]:
        """Identifies top positively contributing English/Hindi n-grams from the LR sub-estimator."""
        cleaned = self.preprocess_text(text)
        if not cleaned or not self.is_trained:
            return []
        vec_union = self.pipeline.named_steps["features"]
        clf = self.pipeline.named_steps["clf"]
        lr_est = clf.named_estimators_.get("lr") if hasattr(clf, "named_estimators_") else clf
        if lr_est is None or not hasattr(lr_est, "coef_"):
            return []

        X = vec_union.transform([cleaned])
        coefs = lr_est.coef_[0]
        names = vec_union.get_feature_names_out()

        scored = []
        for idx in X.nonzero()[1]:
            weight = float(X[0, idx] * coefs[idx])
            if weight > 0.04 and names[idx].startswith("word_tfidf__"):
                tok = names[idx].replace("word_tfidf__", "").strip()
                if len(tok) >= 2:
                    scored.append((tok, round(weight, 3)))

        scored.sort(key=lambda x: x[1], reverse=True)
        seen, unique = set(), []
        for tok, w in scored:
            if tok not in seen:
                seen.add(tok)
                unique.append((tok, w))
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
        return True

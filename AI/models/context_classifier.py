"""
Trained Conversational Context & Social Engineering Classifier.
Combines Word + Character N-Gram TF-IDF features with a calibrated
Logistic Regression model to score transcript fraud/suspicion risk (0-100%).
"""
import os
import re
from typing import Dict, Any, List, Tuple
import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

class TrainedContextClassifier:
    """Trained ML classifier for conversational threat and suspicious intent detection."""

    def __init__(self):
        self.pipeline = self._build_pipeline()
        self.is_trained = False
        self.classes_ = [0, 1]

    def _build_pipeline(self) -> Pipeline:
        features = FeatureUnion([
            ("word_tfidf", TfidfVectorizer(
                lowercase=True,
                ngram_range=(1, 3),
                max_features=4000,
                sublinear_tf=True,
                strip_accents="unicode"
            )),
            ("char_tfidf", TfidfVectorizer(
                lowercase=True,
                analyzer="char_wb",
                ngram_range=(3, 5),
                max_features=3500,
                sublinear_tf=True
            ))
        ])
        clf = LogisticRegression(
            C=2.5,
            max_iter=1000,
            class_weight="balanced",
            random_state=42
        )
        return Pipeline([("features", features), ("clf", clf)])

    @staticmethod
    def preprocess_text(text: str) -> str:
        if not text:
            return ""
        cleaned = re.sub(r"[^a-zA-Z0-9\s']", " ", text.lower())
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
        """Identifies top positively contributing n-grams pushing the suspicion score."""
        cleaned = self.preprocess_text(text)
        if not cleaned or not self.is_trained:
            return []
        vec_union = self.pipeline.named_steps["features"]
        clf = self.pipeline.named_steps["clf"]
        X = vec_union.transform([cleaned])
        coefs = clf.coef_[0]
        names = vec_union.get_feature_names_out()

        nz_indices = X.nonzero()[1]
        scored = []
        for idx in nz_indices:
            weight = float(X[0, idx] * coefs[idx])
            if weight > 0.05:
                feat_name = names[idx]
                if feat_name.startswith("word_tfidf__"):
                    tok = feat_name.replace("word_tfidf__", "").strip()
                    if len(tok) >= 3:
                        scored.append((tok, round(weight, 3)))

        scored.sort(key=lambda x: x[1], reverse=True)
        seen = set()
        unique = []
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

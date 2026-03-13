"""Text and Image embedding services using SentenceTransformers and CLIP."""

import logging
from typing import Optional
import numpy as np

logger = logging.getLogger(__name__)


class TextEmbedder:
    """Generates text embeddings using SentenceTransformers."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name
        self._model = None

    def _load_model(self):
        if self._model is None:
            logger.info(f"Loading SentenceTransformer model: {self.model_name}")
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
            logger.info("SentenceTransformer model loaded successfully")

    @property
    def dimension(self) -> int:
        return 384  # all-MiniLM-L6-v2 output dimension

    def embed(self, text: str) -> list[float]:
        """Generate embedding for a single text string."""
        self._load_model()
        vector = self._model.encode(text, normalize_embeddings=True)
        return vector.tolist()

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for a batch of text strings."""
        self._load_model()
        vectors = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return vectors.tolist()

    @property
    def is_loaded(self) -> bool:
        return self._model is not None


class ImageEmbedder:
    """Generates image embeddings using OpenAI CLIP."""

    def __init__(self, model_name: str = "ViT-B/32"):
        self.model_name = model_name
        self._model = None
        self._preprocess = None
        self._device = None

    def _load_model(self):
        if self._model is None:
            logger.info(f"Loading CLIP model: {self.model_name}")
            import torch
            import clip

            self._device = "cuda" if torch.cuda.is_available() else "cpu"
            self._model, self._preprocess = clip.load(self.model_name, device=self._device)
            logger.info(f"CLIP model loaded on {self._device}")

    @property
    def dimension(self) -> int:
        return 512  # ViT-B/32 output dimension

    def embed(self, image_path: str) -> list[float]:
        """Generate embedding for a single image file."""
        self._load_model()
        import torch
        from PIL import Image

        image = self._preprocess(Image.open(image_path)).unsqueeze(0).to(self._device)
        with torch.no_grad():
            features = self._model.encode_image(image)
            features = features / features.norm(dim=-1, keepdim=True)  # normalize
        return features.squeeze().cpu().numpy().tolist()

    def embed_text(self, text: str) -> list[float]:
        """Generate CLIP text embedding (for cross-modal search)."""
        self._load_model()
        import torch
        import clip

        tokens = clip.tokenize([text]).to(self._device)
        with torch.no_grad():
            features = self._model.encode_text(tokens)
            features = features / features.norm(dim=-1, keepdim=True)
        return features.squeeze().cpu().numpy().tolist()

    def describe_image(self, image_path: str) -> str:
        """Generate a textual description of an image based on predefined DevOps concepts."""
        self._load_model()
        import torch
        import clip
        from PIL import Image

        # Predefined categories for DevOps dashboards
        categories = [
            "CPU usage spike graph",
            "memory usage chart showing high utilization",
            "network traffic monitoring dashboard",
            "disk I/O performance graph",
            "Kubernetes pod status dashboard",
            "error rate spike in monitoring",
            "latency increase graph",
            "deployment pipeline status",
            "log aggregation dashboard",
            "database connection pool graph",
            "server health check dashboard",
            "load balancer traffic distribution",
            "container resource utilization",
            "alert notification panel",
            "application response time graph",
        ]

        image = self._preprocess(Image.open(image_path)).unsqueeze(0).to(self._device)
        text_tokens = clip.tokenize(categories).to(self._device)

        with torch.no_grad():
            image_features = self._model.encode_image(image)
            text_features = self._model.encode_text(text_tokens)

            image_features = image_features / image_features.norm(dim=-1, keepdim=True)
            text_features = text_features / text_features.norm(dim=-1, keepdim=True)

            similarity = (image_features @ text_features.T).squeeze()
            top_indices = similarity.argsort(descending=True)[:3]

        descriptions = [categories[i] for i in top_indices]
        scores = [float(similarity[i]) for i in top_indices]

        result_parts = []
        for desc, score in zip(descriptions, scores):
            result_parts.append(f"{desc} (confidence: {score:.2f})")

        return "Dashboard analysis: " + "; ".join(result_parts)

    @property
    def is_loaded(self) -> bool:
        return self._model is not None


# ─── Singleton instances ──────────────────────────────────────────

_text_embedder: Optional[TextEmbedder] = None
_image_embedder: Optional[ImageEmbedder] = None


def get_text_embedder(model_name: str = "all-MiniLM-L6-v2") -> TextEmbedder:
    global _text_embedder
    if _text_embedder is None:
        _text_embedder = TextEmbedder(model_name)
    return _text_embedder


def get_image_embedder(model_name: str = "ViT-B/32") -> ImageEmbedder:
    global _image_embedder
    if _image_embedder is None:
        _image_embedder = ImageEmbedder(model_name)
    return _image_embedder

"""inbox-triage: rule-based inbox classification with an explainable digest."""

from .core import Classified, Message, classify, load_messages, render_digest

__version__ = "0.1.0"
__all__ = ["Classified", "Message", "classify", "load_messages", "render_digest", "__version__"]

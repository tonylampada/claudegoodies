import re
from collections import Counter

# Short words carry little meaning in a word count.
STOP = {"the", "a", "and", "of", "to", "in", "i", "is", "it", "that", "on"}


def top_words(text, n=5):
    """The n most frequent words, lowercased, without stop words."""
    words = re.findall(r"[a-z']+", text.lower())
    return Counter(w for w in words if w not in STOP).most_common(n)

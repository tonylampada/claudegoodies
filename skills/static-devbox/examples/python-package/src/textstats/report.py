def render(pairs):
    """A text bar chart: one line per (word, count)."""
    if not pairs:
        return "(no words)"
    width = max(len(w) for w, _ in pairs)
    return "\n".join(f"{w:>{width}} {'#' * c} {c}" for w, c in pairs)

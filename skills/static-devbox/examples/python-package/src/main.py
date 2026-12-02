# Entry point: read a text file and print a small report about it.
# Only the package is imported here; how it is split into modules is its business.
from textstats import top_words, render

with open("poem.txt") as f:
    text = f.read()

print(render(top_words(text, n=5)))

# examples

This directory is intentionally lightweight. To smoke-test the pipeline on a
public-domain book:

1. Pick a short EPUB from [Project Gutenberg](https://www.gutenberg.org/) —
   e.g. an Arthur Conan Doyle short story collection.
2. Drop the file here as `examples/sample.epub`.
3. Run:

   ```bash
   python runner.py examples/sample.epub --engine google --target ru
   ```

Translated outputs go to `./out/` by default and are excluded from git via
`.gitignore`.

#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
for repo in sentence-transformers/all-MiniLM-L6-v2 cross-encoder/ms-marco-MiniLM-L-6-v2;do
 folder=models/${repo%%/*}
 mkdir -p "$folder"
 for file in config.json tokenizer.json tokenizer_config.json vocab.txt model.safetensors;do
  curl -fsSL --retry 2 "https://huggingface.co/$repo/resolve/main/$file" -o "$folder/$file.part"
  mv "$folder/$file.part" "$folder/$file"
 done
done

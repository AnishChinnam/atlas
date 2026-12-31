#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
for repo in sentence-transformers/all-MiniLM-L6-v2 cross-encoder/ms-marco-MiniLM-L-6-v2;do
 folder=models/${repo%%/*}
 case "$repo" in
   sentence-transformers/*) rev=1110a243fdf4706b3f48f1d95db1a4f5529b4d41 ;;
   cross-encoder/*) rev=233902d25c440f23af6f7d6e94d2946bac0bee0a ;;
 esac
 mkdir -p "$folder"
 for file in config.json tokenizer.json tokenizer_config.json vocab.txt model.safetensors;do
  curl -fsSL --retry 2 "https://huggingface.co/$repo/resolve/$rev/$file" -o "$folder/$file.part"
  mv "$folder/$file.part" "$folder/$file"
 done
done

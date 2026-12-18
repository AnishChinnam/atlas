#!/bin/bash
set -eu
fetch(){
 mkdir -p "models/$1"
 for file in config.json tokenizer.json tokenizer_config.json model.safetensors; do
  dst=models/$1/$file
  if [ ! -s "$dst" ]; then
    curl -fLsS --retry 3 "https://huggingface.co/$2/resolve/$3/$file" -o "$dst.part"
    mv "$dst.part" "$dst"
  fi
 done
}
fetch pythia EleutherAI/pythia-70m a39f36b100fe8a5377810d56c3f4789b9c53ac42
fetch writer Qwen/Qwen2.5-0.5B-Instruct 7ae557604adf67be50417f59c2c2f167def9a775

#!/usr/bin/env bash
# The same 30 questions and 120 passages per language for every model. Slow models take 10 minutes or more.
cd "$(dirname "$0")/../.."; export MSYS_NO_PATHCONV=1
for m in "$@"; do case $m in
gemma) sh prototype/tests/t06_quality.sh embeddinggemma2 embeddinggemma-2-q8_0.gguf mean "task: search result | query: " "title: none | text: " 2;;
qwen) sh prototype/tests/t06_quality.sh qwen3 qwen3-embedding-0.6b-q8_0.gguf last "Instruct: Given a search query, retrieve relevant passages that answer the query
Query:" "" 2;;
bge) sh prototype/tests/t06_quality.sh bgem3 bge-m3-q8_0.gguf cls "" "" 4;; esac; done

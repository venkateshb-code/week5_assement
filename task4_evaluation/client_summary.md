# Client summary — HR knowledge assistant

## What was evaluated
The assessment uses a 15-question golden set covering policy PDFs, the employee handbook, scanned safety guidance and Excel leave data. Twelve questions are answerable from the sample sources and three are deliberately unanswerable. The assistant should abstain rather than invent answers to the unanswerable questions.

## Understanding the measures
- **Faithfulness** means the answer is supported by the retrieved source material. In business terms, it reduces unsupported policy claims.
- **Answer relevancy** measures whether the response addresses the employee's question.
- **Context precision** measures how much of the retrieved material is actually relevant. Higher precision means less unrelated material reaches the answer generator.
- **Context recall** measures whether the retrieval step found the evidence needed to answer.

## Configuration decision
Configuration A is hybrid BM25 + TF-IDF retrieval. Configuration B adds a cross-encoder reranker, retrieving up to 20 candidates and selecting the best 5. Use the measured `experiment_log.json` values to make the final decision; prefer B only when the quality improvement justifies its additional latency. The included script computes transparent local proxy metrics so the exercise runs without API credentials. These are not official RAGAS scores.

## Risks and next steps
OCR quality depends on scan quality and local Tesseract installation. The sample HR database is SQLite and read-only at query time; production should use a dedicated read-only database account. Role mappings must fail closed. Before production, connect the official RAGAS evaluator to the chosen model and embeddings, run the golden set against approved client data, review the three worst cases, and record latency and cost alongside quality.

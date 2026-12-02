# RIP Warren Buffett

Warren E. Buffett (1930–2026). [Berkshire Hathaway announced his passing on December 1, 2026](https://mail.berkshirehathaway.com/dec0126.pdf).

```text
                     :=*%%##**+.
                 .=#%@@%%%%%@@@@*:
                =%@@%%%%%#%%%%%@@@#-
               *#@%#**#%%%%%%%%%%%%%#=
              *%@#***##%%%%%%%####**#%*.
             =%%%#%%%@%%%%%%%########*##-
            -%@%%@@@@@%%%%%%%%%%#######**=.
           .#%#@@@@@@@@@%@%%@%%%%####%%##*+=.
           *%#@@@@@@@@@@@%%@@%%%%%#%%%%%##=++:
          +%*%@@@@@@@@@@@@%@%%%%%%%%%%%%%%+-**=
         =@#*@@@@@@@@@@@@@@%@@%%%%%%%%%%%%*-+**+.
         *@%%@@%%%@@%%@%%%%%@%%%%%%%%%@%%%#+++*#*
         =@%%%%#+++=+**#@**#*##+++*#%%@%%%%*+**##.
          **##*+##*++-*#%*-:*++****++*@@@@%#***##-
         -+*@%*-+--=++:-.-+ : :=====: ==**#%%####=
         @#*@@%*#*++**#@#-#-..:--++*+-%#**##+**#*.
        .%@*#@#@@%%%%#%%@+-*=-=+*#%#=*%%%@%#*#*=-
         #%@%%####**%@%%%%:.---=***+#%%%#%%##%#+.
         +@@@@@@%%*%@%%%%%%=.:-+*###@@%%%#%+*%++
         :@@@@@@@#+*+*+*-:=#:-#%%%@@@@%%%#%+-#*:
          @@@@@@**%%@%**#*+***%%%%@@%%%%##%#+%=
          %@@@@*#@@@@%%%@%%%%%+#%%%%%@%%%%%##*
          #@@@%#@@%%#*#***###%%+*%%%%%%%%##%%:
          :%@@@%%@%%###********++%@@%%%%%**@+
           -@@@*@@@%%##****#%*-*@@@%%%%##-.=
            %@#%@@@@%#######%%+*@######*#
            :@#@@@@@%#%%%%%%%%#+**#****#=
             =%#%%%%##########********#*
              +*+#**+++==+=+*+=+**#**#@.
              +@##%#**+==+=+*+=+*#%%@@:
              -@@@%%#*+++=++**+*#@@@%:
```

Terminal portrait adapted from a [public-domain 2010 White House photograph](https://commons.wikimedia.org/wiki/File:Warren_Buffett_in_2010_(cropped).jpg).

## wbuffett-mentor

A reproducible Buffett-style persona chatbot grounded in Berkshire Hathaway shareholder letters. It answers in a consistent first-person voice whether the user says "you" or "Buffett." The corpus is user supplied and excluded from Git. The chatbot is **an AI simulation**, not the real Warren Buffett, a prediction of his opinion, or investment advice.

## Research questions

1. How well does lexical BM25 find the cited passage?
2. When do semantic embeddings and reciprocal rank fusion improve retrieval?
3. Does the answer stay in the requested first-person persona while citing historical evidence and declining unsupported claims?

The unit of evidence is a numbered chunk from one annual letter. The answer generator sees selected chunks **plus a separate persona instruction**. The UI displays the retrieved text, year, and original Berkshire link so a reader can check the extraction. The system does not browse live prices, infer a current stock recommendation, or claim that Buffett has expressed views absent from the letters. A question about an unmentioned company can receive a clearly labeled hypothetical application of documented principles, but never a fabricated Buffett opinion.

## Architecture

The upper lane runs when the corpus is ingested. The lower lane runs for each question. Dotted connections are optional. The language model is required for the persona reply; the retrieval path can run by itself.

```mermaid
flowchart TB
    subgraph build["A. Prepare the knowledge base"]
        letters["Shareholder letter text"] --> parser["Parse year and source URL"]
        parser --> chunks["Overlapping text chunks"]
        chunks --> fts[("SQLite FTS5 BM25 index")]
        chunks -. "optional" .-> vectors[("Embedding file")]
    end

    subgraph query["B. Answer a question"]
        user["User question"] --> ui["Local chat UI"]
        ui --> retriever["Retriever"]
        fts --> retriever
        vectors -. "optional" .-> retriever
        retriever --> evidence["Top-k excerpts"]
        evidence --> context["Question + evidence"]
        ui --> context
        persona["Buffett-style persona rules"] --> model["Language model"]
        context --> model
        model --> check["Validate cited chunk IDs"]
        check --> output["First-person answer and sources"]
    end
```

The persona rules control the **voice**. Retrieval supplies **evidence**. The citation check verifies that cited chunk IDs were retrieved, but it cannot prove every claim is supported. The separate `eval` command measures retrieval on labeled questions; answer faithfulness and persona consistency need human review.

## Run locally

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e .
.venv\Scripts\python -m buffett_rag ingest --corpus "path\to\Berkshire Buffett letters 1977-2024.txt"
.venv\Scripts\python -m buffett_rag eval --gold eval\retrieval.jsonl
.venv\Scripts\python -m buffett_rag serve
```

Open http://127.0.0.1:8000. **The persona chatbot needs a language model.** Without one, the app only shows retrieved evidence. Install and run an OpenAI-compatible **local** model server, then set `RAG_LLM_URL` to its chat-completions endpoint (for Ollama, `http://127.0.0.1:11434/v1/chat/completions`) and `RAG_LLM_MODEL` to a model you have installed. Restart `serve`. A local model can still make mistakes: inspect the evidence and original letter.

Optional semantic retrieval (downloads a model on first use):

```powershell
.venv\Scripts\python -m pip install -e ".[dense]"
.venv\Scripts\python -m buffett_rag embed --model sentence-transformers/all-MiniLM-L6-v2
.venv\Scripts\python -m buffett_rag eval --gold eval\retrieval.jsonl --mode hybrid
.venv\Scripts\python -m buffett_rag serve --mode hybrid
```

`--mode dense` is also supported. `--mode hybrid` uses reciprocal rank fusion of BM25 and cosine similarity. Compare `bm25`, `dense`, and `hybrid` on the **same corpus, questions, chunking, and top-k**. Record model, software versions, and outcomes before drawing conclusions. The sample gold set is deliberately small and only demonstrates the measurement pipeline. Expand it with annotated questions spanning decades, paraphrases, multi-hop requests, and unanswerable queries before reporting meaningful quality.

## Corpus and citation rules

The expected compilation has `# YYYY shareholder letter` headings and `Original: https://www.berkshirehathaway.com/...` lines. The ingester verifies unique years, keeps line ranges, and preserves the original URL supplied with each letter. The known compilation covers 1977–2024 and omits earlier letters and the 2025 annual letter. Do not commit its extracted content or redistribute the originals in this repository. Check any direct quotation against Berkshire's [official letter index](https://www.berkshirehathaway.com/letters/letters.html); extraction and PDF tables may differ from the source.

## Commands

```text
python -m buffett_rag ingest --corpus PATH [--chunk-lines 42 --overlap-lines 8]
python -m buffett_rag search "What did the 1977 letter say about ROE?" [--mode bm25|dense|hybrid --top-k 5]
python -m buffett_rag eval --gold eval/retrieval.jsonl [--mode bm25|dense|hybrid --top-k 5]
python -m buffett_rag embed [--model sentence-transformers/all-MiniLM-L6-v2]
python -m buffett_rag serve [--mode bm25|dense|hybrid --port 8000]
```

## Next experiments

- Annotate at least 30 independent questions with relevant **chunk IDs**, including several per decade and failure cases, then freeze a test split. Year-plus-phrase labels here are provisional and may match several passages.
- Tune chunk size, overlap, and fusion constant on a development split; report Recall@k and MRR on the held-out split. Log failures with the retrieved passage and expected passage.
- Add an answer-level set with supported, unsupported, and contradicted claims. Review citation precision, unsupported claims, and abstention manually or with a separately validated judge.
- Test persona consistency with both "What do you think?" and "What did Buffett think?" on the same topic. Score first-person style, valid citations, and whether hypothetical reasoning is clearly marked. A prompt alone cannot guarantee these behaviors.
- An agent can later call a price API or filings tool, but label the provenance and observation date of every live fact. No trade execution or autonomous buy/sell decisions are part of this prototype.


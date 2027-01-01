# Data card

## External ticket data

- **Dataset:** Multilingual Customer Support Tickets / Customer IT Support - Ticket Dataset
- **Creator:** Tobias Bueck
- **Source:** https://www.kaggle.com/datasets/tobiasbueck/multilingual-customer-support-tickets
- **License:** Creative Commons Attribution 4.0 International (CC BY 4.0), as listed on Kaggle
- **Attribution:** Dataset by Tobias Bueck, obtained from Kaggle under CC BY 4.0. This project cleans text, drops personal fields, maps queues to its own categories, and trains a TF-IDF/logistic-regression baseline. No endorsement is implied.
- **File used for the reported run:** `aa_dataset-tickets-multi-lang-5-2-50-version.csv`
- **Languages in that file:** English and German. It contains no Arabic, so it cannot validate Arabic performance.
- **Fields retained:** subject, body, queue/type-derived category, language, priority.
- **Fields dropped:** answers are not used for classifier training; names, emails, ages, genders, phone numbers, and addresses are dropped when present. Email addresses and URLs inside text are masked during cleaning.
- **Raw data:** not committed to this repository. Download it with `python -m ml.download_dataset` or place a manually downloaded CSV in `backend/data/raw/`.

### Category mapping

| Source queue | Project category |
| --- | --- |
| Billing and Payments | `billing` |
| Technical Support, IT Support, Product Support, Service Outages and Maintenance | `technical_support` |
| Returns and Exchanges | `complaint` |
| Sales and Pre-Sales | `sales` |
| Customer Service, General Inquiry, Human Resources | `general` |

Keyword rules refine ambiguous rows for billing, complaint, sales, scheduling, and technical support. The external set has no native scheduling queue, so the trained external model does not claim scheduling performance.

### Held-out result actually run

- Rows after cleaning/deduplication: 28,587
- Train/test split: 22,869 / 5,718, stratified, seed 42
- Model: word unigram+bigram TF-IDF (60k features) + balanced logistic regression
- Accuracy: **0.7503**
- Macro F1: **0.6410**

The binary model artifact is generated locally and is not committed. Reproduce it with:

```bash
cd backend
pip install -r requirements-ml.txt
python -m ml.download_dataset
python -m ml.train_classifier --csv data/raw/aa_dataset-tickets-multi-lang-5-2-50-version.csv
```

## Arabic evaluation data

`backend/evaluation/arabic_egyptian.jsonl` is a small curated Arabic/Egyptian evaluation set created for this project. It is **not** an external benchmark and is too small for a general Arabic accuracy claim. Its purpose is regression testing for Egyptian phrasing, normalization, and category coverage.

## Company RAG documents

The knowledge base is ingested from **public Vodafone Egypt pages** (web.vodafone.com.eg): e-shop terms & returns, website terms, Vodafone Cash and transfer fees, Home DSL, service center, Flex bundles, roaming, contact channels, and Amazon/Google subscription terms. Each document in `backend/data/vodafone_sources.json` carries its source URL, fetch date, language, and SHA-256 content hash; see [knowledge-sources.md](knowledge-sources.md) for the full list and refresh command. This is an unofficial portfolio demo, not affiliated with Vodafone, and contains no customer data. The three seeded inbox requests are labelled samples.

External support tickets are useful for classifier training, but they are not a coherent company knowledge base. That is why RAG uses the ingested public policy pages, while the product also lets each workspace add its own documents for indexing.

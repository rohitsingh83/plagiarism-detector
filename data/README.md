# Data

| Files | Source | Licence |
|---|---|---|
| `library/`, 81 English articles | Wikipedia text from [SQuAD 1.1](https://github.com/rajpurkar/SQuAD-explorer) (Rajpurkar and others, 2016) | CC BY-SA 4.0 |
| `library/`, 6 Hindi articles | [XQuAD](https://github.com/google-deepmind/xquad) (Artetxe and others, 2020) | CC BY-SA 4.0 |
| `synonyms.txt`, 19,701 groups | [WordNet 3.0](https://wordnet.princeton.edu/), Princeton University | [WordNet licence](WORDNET_LICENSE.txt) |
| `samples/` | Written for this project. Every student name is made up. Some essays copy Wikipedia lines on purpose. | Copied lines are CC BY-SA 4.0 |
| `evaluation.json` | Scores from `tools/evaluate.py` | |

The library holds the paragraphs that SQuAD and XQuAD kept, not whole articles, and the text dates from about 2016. `library/index.json` links each document to its Wikipedia page.

`tools/build_data.py` rebuilds the library and the synonyms.

## Test sets, not included here

- **Essays:** P. Clough and M. Stevenson, "Developing a corpus of plagiarised short answers", *Language Resources and Evaluation* 45 (2011). 95 answers and 5 sources.
- **Java programs:** O. Karnalim and others, "Source code plagiarism detection in academia with information retrieval: dataset and the observation" (2019). [IR-Plag-Dataset](https://github.com/oscarkarnalim/sourcecodeplagiarismdataset), 460 programs, Apache 2.0.

The top of `tools/evaluate.py` says where to download both.
